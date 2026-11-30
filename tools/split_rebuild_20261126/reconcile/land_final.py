# -*- coding: utf-8 -*-
"""把定稿的 <组>_pcb_bN.json 逐件落进 EDA（不跑 import-changes）。

为什么不用 import-changes：原理图还没清理重复排针，import 会把 29 个旧 header
重新带回 PCB；而现场每块板本来就已经有全部正/背器件，只缺组级那 1 个排针。
所以本脚本：
  1) 缺组级排针 -> pcb add-component（带 64 脚网表）+ --center 校正；
  2) 其余全部器件按源 bbox 中心逐件 patch rotation/layer -> --center；
  3) save -> doc reload -> fresh readback，逐件核 bbox 中心（容差 2 mil）。
连接器目标直接用 pcb_bN.json 的 conns（已是 bbox 中心，层间修正已烘焙进去），
不再套 K45 的 ±59.762 —— 再套一次会把中间板连接器错 59.7 mil。
"""
from __future__ import annotations

import argparse, json, os, re, subprocess, sys, time

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AUTH = os.path.join(ROOT, ".work", "auth")
ENV = dict(os.environ, MSYS_NO_PATHCONV="1")
WIN = None


def log(s):
    print(s, flush=True)


def pick_window():
    """windowId 每次重连都会变，必须从 health 的 windows[0] 实时取。"""
    r = subprocess.run(["easyeda", "health"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=ENV, timeout=60)
    try:
        d = json.loads(r.stdout)
        return d["found"]["raw"]["windows"][0]["windowId"]
    except Exception:
        return None


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def cli(args, timeout=600):
    r = subprocess.run(["easyeda"] + args, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=ENV, timeout=timeout)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


WIN = pick_window()
if not WIN:
    raise SystemExit("EDA windowId 取不到，停止")


def parse(t):
    i = t.find("{")
    if i < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(t[i:])[0]
    except Exception:
        return None


def pcb_list(doc, bbox=True):
    a = ["pcb", "list", "--window", WIN, "--doc", doc]
    if bbox:
        a.append("--include-bbox")
    rc, out = cli(a)
    d = parse(out) or {}
    return (d.get("result") or {}).get("components") or [], out


def ctr(c):
    b = c.get("bbox") or {}
    if not b:
        return None
    return ((b["minX"] + b["maxX"]) / 2.0, (b["minY"] + b["maxY"]) / 2.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", required=True)
    ap.add_argument("--board", type=int, default=0)
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    sp = load(os.path.join(AUTH, "split_projects.json"))
    gname = next((k for k in sp if k.upper().startswith(a.group.upper())), None)
    if not gname:
        log("未知组"); return 2
    g = sp[gname]
    build = load(os.path.join(AUTH, gname + "_build.json"))
    ext = load(os.path.join(AUTH, "ext_headers.json"))
    ext_by_board = {int(h["board"]): h for h in ext["headers"] if h["group"] == gname}
    n = len(build["boards"])
    bnos = range(1, n + 1) if (a.all or a.board == 0) else [a.board]

    rc, out = cli(["project", "open", "--window", WIN, "--project-uuid", g["uuid"],
                   "--allow-discard-unsaved", "--skip-version-check"], 900)
    if rc != 0:
        log("工程打开失败: " + out[-200:]); return 2
    log("工程 %s 已在前台；window=%s" % (gname, WIN))

    results = []
    for bno in bnos:
        bd = build["boards"][bno - 1]
        lay = load(os.path.join(AUTH, "%s_pcb_b%d.json" % (gname, bno)))
        parts = {p["ref"]: p for p in lay["parts"]}
        conns = lay.get("conns") or {}
        for cref, (cx, cy, clay) in conns.items():
            if cref not in parts:
                parts[cref] = {"ref": cref, "x": cx, "y": cy, "rot": 0,
                               "layer": clay, "kind": "CONN"}
        want = [x["ref"] for x in bd["front"] + bd["back"]]
        want_all = list(want)
        for cref in conns:
            want_all.append(cref)
        for e in bd.get("ext_conns") or []:
            if e["ref"] in parts:
                want_all.append(e["ref"])
        key = next((k for k in g["boards"]
                    if re.search(r"-%d(_|$)" % bno, k)), None)
        if key is None:
            log("板%d 找不到工程记录" % bno); results.append((bno, False)); continue
        doc = g["boards"][key]["p"]
        log("\n" + "=" * 68)
        log("%s 板%d doc=%s 期望 %d 件" % (gname, bno, doc, len(want_all)))
        comps, raw = pcb_list(doc)
        if not comps and "components" not in raw:
            log("PCB list 失败: " + raw[-160:]); results.append((bno, False)); continue
        byref = {c.get("designator"): c for c in comps}
        title = "before=%d" % len(comps)

        # 1) 缺组级排针 -> 先加
        for e in bd.get("ext_conns") or []:
            ref = e["ref"]
            if ref in byref:
                continue
            h = ext_by_board.get(bno)
            if not h or h["ref"] != ref:
                log("  !! 缺 %s 但 ext_headers 没有本板记录" % ref)
                results.append((bno, False)); break
            nets = json.dumps(h["pins"], ensure_ascii=False)
            rc, out = cli(["pcb", "add-component", "--window", WIN,
                           "--project", gname, "--doc", doc,
                           "--library", h["lib"], "--uuid", h["device"],
                           "--designator", ref, "--layer", "1",
                           "--rotation", "90", "--x", "107.5", "--y", "1614.173",
                           "--nets", nets], 600)
            d = parse(out) or {}
            if rc != 0 or not d.get("ok") or not (d.get("result") or {}).get("primitiveId"):
                log("  !! add %s 失败: %s" % (ref, out[-200:])); results.append((bno, False)); break
            pid = d["result"]["primitiveId"]
            rc2, o2 = cli(["pcb", "modify", "--window", WIN, "--doc", doc,
                           "--id", pid, "--center", "--x", "107.5", "--y", "1614.173"], 180)
            log("  加排针 %s -> %s  center %s" % (ref, pid, "OK" if rc2 == 0 else o2[-100:]))
        else:
            comps, raw = pcb_list(doc)
            byref = {c.get("designator"): c for c in comps}

            # 2) 逐件定位
            nok = nfail = 0
            bad = []
            for i, ref in enumerate(want_all, 1):
                c = byref.get(ref)
                p = parts.get(ref)
                if c is None or p is None:
                    nfail += 1; bad.append((ref, "缺件")); continue
                pid = c.get("primitiveId")
                x, y = float(p["x"]), float(p["y"])
                rot, layer = int(p["rot"]), int(p["layer"])
                patch = {}
                if int(c.get("rotation") or 0) % 180 != rot % 180:
                    patch["rotation"] = rot
                if int(c.get("layer") or 1) != layer:
                    patch["layer"] = layer
                if patch:
                    rc1, o1 = cli(["pcb", "modify", "--window", WIN, "--doc", doc,
                                   "--id", pid, "--patch", json.dumps(patch)], 180)
                    if rc1 != 0:
                        nfail += 1; bad.append((ref, "patch:" + o1[-70:])); continue
                rc2, o2 = cli(["pcb", "modify", "--window", WIN, "--doc", doc,
                               "--id", pid, "--center",
                               "--x", "%.3f" % x, "--y", "%.3f" % y], 180)
                if rc2 != 0:
                    nfail += 1; bad.append((ref, "center:" + o2[-70:]))
                else:
                    nok += 1
                if i % 30 == 0:
                    log("  ... %d/%d" % (i, len(want_all)))
            log("  定位 %d OK / %d FAIL" % (nok, nfail))
            for r, w in bad[:6]:
                log("    !! %s %s" % (r, w))

            if nfail:
                results.append((bno, False))
                continue
            # 3) 保存 -> 重载 -> fresh 回读
            rc, out = cli(["pcb", "save", "--window", WIN, "--doc", doc], 300)
            saved = '"saved": true' in out
            cli(["doc", "reload", "--window", WIN, "--doc", doc], 600)
            comps2, raw2 = pcb_list(doc)
            byref2 = {c.get("designator"): c for c in comps2}
            miss = [r for r in want_all if r not in byref2]
            extra = [r for r in byref2 if r not in want_all]
            drift = []
            for ref in want_all:
                c = byref2.get(ref)
                p = parts.get(ref)
                if not c or not p:
                    continue
                cc = ctr(c)
                if cc is None:
                    drift.append((ref, "无bbox")); continue
                dx, dy = cc[0] - float(p["x"]), cc[1] - float(p["y"])
                if abs(dx) > 2.0 or abs(dy) > 2.0:
                    drift.append((ref, round(dx, 1), round(dy, 1)))
            good = (saved and not miss and not extra and not drift
                    and len(comps2) == len(want_all))
            log("  readback=%d want=%d miss=%d extra=%d drift=%d saved=%s -> %s"
                % (len(comps2), len(want_all), len(miss), len(extra), len(drift),
                   saved, "PASS" if good else "FAIL"))
            if not good:
                log("    miss=%s extra=%s drift=%s" % (miss[:6], extra[:6], drift[:6]))
            results.append((bno, good))

    log("\n" + "=" * 68)
    ok = sum(1 for _, x in results if x)
    log("%s: %d/%d 板 PASS" % (gname, ok, len(results)))
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
