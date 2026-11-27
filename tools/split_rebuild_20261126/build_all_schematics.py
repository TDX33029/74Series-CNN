"""Serial batch: build all split schematics via copy + selective delete.

Skips boards already built (sch_build_result.json present) and boards whose
source board is missing from the project (e.g. B04-2A/B need B04-2_CONV1).
One board at a time, EDA serial, explicit window/project.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PLANS = os.path.join(HERE, "plans")
PART = os.path.join(HERE, "partitions")
REPORTS = os.path.join(HERE, "reports")
PROJ = "74CNN-BRD"
SIMNET = os.path.abspath(os.path.join(HERE, "..", "..", "Simulation", "eda_export", "boards"))


def run(args, timeout=180):
    env = dict(os.environ, MSYS_NO_PATHCONV="1")
    r = subprocess.run(args, capture_output=True, env=env, timeout=timeout)
    out = r.stdout.decode("utf-8", errors="replace")
    try:
        data = json.loads(out[out.index("{"):out.rindex("}") + 1])
    except Exception:
        data = None
    return r.returncode, data, out


def source_boards(window):
    rc, d, out = run(["easyeda", "board", "list", "--project", PROJ,
                      "--window", window])
    if not d or not d.get("ok"):
        raise SystemExit("board list failed: " + out[:300])
    return {b.get("name") for b in (d.get("result", {}).get("boards") or [])}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--window", required=True)
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--only-group", default="")
    a = ap.parse_args()

    jobs = []
    for fn in sorted(glob.glob(os.path.join(PART, "*_final.json"))):
        group = os.path.basename(fn).replace("_final.json", "")
        if a.only_group and group != a.only_group:
            continue
        p = json.load(open(fn, encoding="utf-8"))
        for nb in p["new_boards"]:
            jobs.append((nb["name"], nb["source"], group))
    jobs = jobs[a.start:]

    have = source_boards(a.window)
    log = []
    for i, (board, src, group) in enumerate(jobs, 1):
        rp = os.path.join(PLANS, board, "sch_build_result.json")
        if os.path.exists(rp):
            print("[%d/%d] %s already built, skip" % (i, len(jobs), board), flush=True)
            continue
        if src not in have:
            print("[%d/%d] %s SOURCE MISSING (%s), skip" % (i, len(jobs), board, src),
                  flush=True)
            log.append({"board": board, "source": src, "ok": False, "reason": "source-missing"})
            continue
        netlist = os.path.join(SIMNET, src + ".txt")
        if not os.path.exists(netlist):
            print("[%d/%d] %s NETLIST MISSING, skip" % (i, len(jobs), board), flush=True)
            log.append({"board": board, "source": src, "ok": False, "reason": "netlist-missing"})
            continue
        print("[%d/%d] %s (from %s)" % (i, len(jobs), board, src), flush=True)
        rc, data, out = run(
            [sys.executable, "-I", os.path.join(HERE, "build_split_board.py"),
             board, src, "x", netlist, "--window", a.window], timeout=300)
        ok = rc == 0 and os.path.exists(rp)
        print("   ", "OK" if ok else "FAIL", out.strip().splitlines()[-1] if out.strip() else "",
              flush=True)
        log.append({"board": board, "source": src, "ok": ok})
        if not ok:
            # Frequent writes crash this host's connector; stop rather than
            # racing through the remaining boards with a dead connector.
            chk, d, _ = run(["easyeda", "health", "--window", a.window])
            conn = bool(d and d.get("found", {}).get("raw", {}).get("windows"))
            if not conn:
                print("   connector down -> stop for resume", flush=True)
                break
        time.sleep(8)

    os.makedirs(REPORTS, exist_ok=True)
    rj = os.path.join(REPORTS, "build_all_schematics.json")
    json.dump(log, open(rj, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    ok = sum(1 for x in log if x["ok"])
    print("DONE", ok, "/", len(log), "->", rj, flush=True)


if __name__ == "__main__":
    main()
