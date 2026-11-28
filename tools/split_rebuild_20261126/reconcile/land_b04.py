#!/usr/bin/env python3
"""B04A 单板完整落地：原理图放全部器件 → 同步 PCB → 按焊盘包络排版 → 回验。

为什么是这个顺序（实测约束）：
  * `pcb add-component` 在本工程**一直失败**（EDA_CALL_FAILED，放连接器和 IC 都一样），
    只有「原理图 sch place → pcb import-changes」这条路径可用。
  * import-changes 把器件放在 PCB 默认位置，所以必须先同步、再统一改坐标。
  * `sch place --uuid` 必须用 `lib search` 返回的**库器件 uuid**；
    原理图里原有的 component.uuid 是工程内实例 id，放会报 not found in library。

身份解析（已踩过的两个坑）：
  * PCB 的 `uniqueId` 只在**单板内**唯一，跨板会重复（64 个 uid 撞了 158 个器件）。
    所以键一律用 `(board, uid)`。
  * 原 6 板原理图用的是占位器件（`={Manufacturer Part}` / `={Value}`），拿不到型号。
    真实型号在 `sch list` 的 `component.name` 里，无源件则在 `otherProperty.Value`。

用法：
  python -I reconcile/land_b04.py --board 1 --stage identity
  python -I reconcile/land_b04.py --board 1 --stage schematic
  python -I reconcile/land_b04.py --board 1 --stage layout
  python -I reconcile/land_b04.py --board 1 --stage verify
  python -I reconcile/land_b04.py --board 1 --stage all
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLAN = os.path.join(ROOT, ".work", "auth", "B04_final9.json")
BOARDS = os.path.join(ROOT, ".work", "bak_boardlist.json")
SCHCOMPS = os.path.join(ROOT, ".work", "auth", "sch_comps.json")
PLACEID = os.path.join(ROOT, ".work", "auth", "place_ident.json")
PROJ = "55e025f4a40c4e6bbd30f7418396e7c3"
WIN = os.environ.get("EDA_WIN", "aa89ab4e-8018-4070-834b-fe1a71594255")
MM = 39.3700787

W_MIL = 100.0 * MM
H_MIL = 82.0 * MM
CONN_BAND = 8.0 * MM
Y_LO = CONN_BAND
Y_HI = H_MIL - CONN_BAND
GAP = 20.0
LED_BAND_W = 240.0
EDGE = 30.0
KEEP = {"J1", "J2"}


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def run(args, timeout=300):
    env = dict(os.environ, MSYS_NO_PATHCONV="1")
    r = subprocess.run(["easyeda"] + args, capture_output=True, env=env,
                       timeout=timeout)
    txt = (r.stdout or b"").decode("utf-8", "replace") + \
          (r.stderr or b"").decode("utf-8", "replace")
    i = txt.find("{")
    d = None
    if i >= 0:
        try:
            d = json.JSONDecoder().raw_decode(txt[i:])[0]
        except Exception:
            d = None
    return (r.returncode == 0 and d is not None and d.get("ok") is True), d, txt


def pad_of(fp):
    """焊盘包络 (长, 宽) mil。"""
    m = re.search(r"L([\d.]+)-W([\d.]+)", fp or "")
    if m:
        L, W = float(m.group(1)), float(m.group(2))
        ls = re.search(r"LS([\d.]+)", fp or "")
        LS = float(ls.group(1)) if ls else W
        return L * MM, LS * MM
    if (fp or "").startswith("R0402"):
        return 80.0, 45.0
    if (fp or "").startswith("SOT-23"):
        return 138.0, 94.0
    if (fp or "").startswith("LED-TH"):
        return 197.0, 79.0
    return 200.0, 100.0


def load_json(p):
    return json.load(open(p, encoding="utf-8")) if os.path.isfile(p) else {}


def board_map():
    d = json.load(open(BOARDS, encoding="utf-8"))
    bs = (d.get("result") or d).get("boards") or d
    return {b["name"]: b for b in bs}


def page_uuid(sch_uuid):
    """--doc 必须用页面 uuid，不能是 schematic uuid。"""
    ok, d, _t = run(["sch", "pages", "--project", PROJ, "--window", WIN])
    if not ok or not d:
        return None
    pgs = (d.get("result") or d).get("pages") or []
    for p in pgs:
        if p.get("parentSchematicUuid") == sch_uuid:
            return p["uuid"]
    return None


def sch_list(pg):
    ok, d, _t = run(["sch", "list", "--doc", pg, "--project", PROJ,
                     "--window", WIN])
    if not ok or not d:
        return []
    return [c for c in (d.get("result") or {}).get("components") or []
            if c.get("componentType") == "part"]


def resolve(d, ident_bu, place):
    """(board,uid) -> 库器件 uuid。

    ident_bu 给 (board,uid)->{cname,fp}；place 给 "cname|fp"->库 uuid。
    """
    v = ident_bu.get("%s|%s" % (d["src"], d["uid"]))
    if not v:
        return None
    p = place.get("%s|%s" % (v["cname"], v["fp"]))
    return p["uuid"] if p else None


def plan_layout(devs):
    avail_h = Y_HI - Y_LO

    def pack(items, x_start, layer, vertical):
        if not items:
            return 0.0, []
        items = sorted(items, key=lambda d: -pad_of(d["fp"])[0])
        cols = []
        for d in items:
            L, Wd = pad_of(d["fp"])
            cw, ch = (Wd, L) if vertical else (L, Wd)
            for c in cols:
                if c[0] + GAP + ch <= avail_h + 1e-6:
                    c[0] += GAP + ch
                    c[1] = max(c[1], cw)
                    c[2].append((d, ch, cw))
                    break
            else:
                cols.append([ch, cw, [(d, ch, cw)]])
        res = []
        x = x_start
        for used, cw, lst in cols:
            y = Y_LO
            for d, ch, _cw in lst:
                res.append((d, x + cw / 2.0, y + ch / 2.0,
                            90 if vertical else 0, layer, cw, ch))
                y += ch + GAP
            x += cw + GAP
        return (x - x_start - GAP if cols else 0.0), res

    placed = []
    leds = [d for d in devs if d["kind"] == "LED"]
    ics = [d for d in devs if d["kind"] == "IC"]
    qs = [d for d in devs if d["kind"] == "Q"]
    rs = [d for d in devs if d["kind"] == "R"]

    # 横放（vertical=False）：长轴沿 X。实测横放 6 片/列 x 4 列 = 24 片/板，
    # 竖放只有 2 片/列 x 9 列 = 18 片/板。连接器占掉上下 410 mil 后高度只有 2407，
    # 竖放的长边 797 只能叠 2 层，是这里的致命点。
    led_w, lr = pack(leds, W_MIL - EDGE - LED_BAND_W, 1, False) if leds else (0.0, [])
    placed.extend(lr)
    ic_w, ir = pack(ics, EDGE, 1, False) if ics else (0.0, [])
    placed.extend(ir)
    bx = EDGE
    for grp in (qs, rs):
        if not grp:
            continue
        w, res = pack(grp, bx, 2, False)
        placed.extend(res)
        bx += w + GAP * 2
    return placed, ic_w + ((led_w + GAP) if led_w else 0.0), led_w


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", type=int, required=True)
    ap.add_argument("--stage", default="all",
                    choices=["all", "identity", "schematic", "layout", "verify"])
    a = ap.parse_args()

    spec = json.load(open(PLAN, encoding="utf-8"))
    b = [x for x in spec["boards"] if x["board"] == a.board][0]
    name = "B04A-%d_CONV1" % a.board
    bm = board_map()
    if name not in bm:
        out("  !! %s 不在工程里" % name)
        return 1
    pcb, sch = bm[name]["pcbUuid"], bm[name]["schematicUuid"]
    devs = b["devices"]

    ident_bu = load_json(SCHCOMPS)
    place = load_json(PLACEID)
    # ident_bu 现在是 {board: [comps...]}，摊平成 "board|uid"
    flat = {}
    if ident_bu and isinstance(next(iter(ident_bu.values())), list):
        for bd, cs in ident_bu.items():
            for c in cs:
                cn = (c.get("component") or {}).get("name") or ""
                fp = (c.get("footprint") or {}).get("name") or ""
                flat["%s|%s" % (bd, c["uniqueId"])] = {
                    "cname": cn, "fp": fp, "ref": c.get("designator")}
    else:
        flat = ident_bu

    out("")
    out("=" * 94)
    out("%s   器件 %d（IC %d LED %d Q %d R %d）"
        % (name, len(devs),
           sum(1 for d in devs if d["kind"] == "IC"),
           sum(1 for d in devs if d["kind"] == "LED"),
           sum(1 for d in devs if d["kind"] == "Q"),
           sum(1 for d in devs if d["kind"] == "R")))
    out("=" * 94)

    missing = [d for d in devs if not resolve(d, flat, place)]
    out("  身份解析 %d/%d" % (len(devs) - len(missing), len(devs)))
    for d in missing[:8]:
        v = flat.get("%s|%s" % (d["src"], d["uid"]))
        out("    缺 %s  %s/%s  %s" % (d["ref"], d["src"], d["uid"],
                                      (v or {}).get("cname", "?")))
    if a.stage == "identity":
        return 0 if not missing else 1

    pg = page_uuid(sch)
    if not pg:
        out("  !! 无页面")
        return 1

    if a.stage in ("all", "schematic"):
        existing = sch_list(pg)
        todel = [c["primitiveId"] for c in existing
                 if c.get("designator") not in KEEP]
        if todel:
            run(["sch", "prim-delete", "--doc", pg, "--project", PROJ,
                 "--window", WIN, "--ids", ",".join(todel)])
            out("  清理旧器件 %d" % len(todel))
        have = {c.get("designator") for c in existing if c.get("designator") in KEEP}

        okn2, failed, cols = 0, [], 14
        for idx, dd in enumerate(devs):
            ref = dd["ref"]
            if ref in have:
                continue
            du = resolve(dd, flat, place)
            if not du:
                failed.append((ref, "no-identity"))
                continue
            x = 150 + (idx % cols) * 230
            y = 150 + (idx // cols) * 130
            ok, _dr, t = run(["sch", "place", "--doc", pg, "--project", PROJ,
                              "--window", WIN, "--lib",
                              place["%s|%s" % (flat["%s|%s" % (dd["src"], dd["uid"])]["cname"],
                                               flat["%s|%s" % (dd["src"], dd["uid"])]["fp"])]["lib"],
                              "--uuid", du,
                              "--x", str(x), "--y", str(y), "--designator", ref])
            okn2 += 1 if ok else 0
            if not ok:
                failed.append((ref, t[:70].replace("\n", " ")))
        out("  sch place %d/%d  失败 %d" % (okn2, len(devs) - len(have), len(failed)))
        for f in failed[:6]:
            out("    %s  %s" % f)
        ok, _d, _t = run(["sch", "save", "--doc", pg, "--project", PROJ,
                          "--window", WIN])
        out("  sch save %s" % ("OK" if ok else "FAIL"))
        ok, d, t = run(["pcb", "import-changes", "--doc", pcb, "--project", PROJ,
                        "--window", WIN])
        r = (d.get("result") or {}) if d else {}
        out("  import-changes %s  %s -> %s"
            % ("OK" if ok else "FAIL " + t[:90], r.get("componentsBefore"),
               r.get("componentsAfter")))

    if a.stage in ("all", "layout"):
        placed, used_w, led_w = plan_layout(devs)
        out("  布局：IC+LED 占用宽 %.0f mil = %.0f%% 板宽（可用 %.0f）"
            % (used_w, 100 * used_w / W_MIL, W_MIL - 2 * EDGE))
        ok, d, _t = run(["pcb", "list", "--doc", pcb, "--project", PROJ,
                         "--window", WIN, "--include-pads"])
        comps = ((d.get("result") or {}) if d else {}).get("components") or []
        byref = {c.get("designator"): c for c in comps}
        mv, skipped = 0, 0
        for (dd, cx, cy, rot, layer, w, h) in placed:
            c = byref.get(dd["ref"])
            if not c:
                skipped += 1
                continue
            pid = c["primitiveId"]
            patch = {"rotation": rot}
            if layer == 2:
                patch["layer"] = "bottom"
            ok2, _d2, _t2 = run(["pcb", "modify", "--doc", pcb, "--project", PROJ,
                                 "--window", WIN, "--id", pid,
                                 "--patch", json.dumps(patch)])
            if not ok2:
                continue
            ok3, _d3, _t3 = run(["pcb", "modify", "--doc", pcb, "--project", PROJ,
                                 "--window", WIN, "--id", pid,
                                 "--center", "--x", "%.1f" % cx,
                                 "--y", "%.1f" % cy])
            mv += 1 if ok3 else 0
        out("  排版移动 %d/%d（PCB 上找不到 %d）" % (mv, len(placed), skipped))

    if a.stage in ("all", "verify"):
        ok, d, _t = run(["pcb", "list", "--doc", pcb, "--project", PROJ,
                         "--window", WIN, "--include-bbox"])
        comps = ((d.get("result") or {}) if d else {}).get("components") or []
        boxes = []
        for c in comps:
            bb = c.get("bbox") or {}
            if None in (bb.get("minX"), bb.get("minY"),
                        bb.get("maxX"), bb.get("maxY")):
                continue
            boxes.append((c.get("designator"), bb["minX"], bb["minY"],
                          bb["maxX"], bb["maxY"], c.get("layer")))
        ov = []
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                a1, b1 = boxes[i], boxes[j]
                if a1[5] != b1[5]:
                    continue
                if (a1[1] < b1[3] - 0.5 and b1[1] < a1[3] - 0.5 and
                        a1[2] < b1[4] - 0.5 and b1[2] < a1[4] - 0.5):
                    ov.append((a1[0], b1[0]))
        oob = [x for x in boxes if x[1] < -1 or x[3] > W_MIL + 1
               or x[2] < -1 or x[4] > H_MIL + 1]
        front = sum(1 for x in boxes if x[5] == 1)
        back = sum(1 for x in boxes if x[5] == 2)
        out("  回验：器件 %d（正面 %d / 背面 %d）  层内重叠 %d  越界 %d"
            % (len(boxes), front, back, len(ov), len(oob)))
        for x in ov[:8]:
            out("    重叠 %s ↔ %s" % x)
        for x in oob[:6]:
            out("    越界 %s  %.0f..%.0f , %.0f..%.0f"
                % (x[0], x[1], x[3], x[2], x[4]))
        return 0 if (not ov and not oob) else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
