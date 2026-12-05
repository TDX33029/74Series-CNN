#!/usr/bin/env python3
"""B05~B13 通用原理图渲染器（离线 dry-run + 在线渲染）。

设计原则（全部来自 B04 已验证实现，不自己发明）：
  1. 放件：sch_PrimitiveComponent.create({libraryUuid, uuid}, x, y, "", rot,
            false, true, true)。库映射按 "<cname>|<fp>" 查 place_ident_cache.json；
            组的 build 里 cname 全空，故退到 fp 缓存 / build 自带的 lib_uuid。
  2. 导线带网名：sch_PrimitiveWire.create([[x1,y1,x2,y2], "NET"]) 的网名直接
            进 Protel2 网表；无名导线传 ""，EDA 自动编号 $1Nxxxx。
  3. 网络标签一次只发一个（批量 16 个会 HTTP 500 + 静默回滚）。
  4. GND/+5V/+VLED 必须放电源符号（createNetFlag）。
  5. 原理图坐标 0.01 inch，IC 区标签全部放在 y<1652 的可纸面区；LED 区
            不带标签（照 B04，器件/电源符号可以放到 y>1652）。
  6. 跨板网通过 4 个 60 脚连接器引出；每脚一个标签/电源符号。

用法：
  python -I reconcile/render_group.py --group B05 --board 1 --dry-run
  python -I reconcile/render_group.py --group B05 --board 1
  python -I reconcile/render_group.py --group B05A_POOL1 --board 1 --stage parts

--dry-run 完全离线，只生成：
  .work/auth/<组>_layout_bN.json
  .work/auth/<组>_ledmod_bN.json
  .work/auth/<组>_connmap_bN.json
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AUTH = os.path.join(ROOT, ".work", "auth")
sys.path.insert(0, HERE)

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import ledmod  # noqa: E402  复用 B04 已实测的模块几何与 PIN_OFF

PWR = {"GND", "+5V", "+VLED", "+3V3", "VCC", "VDD", "AGND", "DGND"}
CONN_DEV = "cd6a313dd4244830a76d15be4aea185a"
CONN_LIB = "0819f05c4eef4c71ace90d822a990e87"
PWR_PINS = [(1, "GND"), (2, "GND"), (3, "GND"), (4, "GND"),
            (5, "+5V"), (6, "+5V"), (7, "+5V"), (8, "+5V"),
            (9, "+VLED"), (10, "+VLED")]
SIG_START = 11
SIG_END = 60
PER_CONN_SIG = 50            # 11..60
PER_SEAM_SIG = 100           # 2 个连接器 / 一条接缝

# IC 区（标签都在这里，必须在纸面内）
IC_X0, IC_Y0 = 200, 220
IC_COLS, IC_DX, IC_DY = 5, 400, 300
# LED 区（无标签，照 B04 可放到 y>1652）
LED_X0, LED_Y0 = 300, 1500
LED_PER_ROW, LED_DX, LED_DY = 12, 130, 150


def log(s):
    print(s, flush=True)


def js(s):
    return json.dumps(s, ensure_ascii=False)


def _j_compact(o):
    return json.dumps(o, ensure_ascii=False, separators=(",", ":"))


def ispwr(nm):
    return nm in PWR or nm.endswith("::GND")


def pwr_kind(nm):
    return "Ground" if "GND" in nm else "Power"


def pwr_net(nm):
    return "GND" if nm.endswith("::GND") else nm


def ename(nm, alias):
    return alias.get(nm, nm)


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def dump(p, obj):
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


# ---------------------------------------------------------------- 组名解析
def resolve_group(arg):
    sp = load(os.path.join(AUTH, "split_projects.json"))
    if arg in sp or os.path.exists(os.path.join(AUTH, arg + "_build.json")):
        return arg
    hits = [k for k in sp if k.upper().startswith(arg.upper())]
    if len(hits) == 1:
        return hits[0]
    raise SystemExit("组名 %r 无法唯一定位，候选: %s" % (arg, hits))


def board_name(group, n):
    """B05A_POOL1 -> B05A-1_POOL1（与 B04A-1_CONV1 命名一致）。"""
    m = re.match(r"^(B\d+A)_(.+)$", group)
    return "%s-%d_%s" % (m.group(1), n, m.group(2)) if m else "%s-%d" % (group, n)


def build_alias(build):
    """为本组生成合法网名。

    B04 的原名 B04-1_CONV1::$2N2604 -> AUTO_2N2604；本组同理，且对
    重名后缀加稳定 hash 消歧（B06 有 68 组重名后缀，不加会串网）。
    接缝网不含 '$'，保持原名不变，确保接缝两侧一致。
    """
    raw = set()
    for bd in build["boards"]:
        raw |= set(bd["nets"])
    used = set(raw)
    alias = {}
    for nm in sorted(raw):
        if "$" not in nm:
            continue
        m = re.search(r"\$+([A-Za-z0-9_]+)$", nm)
        base = "AUTO_" + (m.group(1) if m
                          else re.sub(r"[^A-Za-z0-9_]", "_", nm).strip("_"))
        cand = base
        if cand in used:
            cand = base + "_" + hashlib.sha1(nm.encode("utf-8")).hexdigest()[:6].upper()
            while cand in used:
                cand += "X"
        alias[nm] = cand
        used.add(cand)
    return alias


# ---------------------------------------------------------------- 库映射
def resolve_lib(dev, cache, b04_place):
    """返回 (uuid, lib, 来源)。build 的 cname 为空时不能精确命中缓存。"""
    cn, fp = dev.get("cname") or "", dev["fp"]
    exact = "%s|%s" % (cn, fp)
    if cn and exact in cache and cache[exact]:
        return cache[exact], dev.get("lib") or CONN_LIB, "cache:<cname>|<fp>"
    v = b04_place.get(exact) if cn else None
    if v and v.get("uuid"):
        return v["uuid"], v.get("lib") or CONN_LIB, "b04_place"
    hits = {u for k, u in cache.items() if k.endswith("|" + fp) and u}
    if len(hits) == 1:
        return next(iter(hits)), dev.get("lib") or CONN_LIB, "cache:<fp>"
    if dev.get("lib_uuid"):
        return dev["lib_uuid"], dev.get("lib") or CONN_LIB, "build.lib_uuid"
    return None, None, "MISSING"


# ---------------------------------------------------------------- 连接器表
# 物理模型（2026-12-05 用户明确，唯一规则；旧的「按边分上下两组」已彻底删除）：
#   一片纸 = 一块板，正面 = 第(2N-1)面，反面 = 第(2N)面；第2面贴第3面。
#   所以每道接缝只占一个面：板N 的反面(L2) 接 板N+1 的正面(L1)。
#   同一个面的两个连接器：靠胶装端在前、靠外侧端在后，前 50 个网进靠胶装端。
#   连接器属于哪个面、靠哪一端，全部由 pcb_bN.json 的 conns 实测 y 决定，
#   不按引脚号 —— L2 的奇偶行与 L1 相反（K73），按引脚号抄会整体错开 220.5 mil。
CONN_ANCHOR_DY = 29.881     # L2 bbox 中心 = 焊盘中心 + 29.881（L1 为 −29.881）


def _live_conns(group):
    """现场审计表 <工程根>/work/<组>_conn_live.json（conn_audit.py 生成）。

    ⚠ 磁盘 pcb_bN.json 的 conns 是建板时的计划值；端板整改（翻面/移位）之后
    已与 EDA 现场不符 —— B06~B10 实测全组都是过期数据（K74 同类事故）。
    只要现场表存在，一律以现场为准。
    """
    proj_root = os.path.dirname(os.path.dirname(ROOT))     # .../74Series-CNN
    p = os.path.join(proj_root, "work", "%s_conn_live.json" % group)
    if not os.path.exists(p):
        return None
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return None


def conn_faces(group, bno):
    """{1: [designator...], 2: [...]}，每个面按「靠胶装端 → 靠外侧端」排序。"""
    rows = []
    live = (_live_conns(group) or {}).get(str(bno)) or {}
    for d, r in live.items():
        if r.get("layer") in (1, 2) and r.get("cy") is not None:
            rows.append((int(r["layer"]), float(r["cy"]), d))
    if not rows:                                    # 没有现场表才退回磁盘
        p = load(os.path.join(AUTH, "%s_pcb_b%d.json" % (group, bno)))
        for d, v in (p.get("conns") or {}).items():
            layer = int(v[2])
            pad_cy = float(v[1]) - CONN_ANCHOR_DY if layer == 2 else float(v[1]) + CONN_ANCHOR_DY
            rows.append((layer, pad_cy, d))
    out = {}
    for layer in (1, 2):
        got = sorted([r for r in rows if r[0] == layer], key=lambda r: r[1])
        if got:
            out[layer] = [g[2] for g in got]
    return out


def pin_order(layer):
    """连接器引脚按「物理槽位」的顺序（先靠胶装端第1列上行、下行，再逐列外推）。

    正面(L1) 奇数脚在下行、偶数脚在上行；反面(L2) 恰好相反（K73）。
    所以按引脚号直接抄到反面会整体错开一行 220.5 mil —— 必须按这个顺序填。
    """
    if layer == 1:
        return [p for c in range(30) for p in (2 * c + 1, 2 * c + 2)]
    return [p for c in range(30) for p in (2 * c + 2, 2 * c + 1)]


def assign_face(nets, alias, names, layer):
    """把某个面的接缝网按物理槽位填进该面的连接器（names 靠胶装端在前）。"""
    if len(nets) > PER_CONN_SIG * len(names):
        raise ValueError("该面 %d 个接缝网超过 %d 个连接器容量"
                         % (len(nets), len(names)))
    order = pin_order(layer)
    out = {d: {} for d in names}
    for d in names:
        for p, n in PWR_PINS:
            out[d][p] = n
    for i, nm in enumerate(sorted(nets)):
        ci = 0 if i < PER_CONN_SIG else 1
        slot = SIG_START + (i if i < PER_CONN_SIG else i - PER_CONN_SIG)
        out[names[ci]][order[slot - 1]] = ename(nm, alias)
    # 没用到的脚保持无网（空字符串）。旧版本给它们编 SPARE_xx 填充名，
    # 结果同一块板两个面上的同名空脚被当成一个网，布线器要跨整块板去连，
    # 白白吃掉了通道（K68 那 100 多段填充铜就是这么来的）。
    for d in names:
        for p in range(SIG_START, SIG_END + 1):
            out[d].setdefault(p, "")
    return {d: {str(k): v for k, v in sorted(m.items())} for d, m in out.items()}


def build_connmap(bd, alias, faces):
    """f1 = 正面(L1)，承载与上一块的接缝；f2 = 反面(L2)，承载与下一块的接缝。"""
    conns, n_by_face = {}, {1: 0, 2: 0}
    for layer, key in ((1, "seam_up"), (2, "seam_dn")):
        nets = bd.get(key) or []
        if not nets:
            continue
        names = faces.get(layer) or []
        if not names:
            raise ValueError("板%d 第%d面没有连接器，却有 %d 个接缝网"
                             % (bd["board"], layer, len(nets)))
        conns.update(assign_face(nets, alias, names, layer))
        n_by_face[layer] = len(nets)
    return {"board": bd["board"], "per_conn_sig": PER_CONN_SIG,
            "by_face": {str(k): v for k, v in faces.items()},
            "f1": {d: conns[d] for d in faces.get(1, [])},
            "f2": {d: conns[d] for d in faces.get(2, [])},
            "n1": n_by_face[1], "n2": n_by_face[2]}


# ---------------------------------------------------------------- LED 模块
def model_pins(model):
    idx = {d["ref"]: i for i, d in enumerate(model["devices"])}
    return {r: {str(p): n for p, n in model["dev_pins"][i].items()}
            for r, i in idx.items()}


def infer_modules(bd, pins):
    """从权威模型推导标准 LED 模块（LED + Q + Rled + Rbase）。

    失败不丢件：被拒绝的器件全部走附属件（每脚一根带网名导线）路径。
    """
    byref = {x["ref"]: x for x in bd["front"] + bd["back"]}
    leds = [x["ref"] for x in bd["front"] if x["kind"] == "LED"]
    qs = [x["ref"] for x in bd["back"] if x["kind"] == "Q"]
    rs = [x["ref"] for x in bd["back"] if x["kind"] == "R"]
    used, mods, rejected = set(), [], []

    for led in leds:
        lp = pins.get(led, {})
        cnet, anet = lp.get("1"), lp.get("2")
        why = None
        qc = [q for q in qs if q not in used and cnet and pins[q].get("3") == cnet]
        if len(qc) != 1:
            why = "Q.pin3!=LED.pin1 (%d)" % len(qc)
        else:
            q = qc[0]
            if not ispwr(pins[q].get("2") or ""):
                why = "Q.pin2 非地 (%s)" % pins[q].get("2")
            else:
                rl = [r for r in rs if r not in used
                      and anet in pins[r].values()
                      and "+VLED" in pins[r].values()]
                if len(rl) != 1:
                    why = "Rled 候选 %d" % len(rl)
                else:
                    rled = rl[0]
                    qb = pins[q].get("1")
                    rb = [r for r in rs if r not in used and r != rled
                          and qb and qb in pins[r].values()]
                    if len(rb) != 1:
                        why = "Rbase 候选 %d" % len(rb)
                    else:
                        rbase = rb[0]
                        vp = [p for p, n in pins[rled].items() if n == "+VLED"]
                        bp = [p for p, n in pins[rbase].items() if n == qb]
                        if len(vp) != 1 or len(bp) != 1:
                            why = "极性不唯一 vled=%s base=%s" % (vp, bp)
                        else:
                            sp = "2" if bp[0] == "1" else "1"
                            sig = pins[rbase].get(sp)
                            if not sig:
                                why = "Rbase 信号端缺失"
                            else:
                                mods.append({
                                    "led": led, "q": q, "rled": rled,
                                    "rbase": rbase,
                                    "vled_pin": vp[0], "base_pin": bp[0],
                                    "rled_rot": 90 if vp[0] == "1" else 270,
                                    "rbase_rot": 90 if bp[0] == "1" else 270,
                                    "led_anode_net": anet,
                                    "qcoll_net": cnet, "qbase_net": qb,
                                    "sig_net": sig,
                                })
                                used |= {q, rled, rbase}
        if why:
            rejected.append((led, why))
    return mods, rejected


def build_ledmod(bd, pins, alias):
    mods, rejected = infer_modules(bd, pins)
    parts, wires, flags = [], [], []

    for i, ro in enumerate(mods):
        r, c = divmod(i, LED_PER_ROW)
        ox, oy = LED_X0 + c * LED_DX, LED_Y0 + r * LED_DY
        g = ledmod.module_geometry(ox, oy, ro["rled_rot"], ro["rbase_rot"])
        ctr = g["center"]
        for ref, key, rot, role in (
                (ro["rled"], "rled", ro["rled_rot"], "rled"),
                (ro["led"], "led", 270, "led"),
                (ro["q"], "q", 0, "q"),
                (ro["rbase"], "rbase", ro["rbase_rot"], "rbase")):
            parts.append({"ref": ref, "x": ctr[key][0], "y": ctr[key][1],
                          "rot": rot, "role": role, "module": ro["led"]})

        nets = {
            "vled_pin": ro["vled_pin"], "base_pin": ro["base_pin"],
            "anode_net": ro["led_anode_net"], "coll_net": ro["qcoll_net"],
            "base_net": ro["qbase_net"], "sig_net": ro["sig_net"],
        }
        # 模块内三段网也带真名：别名化后同名导线在网表里自然合并，
        # 不会因模块外还有成员而悬空（B04 的 need_name 坑）。
        for k in ("anode_net", "coll_net", "base_net"):
            nets[k + "_needs_name"] = True
        for pts, nm in ledmod.build_module(g["pins"], nets):
            wires.append({"pts": [int(v) for v in pts],
                          "net": nm or ""})

        vp = g["pins"]["rled1" if ro["vled_pin"] == "1" else "rled2"]
        flags.append({"kind": "Power", "net": "+VLED",
                      "x": vp[0], "y": vp[1] - 8})
        qe = g["pins"]["qE"]
        flags.append({"kind": "Ground", "net": "GND",
                      "x": qe[0], "y": qe[1] + 8})

    in_module = set()
    for ro in mods:
        in_module |= {ro["led"], ro["q"], ro["rled"], ro["rbase"]}
    generic = []
    for x in bd["front"] + bd["back"]:
        if x["kind"] not in ("LED", "Q", "R") or x["ref"] in in_module:
            continue
        generic.append(x["ref"])

    rows = (len(mods) + LED_PER_ROW - 1) // LED_PER_ROW
    gy0 = LED_Y0 + rows * LED_DY + 60
    for j, ref in enumerate(generic):
        x = next(q for q in bd["front"] + bd["back"] if q["ref"] == ref)
        r, c = divmod(j, LED_PER_ROW)
        cx, cy = LED_X0 + c * LED_DX, gy0 + r * LED_DY
        kind = x["kind"]
        rot = 90 if kind == "R" else (270 if kind == "LED" else 0)
        parts.append({"ref": ref, "x": cx, "y": cy, "rot": rot,
                      "role": "generic", "module": ""})
        # B04 实测偏移表（reconcile/ledmod.py PIN_OFF）：R 键 "r"，LED 键 "led"。
        # generic 的 LED 统一 rot270（与模块内 LED 一致）。
        if kind == "LED":
            rot = 270
            parts[-1]["rot"] = rot
        off_table = ledmod.PIN_OFF
        key = ("r" if kind == "R" else "led" if kind == "LED" else "q", rot)
        offs = off_table.get(key, {})
        for pin, nm in sorted(pins.get(ref, {}).items()):
            on = offs.get(str(pin))
            if not on:
                continue
            px, py = cx + on[0], cy + on[1]
            ex = (12 if on[0] > 0 else -12) if on[0] else 0
            ey = (12 if on[1] > 0 else -12) if on[1] else 0
            if not ex and not ey:
                ey = -12
            # 🚨 EDA 的 sch_PrimitiveWire.create **只接受水平/垂直导线**。
            # B08 板7 实测：45° 斜线在**任何坐标**都返回 `create failed!`
            # （连空白区 (100,100)->(112,88) 也失败），横/竖线全部成功。
            # 旧代码在这里把 pin 斜着引出（ex 与 ey 同时非 0），导致 Q 管的
            # pin2/pin3 导线永远建不出来 -> 网表里该脚消失 -> accept 报孤立脚。
            # 修法：引出线走「先水平、再垂直」两段折线。
            if ex and ey:
                wires.append({"pts": [px, py, px + ex, py], "net": nm})
                wires.append({"pts": [px + ex, py, px + ex, py + ey], "net": ""})
            else:
                wires.append({"pts": [px, py, px + ex, py + ey], "net": nm})
            if ispwr(nm):
                flags.append({"kind": pwr_kind(nm), "net": pwr_net(nm),
                              "x": px + ex, "y": py + ey})

    return {"parts": parts, "wires": wires, "flags": flags, "labels": [],
            "modules": len(mods), "generic": len(generic), "rejected": rejected}


def build_layout(bd, bno=None, n_boards=None):
    ics = [x for x in bd["front"] if x["kind"] == "IC"]
    parts = []
    for i, x in enumerate(ics):
        r, c = divmod(i, IC_COLS)
        parts.append({"ref": x["ref"], "cname": x.get("cname") or "",
                      "fp": x["fp"], "x": IC_X0 + c * IC_DX,
                      "y": IC_Y0 + r * IC_DY, "rot": 0, "kind": "IC"})
    cx1 = 1950
    # 中间板：上边 J1(正)/J2(背)、下边 J3(正)/J4(背)；
    # 顶端板：同一面（背面）下边 J3 + 上边 J4；底端板：同一面（正面）上边 J1 + 下边 J2。
    names = ("J1", "J2", "J3", "J4")
    if n_boards and n_boards > 1 and bno == 1:
        names = ("J3", "J4")
    elif n_boards and n_boards > 1 and bno == n_boards:
        names = ("J1", "J2")
    coords = {"J1": (1950, 2928), "J2": (2150, 2928),
              "J3": (1950, 300), "J4": (2150, 300)}
    conns = [{"name": n, "x": coords[n][0], "y": coords[n][1]} for n in names]
    # 外部 2x32 排针符号单独放在右侧空白区；64 脚标签由 labels 阶段统一贴
    for e in (bd.get("ext_conns") or []):
        parts.append({"ref": e["ref"], "cname": "", "fp": e["fp"],
                      "lib": e.get("lib"), "lib_uuid": e.get("device"),
                      "x": 2600, "y": 300, "rot": 0, "kind": "EXT"})
    return {"board": bd["board"], "parts": parts, "connectors": conns}


# ---------------------------------------------------------------- 离线准备
def prepare(group, bno, build, model, alias, cache, b04_place):
    bd = build["boards"][bno - 1]
    pins = model_pins(model)

    lay = build_layout(bd, bno, len(build["boards"]))
    lm = build_ledmod(bd, pins, alias)
    cm = build_connmap(bd, alias, conn_faces(group, bno))

    # 补 LED 区器件元数据
    meta = {x["ref"]: x for x in bd["front"] + bd["back"]}
    _eh = load(os.path.join(AUTH, "ext_headers.json"))["headers"]
    ext = next((e for e in _eh if e["group"] == group and int(e["board"]) == bno), None)
    if ext:
        meta[ext["ref"]] = {"ref": ext["ref"], "cname": "", "fp": ext["fp"],
                            "lib": ext["lib"], "lib_uuid": ext["device"],
                            "kind": "EXT"}
    for p in lm["parts"]:
        src = meta.get(p["ref"], {})
        p.setdefault("cname", src.get("cname") or "")
        p.setdefault("fp", src.get("fp") or "")
        p.setdefault("kind", src.get("kind") or "")

    # ---- 自检 ----
    placed = [p["ref"] for p in lay["parts"] + lm["parts"]]
    want = [x["ref"] for x in bd["front"] + bd["back"]]
    if ext:
        want.append(ext["ref"])
    dup = [r for r, n in collections.Counter(placed).items() if n > 1]
    missing = sorted(set(want) - set(placed))
    extra = sorted(set(placed) - set(want))

    libstat = collections.Counter()
    nolib = []
    for x in bd["front"] + bd["back"] + ([meta[ext["ref"]]] if ext else []):
        uu, lib, src = resolve_lib(x, cache, b04_place)
        libstat[src] += 1
        if not uu:
            nolib.append((x["ref"], x.get("cname"), x["fp"]))

    # 每脚覆盖：模块 9 脚/件组 + 附属件逐脚
    modrefs = set()
    for ro in infer_modules(bd, pins)[0]:
        modrefs |= {ro["led"], ro["q"], ro["rled"], ro["rbase"]}
    # 只有 LED/Q/R 靠导线连接；IC 脚靠 NetLabel（在线阶段按 build nets 贴）
    need_pins = {(x["ref"], p) for x in bd["front"] + bd["back"]
                 if x["kind"] in ("LED", "Q", "R")
                 for p in pins.get(x["ref"], {})}
    got_mod_pins = set()
    for ro in infer_modules(bd, pins)[0]:
        for r, k in ((ro["led"], "led"), (ro["q"], "q"),
                     (ro["rled"], "rled"), (ro["rbase"], "rbase")):
            for p in pins.get(r, {}):
                got_mod_pins.add((r, p))
    got_generic_pins = {(p["ref"], pn) for p in lm["parts"]
                        if p.get("role") == "generic" for pn in pins.get(p["ref"], {})}
    uncovered = sorted(need_pins - got_mod_pins - got_generic_pins)

    badnet = [w["net"] for w in lm["wires"]
              if w["net"] and w["net"] not in set(bd["nets"]) | set(bd["power"])]

    return {"board": bd, "layout": lay, "ledmod": lm, "connmap": cm,
            "ext": ext, "dup": dup, "missing": missing, "extra": extra,
            "libstat": libstat, "nolib": nolib,
            "uncovered": uncovered, "badnet": badnet,
            "need_pins": need_pins, "alias": alias}


def print_report(group, bno, build, r):
    bd, lay, lm, cm = r["board"], r["layout"], r["ledmod"], r["connmap"]
    alias = r["alias"]
    n_signal = len([n for n in bd["nets"] if not ispwr(n)])
    n_anon = sum(1 for n in bd["nets"] if n in alias)
    log("=" * 92)
    log("组 %s  板 %d  板名 %s  dry-run（完全离线，未碰 EDA）"
        % (group, bno, board_name(group, bno)))
    log("=" * 92)
    log("构建: 共 %d 板；本板 front=%d (IC %d + LED %d) / back=%d (Q %d + R %d)"
        % (build["n_boards"], len(bd["front"]),
           sum(1 for x in bd["front"] if x["kind"] == "IC"),
           sum(1 for x in bd["front"] if x["kind"] == "LED"),
           len(bd["back"]),
           sum(1 for x in bd["back"] if x["kind"] == "Q"),
           sum(1 for x in bd["back"] if x["kind"] == "R")))
    log("器件数: build front+back = %d；实际放置 = %d（IC区 %d + LED区 %d）"
        "  重复 %d / 漏 %d / 多 %d"
        % (len(bd["front"]) + len(bd["back"]),
           len(lay["parts"]) + len(lm["parts"]),
           len(lay["parts"]), len(lm["parts"]),
           len(r["dup"]), len(r["missing"]), len(r["extra"])))
    log("网表条目数: build nets = %d（电源 %d + 信号 %d）；"
        "EDA 合法网名 %d，其中匿名网别名替换 %d，别名表总数 %d"
        % (len(bd["nets"]), len(bd["power"]), n_signal,
           len(bd["nets"]), n_anon, len(alias)))
    log("LED 区: 标准模块 %d + 附属件 %d；导线 %d（带网名 %d / 无名 %d）；"
        "电源符号 %d；被拒绝模块 %d"
        % (lm["modules"], lm["generic"], len(lm["wires"]),
           sum(1 for w in lm["wires"] if w["net"]),
           sum(1 for w in lm["wires"] if not w["net"]),
           len(lm["flags"]), len(lm["rejected"])))
    if lm["rejected"]:
        log("  被拒绝模块（已走逐脚导线）: %s" % lm["rejected"][:6])
    log("库映射: 缺库映射器件 = %d" % len(r["nolib"]))
    log("  来源分布: %s" % dict(r["libstat"]))
    log("  说明: 本组 build 的 cname 全部为空，无法按 <cname>|<fp> 精确命中缓存；"
        "按 fp / build.lib_uuid 解析（build.lib_uuid 由已通过的 build_group_list.py 写入）")
    if r["nolib"]:
        log("  !! 缺库: %s" % r["nolib"][:10])
    log("IC 引脚: build nets 中本板引脚 %d 个；LED区逐脚覆盖缺口 %d；"
        "非法导线网名 %d"
        % (len(r["need_pins"]), len(r["uncovered"]), len(r["badnet"])))
    if r["uncovered"]:
        log("  !! 未覆盖脚: %s" % r["uncovered"][:8])
    if r["badnet"]:
        log("  !! 坏网名: %s" % r["badnet"][:8])
    log("连接器: 每个 60 脚（1-4 GND / 5-8 +5V / 9-10 +VLED / 11-60 信号）")
    log("  正面(L1) = 与上一块的接缝 %d 网 -> %s"
        % (cm["n1"], " + ".join("%s %d" % (d, min(cm["n1"], PER_CONN_SIG)) for d in cm["f1"])
           or "无"))
    log("  反面(L2) = 与下一块的接缝 %d 网 -> %s"
        % (cm["n2"], " + ".join("%s %d" % (d, min(cm["n2"], PER_CONN_SIG)) for d in cm["f2"])
           or "无"))

    # 接缝闭环：本板第2面 必须与 下一块第3面 同网
    errs = []
    if bno < build["n_boards"]:
        nxt = build_connmap(build["boards"][bno], alias,
                            conn_faces(group, bno + 1))
        a = set()
        for d in cm["f2"]:
            a |= set(cm["f2"][d].values())
        b = set()
        for d in nxt["f1"]:
            b |= set(nxt["f1"][d].values())
        pwr = set(PWR)
        if a - pwr != b - pwr:
            errs.append("接缝 %d|%d 不一致: 仅第2面 %d / 仅第3面 %d"
                        % (bno, bno + 1, len(a - pwr - b), len(b - pwr - a)))
    log("接缝闭环: %s" % (errs or ("一致" if bno < build["n_boards"] else "末板无反面无接缝")))

    ok = not (r["dup"] or r["missing"] or r["extra"] or r["nolib"]
              or r["uncovered"] or r["badnet"] or errs)
    log("离线判定: %s" % ("PASS" if ok else "FAIL"))

    # 60 脚逐脚表
    for which in ("f1", "f2"):
        for name in sorted(cm[which], key=lambda s: int(s[1:])):
            log("-" * 92)
            log("%s (%s) 60 脚逐脚分配" % (name, which))
            mp = cm[which][name]
            for p in range(1, 61):
                log("  %-2s pin%02d  %s" % (name, p, mp[str(p)]))
    log("-" * 92)
    return ok


# ---------------------------------------------------------------- 在线渲染
class Eda:
    """限定到本组工程窗口的 EDA 桥（B04 的 br.py 泛化版）。"""
    PORTS = range(49620, 49630)
    SKILL = r"C:\Users\Lenovo\.zcode\skills\easyeda-api"

    def __init__(self, proj_uuid):
        self.uuid = proj_uuid
        self.win = None
        self.port = self._port() or self._start()

    def _port(self):
        import urllib.request
        for p in self.PORTS:
            try:
                import json as _j
                d = _j.load(urllib.request.urlopen(
                    "http://127.0.0.1:%d/health" % p, timeout=2))
                if d.get("service") == "easyeda-bridge":
                    return p
            except Exception:
                pass
        return None

    def _start(self):
        import subprocess
        import time
        import urllib.request
        p = self._port()
        if p:
            return p
        log("  桥未运行，启动中")
        logf = open(os.path.join(AUTH, "bridge_%s.log" % self.uuid[:8]),
                    "a", encoding="utf-8")
        subprocess.Popen(["node", os.path.join(self.SKILL, "scripts",
                                                "bridge-server.mjs")],
                         stdout=logf, stderr=logf,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        for _ in range(20):
            time.sleep(1)
            p = self._port()
            if p:
                return p
        raise RuntimeError("EDA 桥启动失败")

    def _windows(self):
        import json as _j
        import urllib.request
        d = _j.load(urllib.request.urlopen(
            "http://127.0.0.1:%d/eda-windows" % self.port, timeout=5))
        return d.get("windows") or []

    def find(self):
        import json as _j
        import urllib.request
        for w in self._windows():
            wid = w.get("windowId")
            try:
                req = urllib.request.Request(
                    "http://127.0.0.1:%d/execute" % self.port,
                    data=_j.dumps({
                        "code": "var p=await eda.dmt_Project.getCurrentProjectInfo();"
                                "return p&&p.uuid;",
                        "windowId": wid}).encode("utf-8"),
                    headers={"Content-Type": "application/json"})
                d = _j.load(urllib.request.urlopen(req, timeout=20))
                if d.get("success") and d.get("result") == self.uuid:
                    return wid
            except Exception:
                pass
        return None

    def ex(self, code, timeout=180):
        import json as _j
        import time
        import urllib.request
        if not self.win:
            self.win = self.find()
        if not self.win:
            raise RuntimeError("未找到工程窗口 %s" % self.uuid)
        req = urllib.request.Request(
            "http://127.0.0.1:%d/execute" % self.port,
            data=_j.dumps({"code": code, "windowId": self.win}).encode("utf-8"),
            headers={"Content-Type": "application/json"})
        d = _j.load(urllib.request.urlopen(req, timeout=timeout))
        if not d.get("success"):
            raise RuntimeError("EDA 调用失败: %s" % str(d.get("error") or d)[:300])
        return d.get("result")


def online(group, bno, args, build, model, alias, r):
    sp = load(os.path.join(AUTH, "split_projects.json"))
    if group not in sp:
        raise SystemExit("split_projects.json 缺组 %s" % group)
    eda = Eda(sp[group]["uuid"])
    bd, lay, lm, cm = r["board"], r["layout"], r["ledmod"], r["connmap"]
    name = board_name(group, bno)

    page = args.page
    if not page:
        res = eda.ex("""
        var bs = await eda.dmt_Board.getAllBoardsInfo();
        var b = (bs||[]).find(function(x){return x.name === %s;});
        if(!b) return {err:'no board', names:(bs||[]).map(function(x){return x.name;})};
        var pg = (b.schematic && b.schematic.page || [])[0];
        return {page: pg && pg.uuid, name: b.name};
        """ % js(name), timeout=180)
        if not res or res.get("err") or not res.get("page"):
            raise RuntimeError("找不到板 %s: %s" % (name, res))
        page = res["page"]
        log("  图纸 %s (%s)" % (page, res.get("name")))

    eda.ex("await eda.dmt_EditorControl.openDocument(%s);"
           "await eda.dmt_EditorControl.waitForDocumentReady(%s);return {ok:1};"
           % (js(page), js(page)), timeout=180)
    cur = eda.ex("try{return String(eda.dmt_EditorControl.getCurrentDocumentUuid());}"
                 "catch(e){return null;}", timeout=180)
    log("  前台文档复核: %s" % cur)

    stage = args.stage
    if stage in ("all", "clear"):
        # B06 板2 血教训：单轮 clear 报「器件 0」，页面上却还有 124 个残留件
        # （全部是旧位号的拷贝），于是 parts 阶段又放一遍 -> 78 个坐标重复、
        # 网表多 120 个器件、T4 FAIL。原因：`delete` 后 `get(id)` 可能返回 null，
        # 单轮里 `if(!o) continue;` 把这类 id 跳过了，永远清不掉。
        # 对策：**多轮清理直到页面真的没有 part/netflag/netport**，最多 6 轮。
        tot = {"parts": 0, "wires": 0, "attrs": 0, "rounds": 0}
        for _ in range(6):
            c = eda.ex("""
            var ids = await eda.sch_PrimitiveComponent.getAllPrimitiveId();
            var kill = [];
            for(var id of (ids||[])){
              // 拿不到对象也照样删 —— 看不见的残留件才是真麻烦
              var o = await eda.sch_PrimitiveComponent.get(id);
              var t = o && o.getState_ComponentType && o.getState_ComponentType();
              if(!o) kill.push(id);
              else if(t==='part'||t==='netflag'||t==='netport') kill.push(id);
            }
            if(kill.length) await eda.sch_PrimitiveComponent.delete(kill);
            var w = await eda.sch_PrimitiveWire.getAllPrimitiveId();
            if(w && w.length) await eda.sch_PrimitiveWire.delete(w);
            var at = await eda.sch_PrimitiveAttribute.getAllPrimitiveId();
            if(at && at.length) await eda.sch_PrimitiveAttribute.delete(at);
            var left = await eda.sch_PrimitiveComponent.getAllPrimitiveId();
            var nleft = 0;
            for(var id2 of (left||[])){
              var o2 = await eda.sch_PrimitiveComponent.get(id2);
              var t2 = o2 && o2.getState_ComponentType && o2.getState_ComponentType();
              if(!o2 || t2==='part'||t2==='netflag'||t2==='netport') nleft++;
            }
            return {parts:kill.length, wires:(w||[]).length,
                    attrs:(at||[]).length, left:nleft};
            """, timeout=400)
            tot["parts"] += c.get("parts", 0)
            tot["wires"] += c.get("wires", 0)
            tot["attrs"] += c.get("attrs", 0)
            tot["rounds"] += 1
            log("  清空 第%d轮: 删器件/符号 %d 导线 %d 属性 %d，剩余 %d"
                % (tot["rounds"], c.get("parts", 0), c.get("wires", 0),
                   c.get("attrs", 0), c.get("left", 0)))
            if not c.get("left"):
                break
        else:
            raise RuntimeError("清空 6 轮仍有残留，拒绝继续（会放重复件）")
        if stage == "clear":
            return

    cache = load(os.path.join(AUTH, "place_ident_cache.json"))
    b04_place = load(os.path.join(AUTH, "place_ident.json"))
    meta = {x["ref"]: x for x in bd["front"] + bd["back"]}
    if r.get("ext"):
        meta[r["ext"]["ref"]] = {"ref": r["ext"]["ref"], "cname": "",
                                 "fp": r["ext"]["fp"], "lib": r["ext"]["lib"],
                                 "lib_uuid": r["ext"]["device"], "kind": "EXT"}
    comp = {}

    if stage in ("all", "parts"):
        # B05 板4（132 件，全 52 板最大）实测：单件循环在第 7 件就挂死
        # （bridge pendingRequests 卡 1，宿主不再响应）。
        # 改为**每次调用批量创建 + 幂等跳过已存在的位号**：
        #   * 一次 HTTP 只放 CHUNK 件，先读回已有位号集合，已在的跳过，
        #     所以中途挂死/重跑都不会重复堆件
        #   * 每批后落一次盘（saveDocument），减小宿主事务体量
        import time
        todo = lay["parts"] + lm["parts"]
        CHUNK = 12
        comp = {}

        def readback():
            rr = eda.ex("""
            var ids = await eda.sch_PrimitiveComponent.getAllPrimitiveId();
            var out = {};
            for(var id of (ids||[])){
              var c = await eda.sch_PrimitiveComponent.get(id);
              if(!c) continue;
              if((c.getState_ComponentType && c.getState_ComponentType())!=='part') continue;
              var d = c.getState_Designator && c.getState_Designator();
              if(d) out[d] = id;
            }
            return out;
            """, timeout=300)
            return rr or {}

        comp = readback()
        if comp:
            log("  已存在器件 %d（幂等跳过）" % len(comp))
        remaining = [p for p in todo if p["ref"] not in comp]
        log("  待放 %d / 总 %d" % (len(remaining), len(todo)))

        # 库器件预检（B05 板4 血教训）：`SN74HC85N(LX)` 的 uuid
        # ddb4a649a39447fda21d96173ea1ede7 在库里是坏的 —— eda.lib_Device.get
        # 抛错，而 sch_PrimitiveComponent.create 直接**挂死宿主**（bridge
        # pendingRequests 卡死，不再响应任何调用，只能重启 EDA）。
        # 所以批量 create 之前必须先逐个 get 一遍，坏的直接排除并报出，
        # 绝不让它进 create 循环。
        uu2refs = {}
        for p in remaining:
            src = meta.get(p["ref"], {})
            uu, lib, how = resolve_lib(src, cache, b04_place)
            if uu:
                uu2refs.setdefault((lib, uu), []).append(p["ref"])
        bad_uu = set()
        if uu2refs:
            lst = [{"lib": k[0], "uu": k[1]} for k in uu2refs]
            rr = eda.ex("""
            var lst = %s, bad = [];
            for(var i=0;i<lst.length;i++){
              try{
                var d = await eda.lib_Device.get(lst[i].uu);
                if(!d) bad.push([lst[i].uu,'null']);
              }catch(e){ bad.push([lst[i].uu, String(e)]); }
            }
            return {bad:bad};
            """ % _j_compact(lst), timeout=420)
            for b in ((rr or {}).get("bad") or []):
                bad_uu.add(b[0])
                refs = uu2refs.get((None, b[0])) or []
                for (lib, uu), rs in uu2refs.items():
                    if uu == b[0]:
                        refs = rs
                log("  !! 坏库器件 %s 影响 %d 件: %s"
                    % (b[0], len(refs), refs[:6]))
            log("  库预检: %d 种封装, 坏 %d 种" % (len(lst), len(bad_uu)))
            if bad_uu:
                fail.extend([(r, "BAD_LIB_DEVICE", ",".join(sorted(bad_uu))[:40])
                             for u in bad_uu
                             for (lib, uu), rs in uu2refs.items() if uu == u
                             for r in rs])
                remaining = [p for p in remaining
                             if resolve_lib(meta.get(p["ref"], {}), cache,
                                            b04_place)[0] not in bad_uu]

        fail = []
        for bi in range(0, len(remaining), CHUNK):
            batch = remaining[bi:bi + CHUNK]
            items = []
            for p in batch:
                src = meta.get(p["ref"], {})
                uu, lib, how = resolve_lib(src, cache, b04_place)
                if not uu:
                    fail.append((p["ref"], src.get("fp"), how))
                    continue
                items.append({"ref": p["ref"], "lib": lib, "uu": uu,
                              "x": int(p["x"]), "y": int(p["y"]),
                              "rot": int(p.get("rot", 0))})
            if not items:
                continue
            done = None
            for attempt in range(3):
                try:
                    done = eda.ex("""
                    var items = %s;
                    var made = [], errs = [];
                    for(var i=0;i<items.length;i++){
                      var it = items[i];
                      try{
                        var c = await eda.sch_PrimitiveComponent.create(
                          {libraryUuid:it.lib, uuid:it.uu},
                          it.x, it.y, "", it.rot, false, true, true);
                        if(!c){ errs.push([it.ref,'null']); continue; }
                        var a = c.toAsync();
                        a.setState_Designator(it.ref);
                        // 必须 await：不 await 的话后续 create 会先提交，
                        // 位号被覆盖 -> EDA 自动编号 U1..，等于每件两个拷贝
                        await a.done();
                        var got = c.getState_Designator && c.getState_Designator();
                        if(got !== it.ref){ errs.push([it.ref,'designator='+got]); }
                        else { made.push(it.ref); }
                      }catch(e){ errs.push([it.ref, String(e)]); }
                    }
                    return {made:made, errs:errs};
                    """ % _j_compact(items), timeout=420)
                    break
                except Exception as e:
                    log("    批 %d 重试 %d: %s"
                        % (bi // CHUNK + 1, attempt + 1, str(e)[:70]))
                    time.sleep(4)
                    try:
                        eda.ex("try{await eda.dmt_EditorControl.openDocument(%s);}"
                               "catch(e){}return 1;" % js(page), timeout=120)
                    except Exception:
                        pass
            if done is None:
                fail.append(("batch@%d" % bi, "chunk failed", "http"))
                continue
            for e in (done.get("errs") or []):
                fail.append((e[0], "create", str(e[1])[:60]))
            try:
                eda.ex("try{await eda.dmt_EditorControl.saveDocument();}"
                       "catch(e){}return 1;", timeout=180)
            except Exception:
                pass
            log("    批 %d/%d: 成功 %d 失败 %d"
                % (bi // CHUNK + 1,
                   (len(remaining) + CHUNK - 1) // CHUNK,
                   len(done.get("made") or []), len(done.get("errs") or [])))

        comp = readback()
        ok = len([p for p in todo if p["ref"] in comp])
        log("  放件 %d/%d" % (ok, len(todo)))
        if ok < len(todo):
            left = [p["ref"] for p in todo if p["ref"] not in comp]
            log("  !! 缺 %d 件: %s" % (len(left), left[:15]))
        if fail:
            log("  !! 放件错误 %d 条: %s" % (len(fail), fail[:10]))

        # 重复件哨兵（B06 板2 血教训）：页面上的 part 数必须恰好等于本板器件
        # 数；多出来的就是旧位号残留拷贝（网表会多器件 -> T4 FAIL）。
        chk = eda.ex("""
        var ids = await eda.sch_PrimitiveComponent.getAllPrimitiveId();
        var n = 0, bypos = {}, dup = [];
        for(var id of (ids||[])){
          var o = await eda.sch_PrimitiveComponent.get(id);
          if(!o) continue;
          if((o.getState_ComponentType&&o.getState_ComponentType())!=='part') continue;
          n++;
          var k = (o.getState_X&&o.getState_X()) + "," + (o.getState_Y&&o.getState_Y());
          if(bypos[k]) dup.push(k); else bypos[k] = 1;
        }
        return {n:n, dup:dup.length, sample:dup.slice(0,6)};
        """, timeout=400)
        log("  页面 part %d（本板 %d），同坐标重复 %d"
            % (chk.get("n", 0), len(todo), chk.get("dup", 0)))
        if chk.get("dup"):
            raise RuntimeError("放件后出现同坐标重复件 %d 处（样例 %s）—— "
                               "多半是 clear 没清干净，拒绝继续"
                               % (chk.get("dup"), chk.get("sample")))
    else:
        rr = eda.ex("""
        var ids = await eda.sch_PrimitiveComponent.getAllPrimitiveId();
        var out = {};
        for(var id of (ids||[])){
          var c = await eda.sch_PrimitiveComponent.get(id);
          if(!c) continue;
          if((c.getState_ComponentType && c.getState_ComponentType())!=='part') continue;
          var d = c.getState_Designator && c.getState_Designator();
          if(d) out[d] = id;
        }
        return out;
        """, timeout=500)
        comp = rr or {}
        log("  读回器件 %d" % len(comp))

    if stage in ("all", "wires"):
        # B08 板7 / B12 板1 血教训：`sch_PrimitiveWire.create` 会偶发
        # `Error: create failed!`（宿主内部错误，不是网名或坐标问题）。
        # 旧代码只记一次失败就放过，结果该脚在网表里**完全消失** ->
        # accept 报「孤立脚」，但要等到整板渲染完才暴露，代价很高。
        # 现在每根导线重试 3 次，仍失败就**立刻抛错**，不带病往下走。
        import time
        done = bad = 0
        failed_wires = []
        for wi, w in enumerate(lm["wires"]):
            pts = ",".join(str(int(v)) for v in w["pts"])
            # 网名在离线文件里保持 build 键空间（便于校验），
            # 真正写进 EDA 前必须别名化（B04 实测：$ 开头的名不生效）。
            rr = None
            for attempt in range(5):
                try:
                    rr = eda.ex("""
                    try{ await eda.sch_PrimitiveWire.create([%s], %s); return {ok:1}; }
                    catch(e){ return {ok:0,e:String(e)}; }
                    """ % (pts, js(ename(w["net"], alias))), timeout=120)
                except Exception as e:
                    rr = {"ok": 0, "e": str(e)[:80]}
                if (rr or {}).get("ok"):
                    break
                # B08 板7 实测：`create failed!` 是页面**忙/未落盘**导致的
                # 暂时性拒绝，不是坐标问题（同一坐标隔几秒就能建）。
                # 所以每次失败先 saveDocument 刷新，再退避重试。
                try:
                    eda.ex("try{await eda.dmt_EditorControl.saveDocument();}"
                           "catch(e){}return 1;", timeout=120)
                except Exception:
                    pass
                time.sleep(1.5 * (attempt + 1))
            if (rr or {}).get("ok"):
                done += 1
            else:
                bad += 1
                failed_wires.append((w.get("net"), pts, (rr or {}).get("e")))
                if bad <= 5:
                    log("  !! 导线失败 %s [%s] -> %s"
                        % (w.get("net"), pts, (rr or {}).get("e")))
        log("  LED/附属导线 %d/%d" % (done, len(lm["wires"])))
        if failed_wires:
            raise RuntimeError(
                "有 %d 根导线重试 3 次仍失败（会让对应脚在网表里消失）：%s"
                % (len(failed_wires), failed_wires[:6]))
        fd = 0
        for f in lm["flags"]:
            rr = eda.ex("""
            try{ await eda.sch_PrimitiveComponent.createNetFlag(%s,%s,%d,%d);
                  return {ok:1}; }
            catch(e){ return {ok:0}; }
            """ % (js(f["kind"]), js(f["net"]), int(f["x"]), int(f["y"])),
                       timeout=120)
            fd += (rr or {}).get("ok", 0)
        log("  LED/附属电源符号 %d/%d" % (fd, len(lm["flags"])))

    def pins_of(pid):
        rr = eda.ex("""
        var c = await eda.sch_PrimitiveComponent.get(%s);
        if(!c) return {err:'nf'};
        var ps = await c.getAllPins();
        if(!ps) return {err:'np'};
        return {pins: ps.map(function(x){return {n:String(x.getState_PinNumber()),
                 x:x.getState_X(), y:x.getState_Y()};})};
        """ % js(pid), timeout=180)
        return (rr or {}).get("pins") or []

    def stick(x, y, nm):
        """一个标签/电源符号一次调用（批量会 HTTP 500 且静默回滚）。

        同样会偶发 `create failed!`（B08 板7 实测），必须重试：
        贴不上的标签 = 该脚在网表里消失 = accept 报孤立脚。
        """
        import time
        if ispwr(nm):
            code = ("try{ await eda.sch_PrimitiveComponent.createNetFlag(%s,%s,%d,%d);"
                    " return {ok:1}; } catch(e){ return {ok:0,e:String(e)}; }"
                    % (js(pwr_kind(nm)), js(pwr_net(nm)), int(round(x)), int(round(y))))
        else:
            code = ("try{ await eda.sch_PrimitiveAttribute.createNetLabel(%d,%d,%s);"
                    " return {ok:1}; } catch(e){ return {ok:0,e:String(e)}; }"
                    % (int(round(x)), int(round(y)), js(nm)))
        last = None
        for attempt in range(5):
            try:
                last = eda.ex(code, timeout=120)
            except Exception as e:
                last = {"ok": 0, "e": str(e)[:80]}
            if (last or {}).get("ok"):
                return last
            try:
                eda.ex("try{await eda.dmt_EditorControl.saveDocument();}"
                       "catch(e){}return 1;", timeout=120)
            except Exception:
                pass
            time.sleep(1.5 * (attempt + 1))
        return last or {"ok": 0, "e": "retry exhausted"}

    if stage in ("all", "labels"):
        net_of = {}
        for nm, mem in bd["nets"].items():
            for ref, pin in mem:
                net_of[(ref, str(pin))] = ename(nm, alias)
        if r["ext"]:
            for pin, nm in r["ext"]["pins"].items():
                net_of[(r["ext"]["ref"], str(pin))] = ename(nm, alias)
        total, fails = 0, []
        for ref in sorted({p["ref"] for p in lay["parts"]}):
            pid = comp.get(ref)
            if not pid:
                fails.append((ref, "无 primitiveId"))
                continue
            for q in pins_of(pid):
                nm = net_of.get((ref, q["n"]))
                if not nm:
                    continue
                one = stick(q["x"], q["y"], nm)
                if (one or {}).get("ok"):
                    total += 1
                else:
                    fails.append((ref, q["n"], one))
        log("  IC 引脚标签/电源符号 %d" % total)
        if fails:
            log("  !! 未贴全 %d: %s" % (len(fails), fails[:5]))
            # 贴不上 = 该脚在网表里消失 = accept 报孤立脚。不许静默通过。
            raise RuntimeError("有 %d 个引脚标签贴不上（重试 3 次仍失败）"
                               % len(fails))

    if stage in ("all", "conns"):
        n = 0
        present = {c["name"] for c in lay["connectors"]}
        for fi, which in enumerate(("f1", "f2")):
            names = sorted(cm[which], key=lambda s: int(s[1:]))
            for i, name in enumerate(names):
                if name not in present:
                    continue
                x = 1950 + (fi * 2 + i % 2) * 200
                y = 300 + fi * 800
                rr = eda.ex("""
                var c = await eda.sch_PrimitiveComponent.create(
                  {libraryUuid:%s, uuid:%s}, %d, %d, "", 0, false, true, true);
                if(!c) return {err:'null'};
                var a = c.toAsync(); a.setState_Designator(%s); await a.done();
                return {id:c.getState_PrimitiveId()};
                """ % (js(CONN_LIB), js(CONN_DEV), x, y, js(name)), timeout=180)
                if not (rr or {}).get("id"):
                    log("  !! %s 放置失败 %s" % (name, rr))
                    continue
                mp = cm[which][name]
                for q in pins_of(rr["id"]):
                    nm = mp.get(q["n"])
                    if nm:
                        stick(q["x"], q["y"], nm)
                        n += 1
        log("  连接器脚标签 %d" % n)

    if stage in ("all", "netlist", "dump"):
        rr = eda.ex("""
        var f = await eda.sch_ManufactureData.getNetlistFile("v","Protel2");
        if(!f) return {err:'null'};
        return {size:f.size, text: await f.text()};
        """, timeout=300)
        text = (rr or {}).get("text") or ""
        if not text:
            log("  !! 网表导出失败 %s" % rr)
        else:
            flat = text.replace("\r\n", "\n").replace("\r", "\n")
            mine = {x["ref"] for x in bd["front"] + bd["back"]}
            found = sum(1 for r in mine
                        if ("\n" + r + "-") in flat or ("\n" + r + "\n") in flat)
            ratio = found / float(len(mine)) if mine else 1.0
            log("  网表归属: 本板 %d 器件命中 %d (%.1f%%)"
                % (len(mine), found, 100 * ratio))
            if ratio < 0.95:
                raise RuntimeError("网表不是本板（前台文档被抢），拒绝落盘")
            p = os.path.join(AUTH, "%s_netlist_b%d.net" % (group, bno))
            with open(p, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
            log("  网表 %d 字节 -> %s" % (rr.get("size"), p))

    eda.ex("try{await eda.dmt_EditorControl.saveDocument();}catch(e){} return {ok:1};",
           timeout=180)


# ---------------------------------------------------------------- main
# 接缝校验需要下一板数据，用模块级小缓存（只在本进程内）
model_cache = [None]
cache_cache = [None]
b04_cache = [None]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", required=True, help="B05 或完整组名 B05A_POOL1")
    ap.add_argument("--board", type=int, required=True)
    ap.add_argument("--dry-run", action="store_true", help="只做离线准备，不碰 EDA")
    ap.add_argument("--page", default=None, help="覆盖目标图纸 uuid")
    ap.add_argument("--stage", default="all",
                    choices=["all", "clear", "parts", "wires", "labels",
                             "conns", "netlist", "dump"])
    args = ap.parse_args()

    group = resolve_group(args.group)
    bno = args.board
    build = load(os.path.join(AUTH, "%s_build.json" % group))
    if not (1 <= bno <= build["n_boards"]):
        raise SystemExit("板号越界 1..%d" % build["n_boards"])
    mp = os.path.join(AUTH, "%s_model_renum.json" % group)
    if not os.path.exists(mp):
        mp = os.path.join(AUTH, "%s_model.json" % group)
    model = load(mp)
    alias = build_alias(build)
    cache = load(os.path.join(AUTH, "place_ident_cache.json"))
    b04_place = load(os.path.join(AUTH, "place_ident.json"))
    model_cache[0], cache_cache[0], b04_cache[0] = model, cache, b04_place

    r = prepare(group, bno, build, model, alias, cache, b04_place)
    ok = print_report(group, bno, build, r)

    for key, obj in (("layout", r["layout"]), ("ledmod", r["ledmod"]),
                     ("connmap", r["connmap"])):
        p = os.path.join(AUTH, "%s_%s_b%d.json" % (group, key, bno))
        dump(p, obj)
        log("-> %s" % p)

    if args.dry_run:
        log("dry-run 结束，未调用任何 EDA 接口")
        return 0 if ok else 1

    if not ok:
        log("离线自检未通过，拒绝在线渲染")
        return 1
    online(group, bno, args, build, model, alias, r)
    return 0


if __name__ == "__main__":
    sys.exit(main())
