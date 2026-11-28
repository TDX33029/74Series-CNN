#!/usr/bin/env python3
"""B04 9 板落地：板框 + 六层全信号 + 6 层交替铺铜 + 上下连接器。

每板固定动作（已单板实测通过）：
  1. pcb outline-set  3937 × 3228.35 mil = 100.000 × 82.000 mm
  2. pcb stackup set --layers 6 --signal 15 --signal 16 --signal 17 --signal 18
  3. pcb pour × 6   层序交替：Top=GND, Inner1=+5V, Inner2=GND, Inner3=+5V, Inner4=GND, Bottom=+5V
                     内缩 25 mil
  4. sch place J1 / J2   （device cd6a313dd4244830a76d15be4aea185a，60p SMD）
  5. pcb import-changes
  6. pcb modify --center 把 J1 放到上边中心、J2 放到下边中心
  7. 验证：板框尺寸、层数、铺铜 6 个、两连接器焊盘全在板内

用法：
  python -I reconcile/land9.py --stage check
  python -I reconcile/land9.py --only 1
  python -I reconcile/land9.py --all
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLAN = os.path.join(ROOT, ".work", "auth", "B04_final9.json")
BOARDS = os.path.join(ROOT, ".work", "bak_boardlist.json")

PROJ = "55e025f4a40c4e6bbd30f7418396e7c3"
WIN = os.environ.get("EDA_WIN", "aa89ab4e-8018-4070-834b-fe1a71594255")

LIB = "0819f05c4eef4c71ace90d822a990e87"
DEV_60P = "cd6a313dd4244830a76d15be4aea185a"

W_MM, H_MM = 100.0, 82.0
W_MIL, H_MIL = W_MM * 39.3700787, H_MM * 39.3700787     # 3937.008, 3228.346
POUR_INSET = 25.0
LAYER_POUR = [(1, "GND"), (15, "+5V"), (16, "GND"),
              (17, "+5V"), (18, "GND"), (2, "+5V")]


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


def base(doc):
    return ["--doc", doc, "--project", PROJ, "--window", WIN]


def page_uuid(sch_uuid):
    """schematic uuid -> 第一个页面 uuid（--doc 必须用页面 uuid）。"""
    ok, d, t = run(["sch", "pages", "--project", PROJ, "--window", WIN])
    if not ok or not d:
        return None
    for p in (d.get("result") or d).get("pages") or []:
        if p.get("parentSchematicUuid") == sch_uuid:
            return p["uuid"]
    return None


def board_map():
    d = json.load(open(BOARDS, encoding="utf-8"))
    bs = (d.get("result") or d).get("boards") or d
    return {b["name"]: b for b in bs}


def do_board(name, spec, dry=False):
    bm = board_map()
    if name not in bm:
        out("  !! %s 不在工程里" % name)
        return False
    b = bm[name]
    pcb = b["pcbUuid"]
    sch = b["schematicUuid"]
    out("")
    out("=" * 88)
    out("%s   pcb=%s sch=%s   IC=%d" % (name, pcb, sch, spec["n_ic"]))
    out("=" * 88)
    if dry:
        return True

    # 1) 板框
    pts = "[[0,0],[%.3f,0],[%.3f,%.3f],[0,%.3f]]" % (W_MIL, W_MIL, H_MIL, H_MIL)
    ok, d, t = run(["pcb", "outline-set"] + base(pcb) + ["--points", pts])
    out("  1) outline-set   %s" % ("OK" if ok else "FAIL " + t[:120]))
    if not ok:
        return False

    # 2) 六层
    ok, d, t = run(["pcb", "stackup", "set"] + base(pcb) +
                   ["--layers", "6", "--signal", "15", "--signal", "16",
                    "--signal", "17", "--signal", "18"])
    out("  2) stackup 6/SIGNAL   %s" % ("OK" if ok else "FAIL " + t[:120]))
    if not ok:
        return False

    # 3) 6 层铺铜
    ppts = "[[%g,%g],[%.3f,%g],[%.3f,%.3f],[%g,%.3f]]" % (
        POUR_INSET, POUR_INSET, W_MIL - POUR_INSET, POUR_INSET,
        W_MIL - POUR_INSET, H_MIL - POUR_INSET, POUR_INSET, H_MIL - POUR_INSET)
    # 幂等：先删掉本板已有铺铜
    ok, dp, _tp = run(["pcb", "pour-list"] + base(pcb))
    old = ((dp.get("result") or {}) if dp else {}).get("pours") or []
    if old:
        ids = ",".join(str(p["primitiveId"]) for p in old if p.get("primitiveId"))
        if ids:
            run(["pcb", "pour-delete"] + base(pcb) + ["--ids", ids])
            out("     清掉旧铺铜 %d 个" % len(old))
    # 幂等：先删掉本板已有器件（保留后面重放）
    ok, dc, _tc = run(["pcb", "list"] + base(pcb))
    oldc = ((dc.get("result") or {}) if dc else {}).get("components") or []
    if oldc:
        ids = ",".join(str(c["primitiveId"]) for c in oldc if c.get("primitiveId"))
        if ids:
            run(["pcb", "delete"] + base(pcb) + ["--ids", ids])
            out("     清掉旧器件 %d 个" % len(oldc))

    npour = 0
    for lid, net in LAYER_POUR:
        ok, d, t = run(["pcb", "pour"] + base(pcb) +
                       ["--layer", str(lid), "--net", net, "--points", ppts])
        if ok:
            npour += 1
        else:
            out("     pour L%d(%s) FAIL %s" % (lid, net, t[:100]))
    out("  3) pours   %d/6" % npour)

    # 4) 原理图放两连接器（--doc 必须是页面 uuid）
    pg = page_uuid(sch)
    if not pg:
        out("  !! 找不到 %s 的页面" % sch)
        return False
    ok, d, t = run(["sch", "list", "--doc", pg, "--project", PROJ,
                    "--window", WIN])
    existing = []
    if ok and d:
        for c in (d.get("result") or {}).get("components") or []:
            if c.get("componentType") == "part":
                existing.append((c.get("designator"), c.get("primitiveId")))
    if existing:
        out("  4) 页面已有 %d 个器件，先删除" % len(existing))
        ids = ",".join(pid for _r, pid in existing)
        run(["sch", "prim-delete", "--doc", pg, "--project", PROJ,
             "--window", WIN, "--ids", ids])

    placed = 0
    for ref, y in (("J1", 400), ("J2", 800)):
        ok, d, t = run(["sch", "place", "--doc", pg, "--project", PROJ,
                        "--window", WIN, "--lib", LIB, "--uuid", DEV_60P,
                        "--x", "300", "--y", str(y), "--designator", ref])
        if ok:
            placed += 1
        else:
            out("     place %s FAIL %s" % (ref, t[:120]))
    out("  4) sch place  %d/2" % placed)

    # 5) 同步
    ok, d, t = run(["pcb", "import-changes"] + base(pcb))
    after = (d.get("result") or {}).get("componentsAfter") if d else None
    out("  5) import-changes   %s  comps=%s"
        % ("OK" if ok else "FAIL " + t[:120], after))

    # 6) 定位连接器
    ok, d, t = run(["pcb", "list"] + base(pcb) + ["--include-pads"])
    comps = (d.get("result") or {}).get("components") or [] if d else []
    pos = {}
    for c in comps:
        pos[c.get("designator")] = c
    moved = 0
    for ref, yy in (("J1", H_MIL - 207.0), ("J2", 207.0)):
        c = pos.get(ref)
        if not c:
            out("     %s 不在 PCB 上" % ref)
            continue
        ok2, d2, t2 = run(["pcb", "modify"] + base(pcb) +
                          ["--id", c["primitiveId"], "--center",
                           "--x", "%.1f" % (W_MIL / 2), "--y", "%.1f" % yy])
        if ok2:
            moved += 1
        else:
            out("     move %s FAIL %s" % (ref, t2[:120]))
    out("  6) 定位  %d/2" % moved)

    # 7) 验证
    ok, d, t = run(["pcb", "outline-get"] + base(pcb))
    r = (d.get("result") or {}) if d else {}
    okw = abs(r.get("width", 0) - W_MIL) < 1.0 and abs(r.get("height", 0) - H_MIL) < 1.0
    ok, d2, _t = run(["pcb", "layers"] + base(pcb))
    cu = ((d2.get("result") or {}) if d2 else {}).get("copperLayerCount")
    ok, d3, _t = run(["pcb", "pour-list"] + base(pcb))
    pours = ((d3.get("result") or {}) if d3 else {}).get("pours") or []
    ok, d4, _t = run(["pcb", "list"] + base(pcb) + ["--include-pads"])
    comps = ((d4.get("result") or {}) if d4 else {}).get("components") or []
    inside = 0
    for c in comps:
        pads = c.get("pads") or []
        xs = [p.get("x") for p in pads if p.get("x") is not None]
        ys = [p.get("y") for p in pads if p.get("y") is not None]
        if not xs:
            continue
        if (min(xs) >= 0 and max(xs) <= W_MIL + 1 and
                min(ys) >= 0 and max(ys) <= H_MIL + 1):
            inside += 1
    out("  7) 验证  板框=%s (%.0f×%.0f)  层=%s  铺铜=%d  连接器在板内 %d/%d"
        % ("OK" if okw else "BAD", r.get("width", 0), r.get("height", 0),
           cu, len(pours), inside, len(comps)))
    return okw and cu == 6 and len(pours) == 6 and inside == len(comps) and len(comps) == 2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", type=int)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    spec = json.load(open(PLAN, encoding="utf-8"))
    targets = spec["boards"]
    if a.only:
        targets = [b for b in targets if b["board"] == a.only]
    res = {}
    for b in targets:
        name = "B04A-%d_CONV1" % b["board"]
        try:
            res[name] = do_board(name, b, a.dry)
        except Exception as e:
            out("  !! %s 异常 %s" % (name, e))
            res[name] = False
    out("")
    out("=" * 88)
    out("汇总  %d/%d 通过" % (sum(1 for v in res.values() if v), len(res)))
    for k, v in res.items():
        out("  %-16s %s" % (k, "OK" if v else "FAIL"))
    return 0 if all(res.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
