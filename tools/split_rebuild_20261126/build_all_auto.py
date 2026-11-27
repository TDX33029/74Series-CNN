"""Serial batch with automatic EDA recovery on connector crash.

The host connector crashes after ~2-3 consecutive board.copy/prim-delete
batches.  This driver detects the crash, force-restarts EasyEDA, reopens the
project, and resumes from the next unfinished board -- no manual intervention.

    python -I build_all_auto.py
"""
from __future__ import annotations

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
PROJECT_UUID = "86c1d8c59be2462ebb49fab075a5c297"
PAGE_UUID = "a4bb00619fed40e7"  # B06-1 logic page, any page works to open project
EDA_EXE = r"C:\Program Files\lceda-pro\lceda-pro.exe"
SIMNET = os.path.abspath(os.path.join(HERE, "..", "..", "Simulation", "eda_export", "boards"))
MAX_RECOVER = 60


def run(args, timeout=300):
    env = dict(os.environ, MSYS_NO_PATHCONV="1")
    r = subprocess.run(args, capture_output=True, env=env, timeout=timeout)
    out = r.stdout.decode("utf-8", errors="replace")
    err = r.stderr.decode("utf-8", errors="replace")
    try:
        data = json.loads(out[out.index("{"):out.rindex("}") + 1])
    except Exception:
        data = None
    return r.returncode, data, out, err


def window():
    _, d, _, _ = run(["easyeda", "health"])
    if d:
        for w in d.get("found", {}).get("raw", {}).get("windows", []):
            if w.get("context", {}).get("projectName") == PROJ:
                return w["windowId"]
    return None


def recover():
    print("  [recover] killing lceda-pro...", flush=True)
    run(["taskkill", "/F", "/IM", "lceda-pro.exe"], timeout=40)
    time.sleep(4)
    # Direct Popen triggers Windows UAC elevation (WinError 740) for this exe;
    # Start-Process via PowerShell launches it without prompting.
    subprocess.run(["powershell", "-Command", "Start-Process '%s'" % EDA_EXE],
                   capture_output=True, timeout=60)
    print("  [recover] launched, waiting for connector...", flush=True)
    w = None
    for _ in range(30):
        time.sleep(6)
        _, d, _, _ = run(["easyeda", "health"])
        if d:
            for win in d.get("found", {}).get("raw", {}).get("windows", []):
                if win.get("context", {}).get("projectName") == PROJ:
                    w = win["windowId"]
                    break
        if w:
            break
    if not w:
        # window up but project not open -> open it
        _, d, _, _ = run(["easyeda", "health"])
        if d and d.get("found", {}).get("raw", {}).get("windows"):
            cand = d["found"]["raw"]["windows"][0]["windowId"]
            run(["easyeda", "project", "open", "--window", cand,
                 "--project-uuid", PROJECT_UUID, "--page-uuid", PAGE_UUID,
                 "--allow-discard-unsaved"], timeout=90)
            for _ in range(20):
                time.sleep(6)
                w = window()
                if w:
                    break
    if not w:
        print("  [recover] FAILED to recover window", flush=True)
        return None
    # wait for page readable
    for _ in range(10):
        time.sleep(4)
        _, d, _, _ = run(["easyeda", "sch", "list", "--page", PAGE_UUID,
                          "--window", w, "--project", PROJ])
        if d and d.get("ok"):
            break
    print("  [recover] ready, window", w, flush=True)
    return w


def main():
    jobs = []
    for fn in sorted(glob.glob(os.path.join(PART, "*_final.json"))):
        p = json.load(open(fn, encoding="utf-8"))
        for nb in p["new_boards"]:
            jobs.append((nb["name"], nb["source"]))

    w = window()
    if not w:
        w = recover()
    if not w:
        raise SystemExit("no 74CNN-BRD window")

    recovers = 0
    log = []
    for i, (board, src) in enumerate(jobs, 1):
        rp = os.path.join(PLANS, board, "sch_build_result.json")
        if os.path.exists(rp):
            continue
        if not window():
            w = recover()
            recovers += 1
            if not w or recovers > MAX_RECOVER:
                print("too many recovers, stop", flush=True)
                break
        netlist = os.path.join(SIMNET, src + ".txt")
        print("[%d/%d] %s (from %s) w=%s" % (i, len(jobs), board, src, w[:8]),
              flush=True)
        rc, d, out, err = run(
            [sys.executable, "-I", os.path.join(HERE, "build_split_board.py"),
             board, src, "x", netlist, "--window", w], timeout=300)
        ok = rc == 0 and os.path.exists(rp)
        print("   ", "OK" if ok else "FAIL", flush=True)
        log.append({"board": board, "source": src, "ok": ok})
        time.sleep(2)
        if not ok:
            w2 = window()
            if not w2:
                print("   connector down, recovering...", flush=True)
                w = recover()
                recovers += 1
                if not w or recovers > MAX_RECOVER:
                    break

    os.makedirs(REPORTS, exist_ok=True)
    json.dump(log, open(os.path.join(REPORTS, "build_all_auto.json"), "w",
                        encoding="utf-8"), ensure_ascii=False, indent=1)
    done = sum(1 for x in log if x["ok"])
    total_built = len(glob.glob(os.path.join(PLANS, "*", "sch_build_result.json")))
    print("DONE this run", done, "/", len(log), "total built", total_built,
          "recovers", recovers, flush=True)


if __name__ == "__main__":
    main()
