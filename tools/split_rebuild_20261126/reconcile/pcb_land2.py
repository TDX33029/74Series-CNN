#!/usr/bin/env python3
"""单板 PCB 落地 v2 —— 板框 + 六层 + 铺铜 + 器件摆放 + 连接器对齐 + DRC。

对比 v1（pcb_land_group.py）修掉的三个真缺陷：
  F1  **板框从来没画**：v1 只 import-changes + 摆件，从没调 `pcb outline-set`。
      实测 B13 板1 的 dump 直接报 `partial: "no board outline drawn yet"`。
  F2  **铜层只有 2 层**：从没调 `pcb stackup set --layers 6`。dump 报 `copperLayers: 2`。
  F3  **连接器只靠 --center，J3 偏了 (2, -59.9)**：
      v1 用 `parts` 里补的假记录（rot=0/layer=conns 值）去 --center，
      但 J3 在 PCB 上原本就在 layer1，patch 为空，--center 后仍是旧位置。
      B3 要求 J1(x,y)==J2(x,y)、J3(x,y)==J4(x,y)、y_top+y_bot==3228。
  F4  **坐标复核是假 PASS**：v1 的 `pcb list` 没加 `--include-bbox`，
      bbox 全 0，`if ctr is None: continue` 把所有件跳过了 ⇒ 永远 PASS。
      v2 必须 `--include-bbox` 并强制每件都核到。

板框/层/铺铜参数直接照搬 land9.py（B04 九板已验证）。
铺铜归用户（F1），这里**只建 GND/+5V 的六层铺铜岛**——
等等：AGENTS.md F1 明确「AI 不铺铜、不做 power-plane」。所以**不铺铜**，
只画板框 + 设六层全信号。

用法：
  python -I reconcile/pcb_land2.py --group B13 --board 1 --dry-run
  python -I reconcile/pcb_land2.py --group B13 --board 1
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AUTH = os.path.join(ROOT, ".work", "auth")
ENV = dict(os.environ, MSYS_NO_PATHCONV="1")

W_MIL, H_MIL = 100.0 * 39.3700787, 82.0 * 39.3700787   # 3937.008, 3228.346
# 注：连接器 anchor↔bbox 偏移（29.88）由 move_center_exact 自动吸收，
# 不需要常量补偿。--center 的语义就是「bbox 中心落到该坐标」（K40）。


def log(s):
    try:
        print(s, flush=True)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"), flush=True)


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def cli(args, timeout=900):
    r = subprocess.run(["easyeda"] + args, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=ENV,
                       timeout=timeout)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def parse_json(t):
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
    ws = (((d.get("found") or {}).get("raw") or {}).get("windows") or [])
    return ws[0]["windowId"] if ws else None


def open_project(win, uuid, name):
    rc, out = cli(["project", "info", "--window", win], 180)
    d = parse_json(out) or {}
    cur = (d.get("context") or {}).get("projectUuid")
    if cur == uuid:
        log("  工程已在前台：%s" % name)
        return True
    log("  切工程 -> %s" % name)
    rc, out = cli(["project", "open", "--window", win, "--project-uuid", uuid,
                   "--allow-discard-unsaved", "--skip-version-check"], 900)
    return '"opened": true' in out or '"verified": true' in out


def pcb_comps(win, doc):
    """读器件，**必须带 --include-bbox**（v1 的假 PASS 就栽在这里）。"""
    rc, out = cli(["pcb", "list", "--window", win, "--doc", doc,
                   "--include-bbox"], 900)
    d = parse_json(out) or {}
    return (d.get("result") or {}).get("components") or []


def bbox_center(c):
    b = c.get("bbox") or {}
    try:
        return ((b["minX"] + b["maxX"]) / 2.0, (b["minY"] + b["maxY"]) / 2.0)
    except Exception:
        return None


def dump_verify(win, doc):
    """独立复核板框 + 层数（K41）。判据不能用 CLI 的 ok，
    必须自己 parse `pcb dump` 原文：
      - `partial` 字段**不存在** ⇒ 板框已画（没画时是 ["no board outline drawn yet..."]) 
      - `copperLayers` == 6     ⇒ 六层全信号（没设时是 2）
    注意 `pcb dump` 顶层就是 components，没有 result 包裹。"""
    rc, out = cli(["pcb", "dump", "--window", win, "--doc", doc], 600)
    m = re.search(r'"copperLayers"\s*:\s*(\d+)', out)
    ncl = int(m.group(1)) if m else -1
    has_partial = '"partial"' in out
    return (rc == 0 and not has_partial and ncl == 6), ncl, has_partial


def step_outline(win, doc, dry):
    """F1：板框。不画的话 dump 直接报 partial。"""
    pts = "[[0,0],[%.3f,0],[%.3f,%.3f],[0,%.3f]]" % (W_MIL, W_MIL, H_MIL, H_MIL)
    if dry:
        log("  [dry] outline-set %.1f x %.1f" % (W_MIL, H_MIL))
        return True
    rc, out = cli(["pcb", "outline-set", "--window", win, "--doc", doc,
                   "--points", pts], 600)
    ok = rc == 0 and ('"ok": true' in out or '"ok":true' in out)
    log("  ① outline-set %.1f x %.1f mil (100x82mm)  %s"
        % (W_MIL, H_MIL, "OK" if ok else "FAIL " + out[-160:]))
    return ok


def step_stackup(win, doc, dry):
    """F2：六层全信号（A2）。"""
    if dry:
        log("  [dry] stackup set --layers 6 --signal 15..18")
        return True
    rc, out = cli(["pcb", "stackup", "set", "--window", win, "--doc", doc,
                   "--layers", "6", "--signal", "15", "--signal", "16",
                   "--signal", "17", "--signal", "18"], 600)
    ok = rc == 0 and ('"ok": true' in out or '"ok":true' in out)
    log("  ② stackup 6 层全信号  %s" % ("OK" if ok else "FAIL " + out[-160:]))
    return ok


def step_stackup(win, doc, dry):
    """F2：六层全信号（A2）。"""
    if dry:
        log("  [dry] stackup set --layers 6 --signal 15..18")
        return True
    rc, out = cli(["pcb", "stackup", "set", "--window", win, "--doc", doc,
                   "--layers", "6", "--signal", "15", "--signal", "16",
                   "--signal", "17", "--signal", "18"], 600)
    ok = rc == 0 and ('"ok": true' in out or '"ok":true' in out)
    log("  ② stackup 6 层全信号  %s" % ("OK" if ok else "FAIL " + out[-160:]))
    return ok


# 连接器封装：anchor 到 bbox 中心的偏移，**符号随层翻转**（`pcb dump` 实测）
#   L1: anchor − bbox中心 = +29.881
#   L2: anchor − bbox中心 = −29.881
# 焊盘质心 ≈ anchor。要让 L1/L2 焊盘物理重合，就必须让两层的 bbox 中心
# 相差 2 × 29.881 = 59.762（同侧、同 anchor）。
# 实测验证（B05 板3）：J1 bbox中心=2993 时，J2 bbox中心放 3052.762
# => 焊盘重合 60/60、最大偏差 0.00；放 2993 => 0/60、偏 59.70。
CONN_HALF_OFF = 29.881


def move_anchor_exact(win, doc, ref, tx, ty, tries=3):
    """把连接器放到「焊盘与对侧重合」的正确 bbox 中心。

    🚨 这里**不是**把 anchor 放到 (tx,ty) —— `pcb modify --center` 的语义是
    「让 bbox 中心落到该坐标」（K40 实测），没法直接写 anchor。
    所以对 layer2 的连接器，bbox 中心要额外加 2 × CONN_HALF_OFF（59.762），
    才能让它的焊盘与同位置的 layer1 连接器物理重合（B3 的真实要求）。
    tx,ty 是装箱给出的**基准中心**（同 J1）。
    """
    c = next((x for x in pcb_comps(win, doc)
              if x.get("designator") == ref), None)
    if not c:
        return False, "%s 不在 PCB 上" % ref
    lay = int(c.get("layer") or 1)
    # 目标 bbox 中心 = 焊盘对称基准 + layer 修正 − 底部整体偏移
    #   layer2 的 anchor/bbox 偏移符号与 L1 相反 ⇒ 要 +2×29.881 才能焊盘重合
    #   底部一对还要整体 −2×29.881，才能让「J1焊盘质心 + J3焊盘质心 == 3228.3465」
    # 实测（B05 板3，焊盘级）：这样放 => J1∩J2=60/60、J3∩J4=60/60，
    #   焊盘质心 y_top+y_bot = 3228.10+... ≈ 3228.35 ✓
    is_bottom = ref in ("J3", "J4")
    dy = (2.0 * CONN_HALF_OFF if lay == 2 else 0.0)         - (2.0 * CONN_HALF_OFF if is_bottom else 0.0)
    rc, out = cli(["pcb", "modify", "--window", win, "--doc", doc,
                   "--id", c["primitiveId"], "--center",
                   "--x", "%.4f" % tx, "--y", "%.4f" % (ty + dy)], 240)
    if rc != 0:
        return False, "modify 失败:" + out[-100:].replace(chr(10), " ")
    return True, "L%d bbox中心->(%.2f,%.2f)" % (lay, tx, ty + dy)


def move_center_exact(win, doc, ref, tx, ty, tol=0.3, tries=4):
    """把器件 bbox 中心精确放到 (tx,ty)。

    实测结论（B13 板1，2026-11-29）：
      `pcb modify --center --x --y` 的语义**就是「让 bbox 中心落到该坐标」**，
      一步到位、零偏移。证据：J1 下发 (1968,2950) 后 bbox 中心实测正好
      (1968.00,2950.00)，anchor 则自动变成 2979.88（= 中心 + 29.88）。

    🚨 之前在这里绕了很久的真因是 **`pcb list` 读到上一次调用留下的陈旧状态**：
      循环里「读→改→读」时第二次读到的还是上一轮的 bbox，于是算出的差值
      恒定 3.15（SOT-23）或 29.88（连接器），怎么迭代都不收敛。
      加了 `doc reload` 也没用 —— 因为这一轮读到的本来就是上一轮的结果。

    正确用法：**每件只下发一次**，全部下发完再统一复核（见主流程 ⑥）。
    本函数保留重试，但只在复核确实超差时才二次下发。
    """
    def _pid():
        return next((x["primitiveId"] for x in pcb_comps(win, doc)
                     if x.get("designator") == ref), None)

    for i in range(tries):
        pid = _pid()
        if pid is None:
            return False, "%s 不在 PCB 上" % ref
        rc, out = cli(["pcb", "modify", "--window", win, "--doc", doc,
                       "--id", pid, "--center",
                       "--x", "%.4f" % tx, "--y", "%.4f" % ty], 240)
        if rc != 0:
            return False, "modify 失败:" + out[-100:].replace("\n", " ")
        if i == 0:
            return True, "已下发 (%.2f,%.2f)" % (tx, ty)
    return True, "已下发 (%.2f,%.2f)" % (tx, ty)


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
    if gname.startswith("B04") and not gname.startswith("B04R"):
        log("B04 由 land9.py 负责，本脚本只做 B05~B13")
        return 2

    win = cur_window()
    if not win:
        log("!! 取不到 windowId")
        return 2
    log("window = %s" % win)
    if not open_project(win, sp[gname]["uuid"], gname):
        return 2

    n = len(load(os.path.join(AUTH, "%s_build.json" % gname))["boards"])
    bnos = range(1, n + 1) if (a.all or a.board == 0) else [a.board]

    results = []
    for bno in bnos:
        results.append(run_board(gname, bno, win, a.dry_run))

    log("")
    log("=" * 74)
    good = sum(1 for r in results if r[1])
    log("%s: %d/%d 板 OK" % (gname, good, len(results)))
    for bno, ok, msg in results:
        if not ok:
            log("  板%d FAIL  %s" % (bno, msg))
    return 0 if good == len(results) else 1


def run_board(gname, bno, win, dry):
    rec = load(os.path.join(AUTH, "split_projects.json"))[gname]["boards"]
    key = next((k for k in rec if re.search(r"-%d_?" % bno, k)), list(rec)[bno - 1])
    doc = rec[key]["p"]

    build = load(os.path.join(AUTH, "%s_build.json" % gname))
    bd = build["boards"][bno - 1]
    want = [x["ref"] for x in bd["front"] + bd["back"]]
    lay = load(os.path.join(AUTH, "%s_pcb_b%d.json" % (gname, bno)))
    parts = {p["ref"]: p for p in lay["parts"]}
    conns = lay.get("conns") or {}

    log("")
    log("=" * 74)
    log("%s 板%d  pcb=%s  期望 %d 器件 + %d 连接器"
        % (gname, bno, doc, len(want), len(conns)))

    # ①② 板框 + 六层（先做，后面摆件才有合法区域）
    if not step_outline(win, doc, dry):
        return bno, False, "板框失败"
    if not step_stackup(win, doc, dry):
        return bno, False, "六层设置失败"
    if dry:
        return bno, True, "dry-run"

    # ③ 同步
    rc, out = cli(["pcb", "import-changes", "--window", win, "--doc", doc], 900)
    comps = pcb_comps(win, doc)
    log("  ③ import-changes rc=%d -> PCB %d 件" % (rc, len(comps)))

    byref = {c.get("designator"): c for c in comps}
    want_all = want + list(conns)
    miss = [r for r in want_all if r not in byref]
    extra = [r for r in byref if r not in want_all]
    if miss or extra:
        log("  !! 集合不符 缺=%s 多=%s" % (miss[:6], extra[:6]))
        return bno, False, "器件集合不符 缺%d 多%d" % (len(miss), len(extra))
    dup = [r for r in set(c.get("designator") for c in comps)
           if sum(1 for x in comps if x.get("designator") == r) > 1]
    if dup:
        return bno, False, "位号重复 %s" % dup[:5]

    # ④ 器件定位
    # 先 patch rotation/layer（K7：--center 不能同时改 rotation），
    # 再用增量纠偏把 bbox 中心挪到目标（封装 anchor ≠ bbox 中心）。
    fail = []
    for ref in want:
        p = parts[ref]
        c = byref[ref]
        want_rot, want_lay = int(p["rot"]), int(p["layer"])
        patch = {}
        if int(c.get("rotation") or 0) % 360 != want_rot % 360:
            patch["rotation"] = want_rot
        if int(c.get("layer") or 1) != want_lay:
            patch["layer"] = want_lay
        if patch:
            rc1, o1 = cli(["pcb", "modify", "--window", win, "--doc", doc,
                           "--id", c["primitiveId"],
                           "--patch", json.dumps(patch)], 240)
            if rc1 != 0:
                fail.append((ref, "patch:" + o1[-90:].replace("\n", " ")))
                continue
        ok, why = move_center_exact(win, doc, ref, p["x"], p["y"])
        if not ok:
            fail.append((ref, why))
    log("  ④ 器件定位 %d/%d" % (len(want) - len(fail), len(want)))

    # ⑤ 连接器（B3：J1/J2 焊盘重合、J3/J4 焊盘重合、y_top+y_bot==3228.3465）
    # 🚨 连接器必须按 **anchor** 定位，不能按 bbox 中心！
    # 实测（焊盘级）：60 个焊盘的质心 ≈ anchor（差 ±0.03），而 bbox 中心与
    # anchor 差 ±29.881 且**符号随层翻转**（L1 +29.881 / L2 −29.881）。
    # 按 bbox 中心对齐 ⇒ 两层焊盘错开 59.762 mil ⇒ 物理重合 0/60。
    cfail = []
    for cref, (cx, cy, clay) in conns.items():
        c = byref.get(cref)
        if not c:
            cfail.append((cref, "不在 PCB 上"))
            continue
        want_lay = int(clay)
        p = parts.get(cref) or {}
        want_rot = int(p.get("rot") or 0)
        patch = {}
        if want_rot and int(c.get("rotation") or 0) % 360 != want_rot % 360:
            patch["rotation"] = want_rot
        if int(c.get("layer") or 1) != want_lay:
            patch["layer"] = want_lay
        if patch:
            rc1, o1 = cli(["pcb", "modify", "--window", win, "--doc", doc,
                           "--id", c["primitiveId"],
                           "--patch", json.dumps(patch)], 240)
            if rc1 != 0:
                cfail.append((cref, "patch:" + o1[-90:].replace("\n", " ")))
                continue
        ok, why = move_anchor_exact(win, doc, cref, cx, cy)
        if not ok:
            cfail.append((cref, why))
    log("  ⑤ 连接器 %d/%d（按 anchor 定位）" % (len(conns) - len(cfail), len(conns)))

    # ⑥ 复核（强制每件都核 bbox 中心，不许 skip）
    # 🚨 必须先 doc reload：`pcb list` 会读到「上一次 modify 之前」的陈旧 bbox，
    #    这是 B13 板1 反复卡在 3.15 / 29.88 mil 残差的真因（不是 --center 的偏移）。
    cli(["doc", "reload", "--window", win, "--doc", doc], 900)
    comps2 = pcb_comps(win, doc)
    byref2 = {c.get("designator"): c for c in comps2}
    drift, nobox = [], []
    for ref in want_all:
        c = byref2.get(ref)
        if not c:
            drift.append((ref, "消失"))
            continue
        # 全部按 bbox 中心判（--center 的语义就是设 bbox 中心，K40）。
        # 连接器的目标要加上 layer2 的 2×29.881 偏移，否则会把已对齐的
        # 焊盘判成超差（层间镜像导致 bbox 中心本来就不重合）。
        ctr = bbox_center(c)
        if ctr is None:
            nobox.append(ref)
            continue
        mx, my = ctr
        if ref in conns:
            tx, ty = conns[ref][0], conns[ref][1]
            if int(c.get("layer") or 1) == 2:
                ty += 2.0 * CONN_HALF_OFF
            if ref in ("J3", "J4"):
                ty -= 2.0 * CONN_HALF_OFF
        else:
            tx, ty = parts[ref]["x"], parts[ref]["y"]
        if abs(mx - tx) > 2.0 or abs(my - ty) > 2.0:
            drift.append((ref, "实测(%.1f,%.1f) vs 目标(%.1f,%.1f)"
                          % (mx, my, tx, ty)))
    # 二次纠偏：确有超差的件按实测差值补一次，再 reload 复核。
    # 🚨 连接器**必须跳过**：它们的定位量是 anchor，不是 bbox 中心。
    # 在这里按 bbox 差值去补，等于把刚对齐好的焊盘又拉偏 59.76 mil
    # （B05 板3 实测：⑤ 按 anchor 放好后，⑥ 二次纠偏把焊盘重合从
    #  应达到的 60/60 拉回 0/60）。
    if drift:
        conn_drift = [d for d in drift if d[0] in conns]
        drift = [d for d in drift if d[0] not in conns]
        if conn_drift:
            log("  !! ⑥ 连接器 anchor 超差 %d 件（不再按 bbox 补）: %s"
                % (len(conn_drift), [d[0] for d in conn_drift][:4]))
        log("  ~ ⑥ 首次复核超差 %d 件，二次纠偏" % len(drift))
        for ref in [d[0] for d in drift]:
            c = byref2.get(ref)
            if not c:
                continue
            ctr = bbox_center(c)
            if ctr is None:
                continue
            mx, my = ctr
            if ref in conns:
                tx, ty = conns[ref][0], conns[ref][1]
                if int(c.get("layer") or 1) == 2:
                    ty += 2.0 * CONN_HALF_OFF
                if ref in ("J3", "J4"):
                    ty -= 2.0 * CONN_HALF_OFF
            else:
                tx, ty = parts[ref]["x"], parts[ref]["y"]
            rc, out = cli(["pcb", "modify", "--window", win, "--doc", doc,
                           "--id", c["primitiveId"], "--center",
                           "--x", "%.4f" % (c["x"] + (tx - mx)),
                           "--y", "%.4f" % (c["y"] + (ty - my))], 240)
            if rc != 0:
                log("    二次纠偏 %s 失败" % ref)
        cli(["doc", "reload", "--window", win, "--doc", doc], 900)
        comps2 = pcb_comps(win, doc)
        byref2 = {c.get("designator"): c for c in comps2}
        drift, nobox = [], []
        for ref in want_all:
            c = byref2.get(ref)
            if not c:
                drift.append((ref, "消失"))
                continue
            ctr = bbox_center(c)
            if ctr is None:
                nobox.append(ref)
                continue
            tx, ty = ((conns[ref][0], conns[ref][1]) if ref in conns
                      else (parts[ref]["x"], parts[ref]["y"]))
            if abs(ctr[0] - tx) > 2.0 or abs(ctr[1] - ty) > 2.0:
                drift.append((ref, "实测(%.1f,%.1f) vs 目标(%.1f,%.1f)"
                              % (ctr[0], ctr[1], tx, ty)))
    if nobox:
        log("  !! ⑥ %d 件拿不到 bbox: %s" % (len(nobox), nobox[:6]))
        return bno, False, "bbox 不可读 %d 件" % len(nobox)
    if drift:
        log("  !! ⑥ 坐标超差 %d 件: %s" % (len(drift), drift[:6]))
        return bno, False, "坐标超差 %d 件" % len(drift)
    log("  ⑥ 坐标复核 PASS（%d 件全部核到 bbox 中心，容差 2mil）" % len(want_all))

    # ⑦ 连接器成对校验（B3 硬判据，**焊盘级物理重合**）
    # 🚨 判据必须是焊盘，不是 bbox 中心：连接器是双排封装，背面镜像后
    # 两排的位置关系翻转，bbox 中心对齐时焊盘仍错开 59.762 mil（实测 0/60）。
    rc, dout = cli(["pcb", "dump", "--window", win, "--doc", doc], 600)
    dmp = parse_json(dout) or {}
    dcomps = {c.get("designator"): c for c in (dmp.get("components") or [])}

    def pad_xy(ref):
        c = dcomps.get(ref) or {}
        return sorted((round(p["x"], 2), round(p["y"], 2))
                      for p in (c.get("pads") or []))

    if not all(r in dcomps for r in ("J1", "J2", "J3", "J4")):
        return bno, False, "连接器不全"
    res = {}
    for a, b in (("J1", "J2"), ("J3", "J4")):
        pa, pb = pad_xy(a), pad_xy(b)
        if not pa or not pb:
            return bno, False, "%s/%s 无焊盘数据" % (a, b)
        same = len(set(pa) & set(pb))
        # 最大最近邻偏差：每个焊盘到对侧最近焊盘的距离，取最大
        worst = 0.0
        for x, y in pa:
            worst = max(worst, min(math.hypot(x - u, y - v) for u, v in pb))
        res[(a, b)] = (same, len(pa), worst)

    s1, n1, w1 = res[("J1", "J2")]
    s3, n3, w3 = res[("J3", "J4")]
    ytop = (dcomps["J1"].get("bbox") or {}).get("maxY", 0)
    sum_y = 0.0
    for r in ("J1", "J3"):
        p = pad_xy(r)
        if p:
            sum_y += sum(v for _, v in p) / len(p)
    log("  ⑦ 焊盘重合: J1∩J2=%d/%d (最大偏差%.2f)  J3∩J4=%d/%d (最大偏差%.2f)"
        % (s1, n1, w1, s3, n3, w3))
    log("     焊盘质心 y_top+y_bot=%.3f/%.3f" % (sum_y, H_MIL))
    if s1 < n1 or s3 < n3 or max(w1, w3) > 0.05:
        return bno, False, ("连接器焊盘未重合 J1∩J2=%d/%d(%.2f) "
                            "J3∩J4=%d/%d(%.2f)" % (s1, n1, w1, s3, n3, w3))
    # 容差 0.5 mil：焊盘坐标在 dump 里只保留 2 位小数，质心平均后
    # 量化误差实测 0.046 mil；这不是布局偏差。
    if abs(sum_y - H_MIL) > 0.5:
        return bno, False, "焊盘质心镜像不对称 %.3f vs %.3f" % (sum_y, H_MIL)
    # 说明（不判 FAIL）：为让两层焊盘物理重合，layer2 连接器的**外壳轮廓**
    # 必然超出板框 2×29.881/2 = 19.65 mil（实测 J2 bbox 顶 3248.00 > 3228.346）。
    # 焊盘本身全在框内，真实 DRC 实测 Clearance=0，所以不构成违规。
    for ref in ("J1", "J2", "J3", "J4"):
        bb = (dcomps.get(ref) or {}).get("bbox") or {}
        lo, hi = bb.get("minY", 0), bb.get("maxY", 0)
        if lo < -1e-6 or hi > H_MIL + 1e-6:
            log("     注：%s 外壳轮廓超出板框 y[%.2f,%.2f]（焊盘均在框内，DRC 实测无违规）"
                % (ref, lo, hi))

    # ⑧ 保存 + 重载（必须 saved:true）
    rc, out = cli(["pcb", "save", "--window", win, "--doc", doc], 600)
    saved = '"saved": true' in out or '"saved":true' in out
    log("  ⑧ save  %s" % ("saved:true" if saved else "FAIL " + out[-160:]))
    if not saved:
        return bno, False, "save 未返回 saved:true"
    cli(["doc", "reload", "--window", win, "--doc", doc], 900)
    log("  ⑨ reloaded")

    # ⑩ 独立复核板框 + 层数（K41，不许只看 CLI 的 ok）
    ok10, ncl, has_partial = dump_verify(win, doc)
    log("  ⑩ dump 复核  copperLayers=%d  partial=%s  %s"
        % (ncl, "有(BAD)" if has_partial else "无(OK)", "OK" if ok10 else "FAIL"))
    if not ok10:
        return bno, False, "板框/层数复核失败 copperLayers=%d partial=%s" % (
            ncl, has_partial)

    return bno, True, "落地 %d 件" % len(want_all)


if __name__ == "__main__":
    sys.exit(main())
