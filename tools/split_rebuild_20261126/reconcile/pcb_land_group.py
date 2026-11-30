#!/usr/bin/env python3
"""把 <组>_pcb_bN.json 的坐标真正写进 EDA —— 原理图 → PCB 落地全链路。

背景（为什么必须补这一步）：
  原理图渲染流水线只做到「导出 netlist」为止，**从来没把器件推进 PCB**。
  实测 B05A-1_POOL1 / B13A-1_LUT 的 PCB 页器件数都是 0，
  所以「规划完了但 PCB 空着」不是技术无解，是流程缺了
  `pcb import-changes` + 逐件 `modify --center` 这两步。

每块板固定 5 步（照 land9.py 已验证的顺序）：
  1. 打开 PCB 页（--doc <pageUuid>）
  2. `pcb import-changes`：原理图器件推进 PCB（会堆在默认位置）
  3. `pcb list` 读回，核对器件集合 == <组>_build.json 的 front+back
  4. 逐件 `modify`：先 patch rotation/layer，再 `--center --x --y`
     （坑 K7：--center 不能同时改 rotation，必须分两步）
  5. 复核：读回 bbox 中心 vs 目标坐标 <= 容差

用法（串行，独占 EDA；不会碰用户窗口，全程显式 --window/--doc）：
  python -I reconcile/pcb_land_group.py --group B05 --board 1 --dry-run
  python -I reconcile/pcb_land_group.py --group B05 --board 1
  python -I reconcile/pcb_land_group.py --group B05 --all
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AUTH = os.path.join(ROOT, ".work", "auth")
ENV = dict(os.environ, MSYS_NO_PATHCONV="1")


def log(s):
    try:
        print(s, flush=True)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"), flush=True)


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def cli(args, timeout=600):
    r = subprocess.run(["easyeda"] + args, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=ENV,
                       timeout=timeout)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def parse_json(t):
    """从 CLI 输出里抠出第一个完整 JSON 对象。"""
    i = t.find("{")
    if i < 0:
        return None
    depth = 0
    for j in range(i, len(t)):
        if t[j] == "{":
            depth += 1
        elif t[j] == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(t[i:j + 1])
                except Exception:
                    return None
    return None


def cur_window():
    """取当前真正连着的 windowId。

    health 的顶层 JSON 里 found.raw.windows 才是**当前连着**的窗口，
    顶层那些散落的 windowId 是 writeHealth 的历史统计（几十个），不能拿。
    """
    rc, out = cli(["health"], 120)
    i = out.find("{")
    if i < 0:
        return None
    depth = 0
    d = None
    for j in range(i, len(out)):
        if out[j] == "{":
            depth += 1
        elif out[j] == "}":
            depth -= 1
            if depth == 0:
                try:
                    d = json.loads(out[i:j + 1])
                except Exception:
                    pass
                break
    if not d:
        return None
    raw = ((d.get("found") or {}).get("raw") or {})
    ws = [w for w in (raw.get("windows") or []) if w.get("windowId")]
    if ws:
        return ws[0]["windowId"]
    m = re.search(r"Connected now:\s*([0-9a-f-]{36})", out)
    return m.group(1) if m else None


def open_project(win, uuid, name):
    """把目标工程切到前台。不切就 --doc <pageUuid> 会报
    「no document named or with uuid」—— 因为该 doc 属于另一个工程
    （实测：前台停在 B06 时去落 B13 的 PCB 就是这个错）。"""
    info = cli(["project", "info", "--window", win], 180)
    d = parse_json(info[1]) or {}
    cur = ((d.get("context") or {}).get("projectUuid")
           or (d.get("result") or {}).get("uuid"))
    if cur == uuid:
        log("  工程已在前台：%s" % name)
        return True
    log("  切工程 -> %s (%s)" % (name, uuid))
    rc, out = cli(["project", "open", "--window", win,
                   "--project-uuid", uuid,
                   "--allow-discard-unsaved", "--skip-version-check"], 900)
    if '"opened": true' in out or '"verified": true' in out:
        return True
    log("  !! 打开工程失败: %s" % out[-200:].replace("\n", " "))
    return False


def pcb_list(win, doc, with_pads=False):
    args = ["pcb", "list", "--window", win, "--doc", doc]
    if with_pads:
        args.append("--include-pads")
    rc, out = cli(args, 600)
    d = parse_json(out) or {}
    return (d.get("result") or {}).get("components") or []


def bbox_center(c):
    b = c.get("bbox") or {}
    if not b:
        return None
    try:
        return ((b["minX"] + b["maxX"]) / 2.0, (b["minY"] + b["maxY"]) / 2.0)
    except Exception:
        return None


def land_board(gname, bno, win, dry=False, tol=2.0):
    """返回 (ok, 统计说明)。"""
    sp = load(os.path.join(AUTH, "split_projects.json"))
    rec = sp[gname]["boards"]
    key = next((k for k in rec if k.endswith("-%d_%s" % (bno, gname.split("_", 1)[1]))
                or k.endswith("-%d" % bno)), None)
    if key is None:
        # 兜底：按序号取第 bno 个
        key = list(rec)[bno - 1]
    pcb_doc = rec[key]["p"]

    build = load(os.path.join(AUTH, "%s_build.json" % gname))
    bd = build["boards"][bno - 1]
    want = [x["ref"] for x in bd["front"] + bd["back"]]
    lay = load(os.path.join(AUTH, "%s_pcb_b%d.json" % (gname, bno)))
    parts = {p["ref"]: p for p in lay["parts"]}
    # 连接器 J1~J4 是建板阶段放进去的（B1 架构：两个向上两个向下），
    # 不在 build 的 front/back 里，import-changes 后必然出现在 PCB 上。
    # 它们的坐标由 pcb_layout3 的 CONNS 定义，也在 pcb_bN.json 的 conns 里。
    conns = lay.get("conns") or {}
    conn_refs = list(conns.keys()) or ["J1", "J2", "J3", "J4"]
    ext_refs = [e["ref"] for e in (bd.get("ext_conns") or [])
                if e["ref"] in parts]
    want_all = want + conn_refs + ext_refs
    for cref in conn_refs:
        if cref not in parts and cref in conns:
            cx, cy, clay = conns[cref]
            parts[cref] = {"ref": cref, "x": cx, "y": cy, "rot": 0,
                           "layer": clay, "kind": "CONN"}

    log("")
    log("=" * 72)
    log("%s 板%d  PCB doc=%s  期望 %d 件" % (gname, bno, pcb_doc, len(want)))

    # ---- 2) 同步 ----
    before = pcb_list(win, pcb_doc)
    log("  同步前 PCB 器件数 = %d" % len(before))
    if not dry:
        rc, out = cli(["pcb", "import-changes", "--window", win,
                       "--doc", pcb_doc], 900)
        d = parse_json(out) or {}
        after_n = ((d.get("result") or {}).get("componentsAfter")
                   or (d.get("result") or {}).get("total"))
        log("  import-changes rc=%d componentsAfter=%s" % (rc, after_n))
        if rc != 0:
            log("  !! import-changes 失败: %s" % out[-200:].replace("\n", " "))
            return False, "import-changes 失败"

    comps = pcb_list(win, pcb_doc)
    byref = {c.get("designator"): c for c in comps}
    log("  同步后 PCB 器件数 = %d" % len(comps))

    miss = [r for r in want_all if r not in byref]
    extra = [r for r in byref if r not in want_all]
    if miss:
        log("  !! PCB 缺 %d 件: %s" % (len(miss), miss[:8]))
    if extra:
        log("  !! PCB 多 %d 件: %s" % (len(extra), extra[:8]))
    if miss or extra:
        return False, "器件集合不符 缺%d 多%d" % (len(miss), len(extra))

    # ---- 3) 逐件定位 ----
    ok = fail = 0
    bad = []
    for i, ref in enumerate(want_all, 1):
        c = byref[ref]
        p = parts.get(ref)
        if p is None:
            fail += 1
            bad.append((ref, "无坐标"))
            continue
        pid = c.get("primitiveId")
        x, y, rot, layer = p["x"], p["y"], int(p["rot"]), int(p["layer"])
        # K45：连接器 bbox 中心要加层间焊盘重合修正；
        # 但用户 2026-11-30 明确：端板带 32p 时，30p 要做成单面两排（同层错位），
        # 同层时不能再套用正反面 ±59.762 的修正。
        same_side = (ref in ("J3", "J4") and
                     conns.get("J3", [0, 0, 1])[2] == conns.get("J4", [0, 0, 1])[2])
        if ref in conns and not same_side:
            if ref in ("J3", "J4"):
                y -= 2.0 * 29.881
            if layer == 2:
                y += 2.0 * 29.881
        if dry:
            ok += 1
            continue
        # 先 patch rot/layer（K7：不能和 --center 同时）
        patch = {}
        if int(c.get("rotation") or 0) % 180 != rot % 180:
            patch["rotation"] = rot
        if int(c.get("layer") or 1) != layer:
            patch["layer"] = layer
        if patch:
            rc1, o1 = cli(["pcb", "modify", "--window", win, "--doc", pcb_doc,
                           "--id", pid, "--patch", json.dumps(patch)], 180)
            if rc1 != 0:
                fail += 1
                bad.append((ref, "patch:" + o1[-80:].replace("\n", " ")))
                continue
        rc2, o2 = cli(["pcb", "modify", "--window", win, "--doc", pcb_doc,
                       "--id", pid, "--center",
                       "--x", "%.3f" % x, "--y", "%.3f" % y], 180)
        if rc2 == 0:
            ok += 1
        else:
            fail += 1
            bad.append((ref, "center:" + o2[-80:].replace("\n", " ")))
        if i % 25 == 0:
            log("    ... %d/%d" % (i, len(want_all)))
    log("  定位 %d 成功 / %d 失败" % (ok, fail))
    for r, why in bad[:8]:
        log("    !! %s %s" % (r, why))

    if dry:
        return True, "dry-run: 待摆 %d 件" % ok
    if fail:
        return False, "定位失败 %d 件" % fail

    # ---- 4) 复核坐标 ----
    comps2 = pcb_list(win, pcb_doc)
    byref2 = {c.get("designator"): c for c in comps2}
    drift = []
    for ref in want_all:
        c = byref2.get(ref)
        if not c:
            drift.append((ref, "消失"))
            continue
        ctr = bbox_center(c)
        if ctr is None:
            continue
        tx, ty = parts[ref]["x"], parts[ref]["y"]
        same_side = (ref in ("J3", "J4") and
                     conns.get("J3", [0, 0, 1])[2] == conns.get("J4", [0, 0, 1])[2])
        if ref in conns and not same_side:
            if ref in ("J3", "J4"):
                ty -= 2.0 * 29.881
            if int(parts[ref]["layer"] or 1) == 2:
                ty += 2.0 * 29.881
        if abs(ctr[0] - tx) > tol or abs(ctr[1] - ty) > tol:
            drift.append((ref, "bbox中心(%.0f,%.0f) vs 目标(%.0f,%.0f)"
                          % (ctr[0], ctr[1], tx, ty)))
    if drift:
        log("  !! 坐标复核 %d 件超差(>%.1f mil): %s"
            % (len(drift), tol, drift[:5]))
        return False, "坐标超差 %d 件" % len(drift)
    log("  坐标复核 PASS（%d 件，容差 %.1f mil，用 bbox 中心，K14）"
        % (len(want_all), tol))
    return True, "落地 %d 件（含连接器 %d）" % (len(want_all), len(conn_refs))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", required=True)
    ap.add_argument("--board", type=int, default=0)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    sp = load(os.path.join(AUTH, "split_projects.json"))
    gname = next((k for k in sp if k.upper().startswith(a.group.upper())), None)
    if not gname:
        log("未知组 %s" % a.group)
        return 2
    if gname.startswith("B04"):
        log("B04 由 land9.py / pcb_layout4.py 负责，本脚本只做 B05~B13")
        return 2

    win = cur_window()
    if not win:
        log("!! 取不到 windowId，EDA 未连接")
        return 2
    log("window = %s" % win)

    # 必须先切到目标工程，否则 --doc 找不到该工程的文档
    if not open_project(win, sp[gname]["uuid"], gname):
        return 2

    n = len(load(os.path.join(AUTH, "%s_build.json" % gname))["boards"])
    bnos = range(1, n + 1) if (a.all or a.board == 0) else [a.board]

    res = []
    for bno in bnos:
        try:
            ok, msg = land_board(gname, bno, win, dry=a.dry_run)
        except Exception as e:
            ok, msg = False, "异常 %s" % e
        log("  => 板%d %s  %s" % (bno, "OK" if ok else "FAIL", msg))
        res.append((bno, ok, msg))
        if not ok and not a.dry_run:
            log("  !! 该板失败，停止本组（保留现场，不带着问题往下走）")
            break

    log("")
    log("=" * 72)
    good = sum(1 for _, o, _ in res if o)
    log("%s: %d/%d 板 OK" % (gname, good, len(res)))
    return 0 if good == len(res) else 1


if __name__ == "__main__":
    sys.exit(main())
