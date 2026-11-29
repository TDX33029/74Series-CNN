#!/usr/bin/env python3
"""泛化权威模型构建器 —— 从 PCB dump 提取任意组的完整可计算模型。

为什么这条路可行（B04 之后的关键发现）：
  B04 用的是 `.work/b04_merged_ir.json`（原理图 IR），那份文件是手工一次性的，
  没有生成脚本，是泛化的最大障碍。

  但 `tools/<组>_batch/data/<板>_board.json`（PCB dump）里每个引脚都带
  `net` 字段，而 EDA 的 PCB 网表名与原理图网名**同一套**（实测 B05-1：
  `CLK` / `/B05_S05_POOL1/NPOOL_SEL` / `GND` / `+5V` / `+VLED` 全部一致）。
  所以 PCB dump 就是权威模型的等价来源，且**完全离线、可并发**。

输出格式与 B04_model.json 对齐，下游 build_list/gate/accept 可复用：
  {
    "group": "B05",
    "devices": [{uid, board, ref, dev, name, fp, npin, kind}],
    "dev_pins": [{pin: netname}, ...]     # 与 devices 同序
    "nets": {netname: [[devIdx, pin], ...]},
    "boards": {board: {n, pcb_uuid}}
  }

用法：
  python -I reconcile/build_group_model.py --group B05
  python -I reconcile/build_group_model.py --all
"""
from __future__ import annotations
import sys as _sys

import argparse
import collections
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.dirname(ROOT)
WORK = os.path.join(ROOT, ".work")
AUTH = os.path.join(WORK, "auth")
PWR = {"GND", "+5V", "+VLED", "+3V3", "VCC", "VDD", "AGND", "DGND"}


def log(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def split_projects():
    p = os.path.join(AUTH, "split_projects.json")
    return json.load(open(p, encoding="utf-8"))


def classify(des, fp, npin):
    """器件分类。分类决定安放面（用户铁律 C1：正面 IC+LED，背面 Q+R）。

    注意：晶振/按键/开关等非 2/3 脚小件过去落到 X%d，会进背面，
    违反「正面放芯片」的精神。凡不是 Q/R/LED/CONN 的多脚件都归 IC（正面）。
    """
    d = (des or "").upper()
    f = (fp or "").upper()
    if npin >= 60:
        return "CONN"
    if npin >= 4:
        # 4 脚以上一律当芯片/模块（含晶振 X、按键 SW 等）-> 正面
        return "IC"
    if npin == 3:
        return "Q"
    if npin == 2:
        if d.startswith("LED"):
            return "LED"
        # 按键/开关是机电件，放正面（不是背面贴片电阻）
        if f.startswith(("KEY-", "SW-", "BTN")) or d.startswith(("SW", "KEY", "BTN")):
            return "IC"
        # LED 封装就是 LED（B12 血教训）：B12 有 8 颗 LED 的位号是 D1/D10001…，
        # 前缀不是 LED，旧逻辑只按位号判断，把它们当电阻丢到背面，
        # 违反用户铁律 C1「LED 只在正面」。封装名带 LED 一律判 LED。
        if "LED" in f:
            return "LED"
        return "R"
    return "X%d" % npin


def global_net_key(board, name):
    """匿名网加板前缀，全局网原样保留（与 B04 auth_model 同规则）。"""
    if not name:
        return None
    if name.startswith("$"):
        return "%s::%s" % (board, name)
    return name


def build_group(gname, meta):
    boards = meta["src"]
    devices, dev_pins = [], []
    nets = collections.defaultdict(list)
    binfo = {}

    for board in boards:
        p = os.path.join(TOOLS, "%s_batch" % gname.split("A")[0], "data",
                         "%s_board.json" % board)
        if not os.path.exists(p):
            # 有些组目录名与组名前缀不同（B13_LUT_REF）
            alt = [os.path.join(TOOLS, d, "data", "%s_board.json" % board)
                   for d in os.listdir(TOOLS) if d.endswith("_batch")]
            p = next((a for a in alt if os.path.exists(a)), None)
        if not p or not os.path.exists(p):
            log("  !! %s 缺 PCB dump" % board)
            continue
        d = json.load(open(p, encoding="utf-8"))
        # 器件型号（cname）来自 .work/models_all/<板>.json 的 devs[].part。
        # PCB dump 只有封装名，没有器件型号；而放器件进原理图必须用
        # 「库器件 uuid」，它由 (cname, fp) 共同决定 —— 同一个封装可能对应
        # 不同芯片（如 PDIP-20_L25.9 既有 CD74HCT574EE4 又有 CD74HC245E）。
        # PCB dump **没有 id 字段**（只有 des/x/y/fp），所以不能用 cid 匹配。
        # models_all 的 devs 有 (x, y, angle, layer)，与 PCB dump 的
        # (x, y, rot, layer) 完全同源 —— 用坐标做键精确匹配。
        partmap = {}
        ma = os.path.join(WORK, "models_all", "%s.json" % board)
        if os.path.exists(ma):
            try:
                mm = json.load(open(ma, encoding="utf-8"))
                for dv in mm.get("devs") or []:
                    part = (dv.get("part") or "").strip()
                    if not part:
                        continue
                    # part 形如 "X6522WV-2X32H-C60D30-E80.1"，去掉尾部 .N
                    part = part.rsplit(".", 1)[0]
                    k = (round(float(dv.get("x") or 0), 2),
                         round(float(dv.get("y") or 0), 2),
                         int(dv.get("angle") or 0) % 360,
                         int(dv.get("layer") or 1))
                    partmap[k] = part
            except Exception:
                pass
        binfo[board] = {"n": len(d["comps"]), "nPads": d.get("nPads"),
                        "src": os.path.relpath(p, TOOLS),
                        "partmap": len(partmap)}
        local = {}
        for c in d["comps"]:
            des = str(c.get("des") or "")
            pins = c.get("pins") or []
            npin = len(pins)
            kind = classify(des, c.get("fp"), npin)
            ck = (round(float(c.get("x") or 0), 2),
                  round(float(c.get("y") or 0), 2),
                  int(c.get("rot") or 0) % 360,
                  int(c.get("layer") or 1))
            cname = partmap.get(ck, "") or ""
            gi = len(devices)
            local[des] = gi
            devices.append({
                "uid": c.get("id") or ("%s#%s" % (board, des)),
                "board": board, "ref": des,
                "dev": c.get("fp") or "", "name": cname,
                "cname": cname,
                "fp": c.get("fp") or "", "npin": npin, "kind": kind,
                "layer": int(c.get("layer") or 1),
            })
            pm = {}
            for pp in pins:
                nm = global_net_key(board, pp.get("net") or "")
                if not nm:
                    continue
                pm[str(pp["n"])] = nm
            dev_pins.append(pm)

        # 网 -> 成员
        for gi in range(len(devices) - len(local), len(devices)):
            for pin, nm in dev_pins[gi].items():
                nets[nm].append([gi, pin])

    out = {"group": gname, "boards_list": boards,
           "devices": devices, "dev_pins": dev_pins,
           "nets": {k: v for k, v in nets.items()}, "boards": binfo}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", default="")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()

    sp = split_projects()
    if a.all:
        todo = [k for k in sp if k != "B04A_CONV1"]
    elif a.group:
        todo = [k for k in sp if k.upper().startswith(a.group.upper())]
    else:
        log("必须 --group 或 --all")
        return 2

    log("待建模 %d 组" % len(todo))
    summary = []
    for gname in todo:
        meta = sp[gname]
        m = build_group(gname, meta)
        # 统计
        kinds = collections.Counter(d["kind"] for d in m["devices"])
        xboard = sum(1 for nm, mem in m["nets"].items()
                     if len({m["devices"][i]["board"] for i, _ in mem}) > 1)
        path = os.path.join(AUTH, "%s_model.json" % gname)
        json.dump(m, open(path, "w", encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        log("%-14s 板%-2d 器件%-4d 网%-4d 跨板网%-3d  %s"
            % (gname, len(m["boards"]), len(m["devices"]), len(m["nets"]),
               xboard, dict(kinds)))
        summary.append({"group": gname, "boards": len(m["boards"]),
                        "devices": len(m["devices"]), "nets": len(m["nets"]),
                        "xboard_nets": xboard, "kinds": dict(kinds)})

    json.dump(summary,
              open(os.path.join(AUTH, "group_models_summary.json"), "w",
                   encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    log("\n合计 %d 组" % len(summary))
    return 0


if __name__ == "__main__":
    sys.exit(main())
