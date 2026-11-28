#!/usr/bin/env python3
"""按 v3_layout_final 的排版把一块板落地到原理图页（CLI 逐条，带重试与续跑）。

与 reconcile/apply_board.py 的区别：
  * 坐标来自 v3_layout_final（满宽打包、避开标题栏、bbox 已修正），
    而不是 v3_compositions_full（那里 bbox 膨胀 10 倍，器件全被挤到图纸外）
  * 连接走 `sch autoconnect`（自带方向/避碰评分、幂等跳过已连好的）
    而不是 `sch connect`（每条都要读整页源码，密页上必然断连）

已验证事实：
  * `sch place --designator R30087` 一次调用原子设定位号，
    响应 designator 即最终值（33/33 成功）
  * playbook 的 schematic.component.place **不接受 designator**，
    宿主会自行改号（U9135→U1），不可用

用法：
  python -I -m reconcile.apply_layout --board B08-5_FC1-2 --page <uuid> --window <win>
  python -I -m reconcile.apply_layout --board B08-5_FC1-2 --page <uuid> --window <win> --resume
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
LAYOUT = os.path.join(ROOT, "v3_layout_final")
SUBS = os.path.join(ROOT, "v3_device_substitutes.json")
NETDIR = os.path.join(ROOT, "split_netlists_v3")
JOURNAL_DIR = os.path.join(ROOT, ".work", "apply_journal")

CONN_LIB = "0819f05c4eef4c71ace90d822a990e87"
CONN_FP = "HDR-TH_64P-P2.54-V-M-R2-C32-S2.54-2"
CONN_DEV = "0b58c6d6f14741e481378bf157344802"


def sh(args, timeout=120):
    env = dict(os.environ, MSYS_NO_PATHCONV="1")
    try:
        r = subprocess.run(args, cwd=ROOT, env=env, capture_output=True,
                           text=True, encoding="utf-8", errors="replace",
                           timeout=timeout)
    except subprocess.TimeoutExpired:
        return False, "LOCAL_TIMEOUT"
    return r.returncode == 0, (r.stdout or "") + (r.stderr or "")


def queued_ok(window, wait_s=60):
    t0 = time.time()
    while time.time() - t0 < wait_s:
        ok, out = sh(["easyeda", "project", "info", "--window", window], timeout=40)
        if ok and '"ok": true' in out:
            return True
        time.sleep(5)
    return False


def netlist_parttypes(board):
    import re
    p = os.path.join(NETDIR, board + ".txt")
    out = {}
    if not os.path.isfile(p):
        return out
    t = open(p, encoding="utf-8", errors="replace").read()
    for m in re.finditer(
            r"\[\nDESIGNATOR\n(.+?)\nFOOTPRINT\n(.+?)\nPARTTYPE\n(.+?)\n", t):
        out[m.group(1).strip()] = (m.group(3).strip(), m.group(2).strip())
    return out


def resolve(ref, pf, pt, ident, sub):
    if ref.startswith("J_") or pf == CONN_FP:
        return CONN_LIB, CONN_DEV
    hit = ident.get("%s|%s" % (pt, pf))
    if not hit:
        cands = [v for k, v in ident.items() if k.endswith("|" + pf)]
        if len({c["deviceUuid"] for c in cands}) == 1:
            hit = cands[0]
    if not hit:
        return None, None
    du, lu = hit["deviceUuid"], hit["libraryUuid"]
    if du in sub:
        du = sub[du]["uuid"]
    return lu, du


def load_journal(path):
    done = set()
    if not os.path.isfile(path):
        return done
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("status") == "ok":
            done.add(r.get("id"))
    return done


def append_journal(path, rec):
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())


def run_step(args, window, journal, step_id, retries=5):
    for attempt in range(1, retries + 1):
        ok, out = sh(args, timeout=120)
        if ok and '"ok": true' in out:
            append_journal(journal, {"id": step_id, "status": "ok",
                                     "attempt": attempt})
            return True
        low = out.lower()
        stalled = ("did not respond" in low or "deadline exceeded" in low
                   or "LOCAL_TIMEOUT" in out or "stalled" in low
                   or "queue blocked" in low)
        append_journal(journal, {"id": step_id, "status": "retry",
                                 "attempt": attempt, "reason": out[-250:]})
        if stalled:
            queued_ok(window, wait_s=60)
            time.sleep(2)
        else:
            time.sleep(2)
    append_journal(journal, {"id": step_id, "status": "fail"})
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", required=True)
    ap.add_argument("--page", required=True, help="目标原理图页 uuid")
    ap.add_argument("--window", required=True)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--stage", default="all", choices=["all", "place", "connect"])
    ap.add_argument("--page-index", type=int, default=0)
    a = ap.parse_args()

    os.makedirs(JOURNAL_DIR, exist_ok=True)
    journal = os.path.join(JOURNAL_DIR, "%s.p%d.jsonl" % (a.board, a.page_index))
    done = load_journal(journal) if a.resume else set()

    lay = json.load(open(os.path.join(LAYOUT, a.board + ".json"), encoding="utf-8"))
    if a.page_index >= len(lay["pages"]):
        print("!! %s 只有 %d 页" % (a.board, len(lay["pages"])))
        return 2
    pg = lay["pages"][a.page_index]

    ident = json.load(open(os.path.join(ROOT, "v3_device_identity.json"),
                           encoding="utf-8"))
    sub = json.load(open(SUBS, encoding="utf-8"))["substitutes"]
    ref2pf = netlist_parttypes(a.board)

    stats = {"place_ok": 0, "place_skip": 0, "place_fail": 0,
             "conn_spec": 0, "conn_res": None}
    failed = []

    if a.stage in ("all", "place"):
        print("=== place %d 器件 -> page %s ===" % (len(pg["placements"]), a.page))
        for pl in pg["placements"]:
            ref = pl["designator"]
            sid = "place-%s" % ref
            if sid in done:
                stats["place_skip"] += 1
                continue
            pt, pf = ref2pf.get(ref, ("", ""))
            lu, du = resolve(ref, pf, pt, ident, sub)
            if not du:
                print("  !! %s 无法解析器件身份 (PARTTYPE=%s FP=%s)" % (ref, pt, pf))
                stats["place_fail"] += 1
                failed.append(ref)
                continue
            args = ["easyeda", "sch", "place",
                    "--lib", lu, "--uuid", du,
                    "--x", str(int(pl["x"])), "--y", str(int(pl["y"])),
                    "--designator", ref, "--window", a.window]
            if run_step(args, a.window, journal, sid):
                stats["place_ok"] += 1
            else:
                stats["place_fail"] += 1
                failed.append(ref)
                print("  FAIL %s" % ref)

        # 位号校正（必需，且必须在 save **之后**）：
        # 实测 `sch place --designator` 在内存里位号是对的，但 `sch save`
        # 会触发宿主重新编号（U9135->U1、Q20044->Q1、R30087->R5，18/33）。
        # 所以流程是 place -> save -> 按坐标核对 -> rename -> save。
        print("=== 位号校正 ===")
        sh(["easyeda", "sch", "save", "--window", a.window], timeout=200)
        ok, out = sh(["easyeda", "sch", "list", "--include-pins",
                      "--window", a.window], timeout=240)
        fixed = 0
        if not ok or '"ok": true' not in out:
            print("  !! 读回失败，跳过位号校正")
            failed.append("designator-verify-read")
        else:
            cur = json.loads(out[out.find("{"):])
            comps = [c for c in (cur.get("result") or {}).get("components") or []
                     if c.get("componentType") == "part"]
            bypos = {}
            for c in comps:
                if c.get("x") is None or c.get("y") is None:
                    continue
                bypos[(int(c["x"]), int(c["y"]))] = c
            for pl in pg["placements"]:
                k = (int(pl["x"]), int(pl["y"]))
                c = bypos.get(k)
                if not c:
                    continue
                if c.get("designator") != pl["designator"]:
                    r = sh(["easyeda", "sch", "modify",
                            "--id", c["primitiveId"],
                            "--designator", pl["designator"],
                            "--window", a.window], timeout=120)
                    if r[0] and '"ok": true' in r[1]:
                        fixed += 1
                    else:
                        failed.append("rename:%s" % pl["designator"])
            print("  改名 %d 个" % fixed)
            stats["renamed"] = fixed
            if fixed:
                sh(["easyeda", "sch", "save", "--window", a.window], timeout=200)

    if a.stage in ("all", "connect"):
        spec = {"connections": [], "rules": {}}
        for pl in pg["placements"]:
            for p in pl["pins"]:
                net = p.get("net") or ""
                if not net:
                    continue
                spec["connections"].append({
                    "pin": "%s:%s" % (pl["designator"], p["number"]),
                    "kind": "net_port_bi", "net": net})
        stats["conn_spec"] = len(spec["connections"])
        path = os.path.join(JOURNAL_DIR, "%s.p%d.spec.json" % (a.board, a.page_index))
        json.dump(spec, open(path, "w", encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        print("=== autoconnect %d 连接（幂等，已连的自动跳过）===" % len(spec["connections"]))
        sid = "autoconnect-p%d" % a.page_index
        # 分块提交，每块 60 条，降低单次失败面
        CH = 60
        conns = spec["connections"]
        n_ok = 0
        for i in range(0, len(conns), CH):
            chunk = {"connections": conns[i:i + CH], "rules": {}}
            cp = os.path.join(JOURNAL_DIR,
                              "%s.p%d.c%d.json" % (a.board, a.page_index, i // CH))
            json.dump(chunk, open(cp, "w", encoding="utf-8", newline="\n"),
                      ensure_ascii=False, indent=1)
            ok, out = sh(["easyeda", "sch", "autoconnect", "--spec", cp,
                          "--window", a.window], timeout=300)
            try:
                j = out[out.find("{"):]
                r = json.JSONDecoder().raw_decode(j)[0]
                n_ok += len(r.get("succeeded") or [])
                fails = r.get("failed") or []
                if fails:
                    failed.extend(["conn:%s" % f for f in fails[:20]])
                print("  chunk %d: ok=%d fail=%d"
                      % (i // CH, len(r.get("succeeded") or []), len(fails)))
            except Exception:
                ok2 = '"ok": true' in out
                print("  chunk %d: 解析失败 ok=%s" % (i // CH, ok2))
                if not ok2:
                    failed.append("chunk%d" % (i // CH))
        stats["conn_res"] = n_ok

    print("\n" + "=" * 56)
    print(json.dumps(stats, ensure_ascii=False))
    if failed:
        print("问题 %d 项，前 12: %s" % (len(failed), ", ".join(map(str, failed[:12]))))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
