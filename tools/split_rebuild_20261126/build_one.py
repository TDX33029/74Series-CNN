"""Build one split board with window auto-detect and connector recovery."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SIMNET = os.path.join(ROOT, "Simulation", "eda_export", "boards")
PROJ = "74CNN-BRD"
PROJECT_UUID = "86c1d8c59be2462ebb49fab075a5c297"
PAGE_UUID = "a4bb00619fed40e7"
EDA_EXE = r"C:\Program Files\lceda-pro\lceda-pro.exe"


def run(args, timeout=300):
    r = subprocess.run(args, capture_output=True, timeout=timeout)
    out = r.stdout.decode("utf-8", errors="replace")
    try:
        return r.returncode, json.loads(out[out.index("{"):out.rindex("}") + 1]), out
    except Exception:
        return r.returncode, None, out


def window():
    _, d, _ = run(["easyeda", "health"])
    for w in (d or {}).get("found", {}).get("raw", {}).get("windows", []):
        if (w.get("context") or {}).get("projectName") == PROJ:
            return w["windowId"]
    return None


def recover():
    print("[recover] restart EDA", flush=True)
    run(["taskkill", "/F", "/IM", "lceda-pro.exe"], timeout=40)
    time.sleep(4)
    subprocess.run(["powershell", "-Command", "Start-Process '%s'" % EDA_EXE],
                   capture_output=True, timeout=60)
    w = None
    for _ in range(30):
        time.sleep(6)
        # After a restart no window has the project yet: grab any connector
        # window and open the project into it.
        _, d, _ = run(["easyeda", "health"])
        ws = (d or {}).get("found", {}).get("raw", {}).get("windows", [])
        w = window()
        if w:
            break
        if ws:
            run(["easyeda", "project", "open", "--window", ws[0]["windowId"],
                 "--project-uuid", PROJECT_UUID, "--page-uuid", PAGE_UUID,
                 "--allow-discard-unsaved"], timeout=90)
    if not w:
        w = window()
    for _ in range(20):
        time.sleep(5)
        _, d, _ = run(["easyeda", "board", "list", "--project", PROJ,
                       "--window", w or ""])
        if d and d.get("ok") and len((d.get("result") or {}).get("boards") or []) > 50:
            break
    for _ in range(10):
        time.sleep(4)
        _, d, _ = run(["easyeda", "sch", "list", "--page", PAGE_UUID,
                       "--window", w or "", "--project", PROJ])
        if d and d.get("ok"):
            break
    return w


board, src = sys.argv[1], sys.argv[2]
rp = os.path.join(HERE, "plans", board, "sch_build_result.json")
if os.path.exists(rp) and "--force" not in sys.argv:
    print("already built, skip", flush=True)
    sys.exit(0)
w = window()
if not w:
    w = recover()
if not w:
    sys.exit("no window")
netlist = os.path.join(SIMNET, src + ".txt")
for attempt in range(4):
    print("[attempt %d] %s from %s w=%s" % (attempt + 1, board, src, w[:8]), flush=True)
    rc, _, out = run([sys.executable, "-I", os.path.join(HERE, "build_split_board.py"),
                      board, src, "x", netlist, "--window", w], timeout=300)
    print(out[-1200:], flush=True)
    if os.path.exists(rp):
        print("DONE", board, flush=True)
        sys.exit(0)
    w = recover()
    if not w:
        sys.exit("recover failed")
sys.exit("all attempts failed")
