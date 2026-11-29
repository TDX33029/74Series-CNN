#!/usr/bin/env python3
"""B04R 单 64p 连接器 PCB 落地（板框 + 六层 + import + 摆件 + 单连接器校验）。

针对方案一：每板只有 J1 一个 64p 连接器，无 J2/J3/J4。
用法：python -I reconcile/land_b04r.py --board 2 [--dry-run]
"""
import argparse
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcb_land2 as L

AUTH = L.AUTH
PROJ = "f915e75a7ef6476a9362d994bfcd2727"


def land(bno, win, dry=False):
    sp = L.load(os.path.join(AUTH, "split_projects.json"))
    rec = sp["B04R_CONV1"]["boards"]
    key = "B04R_CONV1-%d" % bno
    doc = rec[key]["p"]
    build = L.load(os.path.join(AUTH, "B04R_CONV1_build.json"))
    bd = build["boards"][bno - 1]
    want = [x["ref"] for x in bd["front"] + bd["back"]]
    lay = L.load(os.path.join(AUTH, "B04R_CONV1_pcb_b%d.json" % bno))
    parts = {p["ref"]: p for p in lay["parts"]}
    conns = lay.get("conns") or {}
    if set(conns) != {"J1"}:
        return False, "连接器集合不是单 J1: %s" % list(conns)

    L.log("")
    L.log("=" * 74)
    L.log("B04R 板%d  pcb=%s  期望 %d 器件 + 1 连接器" % (bno, doc, len(want)))

    if not L.step_outline(win, doc, dry):
        return False, "板框失败"
    if not L.step_stackup(win, doc, dry):
        return False, "六层设置失败"
    if dry:
        return True, "dry-run"

    rc, out = L.cli(["pcb", "import-changes", "--window", win, "--doc", doc], 900)
    comps = L.pcb_comps(win, doc)
    L.log("  ③ import-changes rc=%d -> PCB %d 件" % (rc, len(comps)))

    byref = {c.get("designator"): c for c in comps}
    want_all = want + ["J1"]
    miss = [r for r in want_all if r not in byref]
    extra = [r for r in byref if r not in want_all]
    if miss or extra:
        return False, "器件集合不符 缺=%s 多=%s" % (miss[:6], extra[:6])
    dup = [r for r in set(byref) if sum(1 for c in comps if c.get("designator") == r) > 1]
    if dup:
        return False, "位号重复 %s" % dup[:5]

    # 先 patch rotation/layer，再一次 --center（K7/K40）；每件只下发一次，
    # 不逐件回读（pcb list 很慢且会读到陈旧 bbox，K40）。
    fail = []
    for ref in want:
        p = parts[ref]
        c = byref[ref]
        patch = {}
        if int(c.get("rotation") or 0) % 360 != int(p["rot"]) % 360:
            patch["rotation"] = int(p["rot"])
        if int(c.get("layer") or 1) != int(p["layer"]):
            patch["layer"] = int(p["layer"])
        if patch:
            rc1, o1 = L.cli(["pcb", "modify", "--window", win, "--doc", doc,
                             "--id", c["primitiveId"], "--patch", json.dumps(patch)], 240)
            if rc1 != 0:
                fail.append((ref, "patch:" + o1[-90:]))
                continue
        rc2, o2 = L.cli(["pcb", "modify", "--window", win, "--doc", doc,
                         "--id", c["primitiveId"], "--center",
                         "--x", "%.4f" % p["x"], "--y", "%.4f" % p["y"]], 240)
        if rc2 != 0:
            fail.append((ref, "center:" + o2[-90:]))
    L.log("  ④ 器件定位 %d/%d" % (len(want) - len(fail), len(want)))

    # J1：单连接器，layer1；move_anchor_exact 对 layer1 不附加 59.762
    j = byref["J1"]
    pj = parts["J1"]
    patch = {}
    if int(j.get("rotation") or 0) % 360 != int(pj["rot"]) % 360:
        patch["rotation"] = int(pj["rot"])
    if int(j.get("layer") or 1) != int(pj["layer"]):
        patch["layer"] = int(pj["layer"])
    if patch:
        rc1, o1 = L.cli(["pcb", "modify", "--window", win, "--doc", doc,
                         "--id", j["primitiveId"], "--patch", json.dumps(patch)], 240)
        if rc1 != 0:
            return False, "J1 patch 失败"
    ok, why = L.move_anchor_exact(win, doc, "J1", conns["J1"][0], conns["J1"][1])
    if not ok:
        return False, "J1 定位失败: %s" % why
    L.log("  ⑤ J1 定位（bbox 中心 -> %.3f,%.3f）" % (conns["J1"][0], conns["J1"][1]))

    # 统一复核：先 reload，再逐件 bbox 中心
    L.cli(["doc", "reload", "--window", win, "--doc", doc], 900)
    comps2 = L.pcb_comps(win, doc)
    byref2 = {c.get("designator"): c for c in comps2}
    drift, nobox = [], []
    for ref in want_all:
        c = byref2.get(ref)
        if not c:
            drift.append((ref, "消失"))
            continue
        ctr = L.bbox_center(c)
        if ctr is None:
            nobox.append(ref)
            continue
        tx, ty = (conns[ref][0], conns[ref][1]) if ref in conns else (parts[ref]["x"], parts[ref]["y"])
        if abs(ctr[0] - tx) > 2.0 or abs(ctr[1] - ty) > 2.0:
            drift.append((ref, "实测(%.1f,%.1f) vs 目标(%.1f,%.1f)" % (ctr[0], ctr[1], tx, ty)))
    if nobox:
        return False, "bbox 不可读 %d 件 %s" % (len(nobox), nobox[:5])
    if drift:
        return False, "坐标超差 %d 件 %s" % (len(drift), drift[:5])
    L.log("  ⑥ 坐标复核 PASS（%d 件全部核到 bbox 中心，容差 2mil）" % len(want_all))

    # 单连接器硬判据：64 焊盘、pin1 在下、pin64 在上、bbox 在板框内
    rc, dout = L.cli(["pcb", "dump", "--window", win, "--doc", doc], 600)
    dmp = L.parse_json(dout) or {}
    dc = {c.get("designator"): c for c in (dmp.get("components") or [])}
    if "J1" not in dc:
        return False, "J1 不在 dump"
    pads = dc["J1"].get("pads") or []
    nums = {}
    for p in pads:
        n = str(p.get("number") or p.get("padNumber") or "")
        if n:
            nums[n] = (float(p["x"]), float(p["y"]))
    if len(pads) != 64 or "1" not in nums or "64" not in nums:
        return False, "J1 焊盘数/编号异常 pads=%d nums=%s" % (len(pads), sorted(nums)[:5])
    if nums["1"][1] >= nums["64"][1]:
        return False, "J1 pin1 不在下侧 pin1.y=%.2f pin64.y=%.2f" % (nums["1"][1], nums["64"][1])
    bb = dc["J1"].get("bbox") or {}
    if bb.get("minX", -1e9) < -1e-6 or bb.get("maxX", 1e9) > L.W_MIL + 1e-6 \
            or bb.get("minY", -1e9) < -1e-6 or bb.get("maxY", 1e9) > L.H_MIL + 1e-6:
        return False, "J1 bbox 出框 %s" % bb
    L.log("  ⑦ 单连接器 PASS  pads=64  pin1.y=%.2f < pin64.y=%.2f  bbox x[%.2f,%.2f] y[%.2f,%.2f]"
          % (nums["1"][1], nums["64"][1], bb["minX"], bb["maxX"], bb["minY"], bb["maxY"]))

    rc, out = L.cli(["pcb", "save", "--window", win, "--doc", doc], 600)
    saved = '"saved": true' in out or '"saved":true' in out
    L.log("  ⑧ save %s" % ("saved:true" if saved else "FAIL " + out[-120:]))
    if not saved:
        return False, "save 未 saved:true"
    L.cli(["doc", "reload", "--window", win, "--doc", doc], 900)

    ok10, ncl, partial = L.dump_verify(win, doc)
    L.log("  ⑨ dump copperLayers=%d partial=%s" % (ncl, partial))
    if not ok10:
        return False, "板框/层数复核失败 copper=%d partial=%s" % (ncl, partial)
    return True, "落地 %d 件" % len(want_all)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", type=int, required=True)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    wins = L.cur_window()
    if not wins:
        print("no window")
        return 2
    # cur_window 取第一个；重启后可能有旧窗口，显式用当前活动的
    win = os.environ.get("EDA_WINDOW_ID") or wins
    print("window", win)
    ok, msg = land(a.board, win, a.dry_run)
    print(("OK " if ok else "FAIL ") + msg)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
