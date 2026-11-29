#!/usr/bin/env python3
"""单板原理图放件 + PCB 同步 + 横放排版。一进程只处理一块板。

为什么一板一进程：EDA 连接器在连续 10-20 次调用后会失速（表现为
`board list` 返回 0 块 / `outline-get` 返回 {}），而一次重启要 40s。
把工作切成"一板一进程"，外层循环即可在失速时只重启一次、从断点继续。

放置路径（实测唯一可用）：
  `pcb add-component` 在本工程恒定失败（EDA_CALL_FAILED），
  必须 `sch place --uuid <库器件uuid>` → `sch save` → `pcb import-changes`。

排版（实测尺寸，不是焊盘包络）：
  * 连接器 bbox 高 390.5 mil，上下各留 20 → 可用高 2407.2 mil
  * **横放**：DIP 长轴沿 X。单列 6 片（6×378+5×20=2370），4 列（4×797+3×20=3250）
  * 竖放只有 2 片/列，板上仅 18 片，严重浪费 —— 不要再竖放
  * LED 横放单列可堆 17 片，列宽 290
  * Q/R 放背面（layer=2），横放

用法：
  python -I reconcile/land_one.py --board 3 --stage place
  python -I reconcile/land_one.py --board 3 --stage layout
  python -I reconcile/land_one.py --board 3 --stage verify
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLAN = os.path.join(ROOT, ".work", "auth", "B04_plan11_renum.json")
UUIDS = os.path.join(ROOT, ".work", "auth", "b04a_uuids.json")
PLACEID = os.path.join(ROOT, ".work", "auth", "place_ident.json")
SCHCOMPS = os.path.join(ROOT, ".work", "auth", "sch_comps.json")
GEOM = os.path.join(ROOT, ".work", "auth", "geom_real.json")
LEDGROUP = os.path.join(ROOT, ".work", "auth", "led_group.json")
PROJ = "55e025f4a40c4e6bbd30f7418396e7c3"
MM = 39.3700787
W_MIL, H_MIL = 100.0 * MM, 82.0 * MM
CONN_H = 390.5
CLEAR = 20.0
# 实测：J2 bbox y=11.8..402.2，J1 y=2826.1..3216.5（不是紧贴板边）。
# 可用区必须落在 402.2 与 2826.1 之间，两端各再让 20 的间隙。
Y_LO = 402.2 + CLEAR
Y_HI = 2826.1 - CLEAR
UH = Y_HI - Y_LO
EDGE = 30.0
GAP = 20.0
UW = W_MIL - 2 * EDGE
KEEP = ("J1", "J2")


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def call(*args):
    win = os.environ.get("EDA_WIN")
    cmd = ["easyeda"] + list(args) + ["--project", PROJ]
    if win:
        cmd += ["--window", win]
    env = dict(os.environ, MSYS_NO_PATHCONV="1")
    r = subprocess.run(cmd, capture_output=True, env=env, timeout=180)
    s = (r.stdout or b"").decode("utf-8", "replace") + \
        (r.stderr or b"").decode("utf-8", "replace")
    i = s.find("{")
    if i < 0:
        return None
    try:
        d = json.JSONDecoder().raw_decode(s[i:])[0]
        return d if d.get("ok") else None
    except Exception:
        return None


def pack(items):
    """横放列装箱。items=[(w,h,payload)] -> (总宽, 列列表)。

    列内顺序就是最终落位顺序；payload 原样带回，避免按尺寸反推器件。
    """
    if not items:
        return 0.0, []
    it = sorted(items, key=lambda z: (-z[1], -z[0]))
    cols = []
    for w, h, pl in it:
        for c in cols:
            if c[0] + GAP + h <= UH + 1e-9:
                c[0] += GAP + h
                c[1] = max(c[1], w)
                c[2].append((w, h, pl))
                break
        else:
            cols.append([h, w, [(w, h, pl)]])
    return sum(c[1] for c in cols) + GAP * (len(cols) - 1), cols


def plan_layout(devs, geom, lg=None):
    """返回 [(ref,x,y,rot,layer,w,h)]。

    布局规则（用户明确要求）：
      * 正面（layer=1）：IC 横放列装箱，从左往右排
      * 正面最右：LED 竖排一列（LED 长轴沿 Y）
      * 背面（layer=2）：每个 LED 的驱动 Q 和限流 R **放在该 LED 正下方（同 x）**，
        这样 LED→Q→R 只需短距离+过孔，不产生长走线
      * 剩余未配对的 Q/R 放背面空白处
      * 连接器 J1/J2 在背面（由 place 阶段设置 layer）
    """
    def wh(d):
        g = geom.get(d["fp"])
        return (g["w0"], g["h0"]) if g else (200.0, 100.0)

    res = []
    lgm = {}
    if lg:
        for k, v in lg.items():
            lgm[k] = v

    def kof(d):
        return "%s|%s" % (d["src"], d["uid"])

    # ---- 1) LED 与其 Q/R 归组 ----
    # led_group.json 里的 *_ref 是**源板旧编号**，与本板新编号不同，
    # 所以必须用 (src,uid) 定位器件，不能拿 ref 直接查。
    by_key = {}
    for d in devs:
        by_key["%s|%s" % (d["src"], d["uid"])] = d
    groups = []          # (led_dev, [q_dev, r_dev])
    used = set()
    for d in devs:
        if d["kind"] != "LED":
            continue
        g = lgm.get(kof(d))
        if not g:
            continue
        rm = set("%s|%s" % (x[0], x[1]) for x in
                 [(dd["src"], dd["uid"]) for dd in devs])
        if "%s|%s" % (g["q"][0], g["q"][1]) not in rm:
            continue
        if g.get("r_led") and "%s|%s" % (g["r_led"][0], g["r_led"][1]) not in rm:
            continue
        qd = by_key.get("%s|%s" % (g["q"][0], g["q"][1]))
        if not qd:
            continue
        rd = None
        if g.get("r_led"):
            rd = by_key.get("%s|%s" % (g["r_led"][0], g["r_led"][1]))
        rb = None
        if g.get("r_base"):
            rb = by_key.get("%s|%s" % (g["r_base"][0], g["r_base"][1]))
        groups.append((d, qd, rd, rb))
        used.add(d["ref"]); used.add(qd["ref"])
        if rd: used.add(rd["ref"])
        if rb: used.add(rb["ref"])

    lone_leds = [d for d in devs if d["kind"] == "LED" and d["ref"] not in used]
    lone_qr = [d for d in devs if d["kind"] in ("Q", "R") and d["ref"] not in used]

    # ---- 2) 正面 IC 区：横放列装箱 ----
    ics = [d for d in devs if d["kind"] == "IC"]
    ic_w = 0.0
    if ics:
        w_list = [(wh(d)[0], wh(d)[1], d) for d in ics]
        ic_w, cols = pack(w_list)
        x = EDGE
        for _u, cw, members in cols:
            y = Y_LO
            for w, h, d in members:
                res.append((d["ref"], x + cw / 2.0, y + h / 2.0, 0, 1, w, h))
                y += h + GAP
            x += cw + GAP
        ic_w = x - EDGE - GAP

    # ---- 3) 正面最右：LED 竖排 ----
    # LED 竖放：宽 120、高 290；一列可堆 (UH+GAP)//(290+GAP) 片
    LED_W, LED_H = 120.0, 290.2
    led_x_right = W_MIL - EDGE
    led_slots = int((UH + GAP) // (LED_H + GAP))
    leds_sorted = sorted([g[0] for g in groups] + lone_leds,
                         key=lambda d: d["ref"])
    led_pos = {}          # ref -> (x, y)
    led_cols = max(1, -(-len(leds_sorted) // max(1, led_slots)))
    x = led_x_right - led_cols * (LED_W + GAP) + GAP
    idx = 0
    for c in range(led_cols):
        y = Y_LO
        for _ in range(led_slots):
            if idx >= len(leds_sorted):
                break
            d = leds_sorted[idx]; idx += 1
            cx = x + c * (LED_W + GAP) + LED_W / 2.0
            res.append((d["ref"], cx, y + LED_H / 2.0, 90, 1, LED_W, LED_H))
            led_pos[d["ref"]] = (cx, y + LED_H / 2.0)
            y += LED_H + GAP
    led_block_w = led_cols * (LED_W + GAP)

    # ---- 4) 背面：每组的 Q + 限流R + 基极R 贴住该 LED（同 x）----
    # 实测拓扑：Q 集电极 -> LED 阳极，LED 阴极 -> 限流R -> GND，Q 基极 -> 基极R。
    # 所以这三个件放在该 LED 背面正下方，走线最短。
    for (led, qd, r_led, r_base) in groups:
        p = led_pos.get(led["ref"])
        if not p:
            continue
        cx = p[0]
        y = p[1] - LED_H / 2.0 + 4.0
        for gd in (qd, r_led, r_base):
            if gd is None:
                continue
            w, h = wh(gd)
            res.append((gd["ref"], cx, y + h / 2.0, 0, 2, w, h))
            y += h + 6.0

    # ---- 5) 背面剩余 Q/R：放 IC 区下方的空白 ----
    if lone_qr:
        w_list = [(wh(d)[0], wh(d)[1], d) for d in lone_qr]
        _w, cols = pack(w_list)
        x = EDGE
        for _u, cw, members in cols:
            y = Y_LO
            for w, h, d in members:
                res.append((d["ref"], x + cw / 2.0, y + h / 2.0, 0, 2, w, h))
                y += h + GAP
            x += cw + GAP

    return res, ic_w + led_block_w, 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", type=int, required=True)
    ap.add_argument("--stage", default="all",
                    choices=["all", "place", "layout", "verify", "wipe"])
    ap.add_argument("--wipe", action="store_true",
                    help="先清空页面上的非连接器器件再放（用于重编号后重做）")
    a = ap.parse_args()

    plan = json.load(open(PLAN, encoding="utf-8"))
    b = [x for x in plan["boards"] if x["board"] == a.board][0]
    uu = json.load(open(UUIDS, encoding="utf-8"))
    name = "B04A-%d_CONV1" % a.board
    if name not in uu:
        out("!! 无 uuid 缓存: %s" % name)
        return 1
    pcb, sch = uu[name]["pcb"], uu[name]["sch"]
    place_id = json.load(open(PLACEID, encoding="utf-8"))
    geom = json.load(open(GEOM, encoding="utf-8"))
    lg = json.load(open(LEDGROUP, encoding="utf-8")) if os.path.isfile(LEDGROUP) else {}
    devs = b["devices"]

    # 板名|uid -> (cname, fp)
    sc = json.load(open(SCHCOMPS, encoding="utf-8"))
    key = {}
    for bd, cs in sc.items():
        for c in cs:
            key["%s|%s" % (bd, c["uniqueId"])] = {
                "cname": (c.get("component") or {}).get("name") or "",
                "fp": (c.get("footprint") or {}).get("name") or ""}

    out("")
    out("=" * 90)
    out("%s  器件 %d" % (name, len(devs)))
    out("=" * 90)

    # 解析库 uuid
    miss = []
    for d in devs:
        k = key.get("%s|%s" % (d["src"], d["uid"]))
        d["_cname"] = k["cname"] if k else ""
        d["_fp"] = k["fp"] if k else ""
        p = place_id.get("%s|%s" % (d["_cname"], d["_fp"]))
        d["_lib"] = p["lib"] if p else None
        d["_uuid"] = p["uuid"] if p else None
        if not d["_uuid"]:
            miss.append(d["ref"])
    out("  身份解析 %d/%d" % (len(devs) - len(miss), len(devs)))
    for r in miss[:5]:
        out("    缺 %s" % r)
    if miss:
        return 1

    # 找页面
    pgs = (call("sch", "pages") or {}).get("result") or {}
    pg = None
    for q in pgs.get("pages") or []:
        if q.get("parentSchematicUuid") == sch:
            pg = q["uuid"]
            break
    if not pg:
        out("  !! 找不到页面")
        return 1

    if a.stage == "wipe" or a.wipe:
        cur = call("sch", "list", "--doc", pg)
        cc = ((cur or {}).get("result") or {}).get("components")
        if cc is None:
            out("  !! 读不到页面内容，放弃")
            return 2
        kill = [c["primitiveId"] for c in cc
                if c.get("componentType") == "part"
                and c.get("designator") not in KEEP]
        if kill:
            call("sch", "prim-delete", "--doc", pg, "--ids", ",".join(kill))
        call("sch", "save", "--doc", pg)
        call("pcb", "import-changes", "--doc", pcb)
        cur2 = call("pcb", "list", "--doc", pcb)
        c2 = ((cur2 or {}).get("result") or {}).get("components") or []
        pk = [x["primitiveId"] for x in c2
              if x.get("designator") not in KEEP]
        if pk:
            call("pcb", "delete", "--doc", pcb, "--ids", ",".join(pk))
        out("  清空：原理图删 %d，PCB 删 %d" % (len(kill), len(pk)))
        if a.stage == "wipe":
            return 0

    if a.stage in ("all", "place"):
        cur = call("sch", "list", "--doc", pg) or {}
        have = {c.get("designator") for c in (cur.get("result") or {}).get("components") or []
                if c.get("componentType") == "part"}
        # 原理图散开摆放：autoconnect 要给每个引脚放 net_label，
        # 器件挨太近会报 "label leaves the usable sheet area"。
        # 实测图幅 x 到 ~3600、y 到 ~2400 可用；按 12 列 × 间距 280 铺开，
        # 给每个器件左右各留 ~80 的标签空间。
        # 每个器件要占住约 300x300 的净空（本体 + 四向标签位），
        # 所以按 sqrt(N) 选列数，让器件均匀铺满整张图纸而不要挤成几条。
        import math as _m
        cols = max(3, int(_m.ceil(_m.sqrt(len(devs)))))
        sx = max(260, 3400 // max(1, cols))
        sy = max(260, 82 * 26 // max(1, cols))
        placed, failed = 0, []
        for idx, d in enumerate(devs):
            if d["ref"] in have:
                continue
            x = 220 + (idx % cols) * sx
            y = 200 + (idx // cols) * sy
            r = call("sch", "place", "--doc", pg, "--lib", d["_lib"],
                     "--uuid", d["_uuid"], "--x", str(x), "--y", str(y),
                     "--designator", d["ref"])
            if r:
                placed += 1
            else:
                failed.append(d["ref"])
        out("  sch place %d（已在 %d）失败 %d" % (placed, len(have), len(failed)))
        for r in failed[:5]:
            out("    失败 %s" % r)
        call("sch", "save", "--doc", pg)
        r = call("pcb", "import-changes", "--doc", pcb)
        after = ((r or {}).get("result") or {}).get("componentsAfter")
        out("  import-changes -> componentsAfter=%s" % after)

    if a.stage in ("all", "layout"):
        res, fw, bw = plan_layout(devs, geom, lg)
        out("  排版：正面宽 %.0f (%.0f%%)  背面宽 %.0f  可用 %.0f"
            % (fw, 100 * fw / UW, bw, UW))
        c = call("pcb", "list", "--doc", pcb)
        comps = ((c or {}).get("result") or {}).get("components")
        if not comps:
            out("  !! pcb list 返回空（EDA 调用失速），本轮放弃，请重启后重跑")
            return 2
        byref = {x.get("designator"): x for x in comps}
        mv = 0
        for (ref, cx, cy, rot, layer, w, h) in res:
            c2 = byref.get(ref)
            if not c2:
                continue
            patch = {"rotation": rot}
            if layer == 2:
                patch["layer"] = "bottom"
            call("pcb", "modify", "--doc", pcb, "--id", c2["primitiveId"],
                 "--patch", json.dumps(patch))
            r = call("pcb", "modify", "--doc", pcb, "--id", c2["primitiveId"],
                     "--center", "--x", "%.1f" % cx, "--y", "%.1f" % cy)
            mv += 1 if r else 0
        out("  排版落地 %d/%d" % (mv, len(res)))
        # 补救：EDA 偶尔会漏掉单条 modify。回读找"还在默认位置"的器件重试一次
        c3 = call("pcb", "list", "--doc", pcb, "--include-bbox")
        comps3 = ((c3 or {}).get("result") or {}).get("components") or []
        tgt = {r[0]: r for r in res}
        retry = []
        for x in comps3:
            bb = x.get("bbox") or {}
            if None in (bb.get("minY"), bb.get("minX")):
                continue
            if bb.get("minY", 0) < 0 or bb.get("minX", 0) < 0:
                retry.append(x)
        fixed = 0
        for x in retry:
            t = tgt.get(x.get("designator"))
            if not t:
                continue
            _r, cx, cy, rot, layer, _w, _h = t
            patch = {"rotation": rot}
            if layer == 2:
                patch["layer"] = "bottom"
            call("pcb", "modify", "--doc", pcb, "--id", x["primitiveId"],
                 "--patch", json.dumps(patch))
            r2 = call("pcb", "modify", "--doc", pcb, "--id", x["primitiveId"],
                      "--center", "--x", "%.1f" % cx, "--y", "%.1f" % cy)
            fixed += 1 if r2 else 0
        if retry:
            out("  补救重试 %d/%d" % (fixed, len(retry)))
        # 连接器 J1/J2 放背面（用户要求：背板两个连接器）。
        # 翻转 layer 会让 bbox 在 Y 上整体偏移（实测 +59.8），必须翻完再重新定位。
        cj = call("pcb", "list", "--doc", pcb, "--include-bbox")
        jl = [x for x in ((cj or {}).get("result") or {}).get("components") or []
              if x.get("designator") in KEEP]
        moved = 0
        for x in jl:
            r = call("pcb", "modify", "--doc", pcb, "--id", x["primitiveId"],
                     "--patch", json.dumps({"layer": "bottom"}))
            moved += 1 if r else 0
        # 翻转后按目标中心重新落位（J1 贴板顶，J2 贴板底）
        cj2 = call("pcb", "list", "--doc", pcb, "--include-bbox")
        for x in ((cj2 or {}).get("result") or {}).get("components") or []:
            if x.get("designator") not in KEEP:
                continue
            bb = x.get("bbox") or {}
            cy = bb.get("minY", 0) + (bb.get("maxY", 0) - bb.get("minY", 0)) / 2.0
            want = (H_MIL - 207.0) if x["designator"] == "J1" else 207.0
            call("pcb", "modify", "--doc", pcb, "--id", x["primitiveId"],
                 "--center", "--x", "%.1f" % (W_MIL / 2), "--y", "%.1f" % want)
        out("  连接器移到背面 %d/%d" % (moved, len(jl)))

    if a.stage in ("all", "verify"):
        c = call("pcb", "list", "--doc", pcb, "--include-bbox")
        comps = ((c or {}).get("result") or {}).get("components")
        if not comps:
            out("  !! pcb list 返回空（EDA 调用失速），本轮放弃，请重启后重跑")
            return 2
        boxes = []
        for x in comps:
            bb = x.get("bbox") or {}
            if None in (bb.get("minX"), bb.get("minY"),
                        bb.get("maxX"), bb.get("maxY")):
                continue
            boxes.append((x.get("designator"), bb["minX"], bb["minY"],
                          bb["maxX"], bb["maxY"], x.get("layer")))
        ov = []
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                p1, p2 = boxes[i], boxes[j]
                if p1[5] != p2[5]:
                    continue
                if (p1[1] < p2[3] - 0.5 and p2[1] < p1[3] - 0.5 and
                        p1[2] < p2[4] - 0.5 and p2[2] < p1[4] - 0.5):
                    ov.append((p1[0], p2[0]))
        oob = [x for x in boxes if x[1] < -1 or x[3] > W_MIL + 1
               or x[2] < -1 or x[4] > H_MIL + 1]
        out("  回验：器件 %d  重叠 %d  越界 %d" % (len(boxes), len(ov), len(oob)))
        for x in ov[:6]:
            out("    重叠 %s <-> %s" % x)
        for x in oob[:4]:
            out("    越界 %s" % x[0])
        return 0 if not ov and not oob else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
