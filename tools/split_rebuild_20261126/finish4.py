"""Finish the 3 stubborn boards: reboot before each, resume from progress."""
from __future__ import annotations

import glob
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from eda_boot import boot

PLANS = os.path.join(HERE, "plans")
BOARDS = [("B09-2B_FC2", "B09-2_FC2"),
          ("B09-5A_FC2", "B09-5_FC2"),
          ("B10-1B_ARGMAX", "B10-1_ARGMAX")]


def win():
    r = subprocess.run(["easyeda", "health"], capture_output=True)
    s = r.stdout.decode("utf-8", errors="replace")
    try:
        d = json.loads(s[s.index("{"):s.rindex("}") + 1])
    except Exception:
        return None
    for w in (d.get("found", {}).get("raw", {}).get("windows", [])):
        if (w.get("context") or {}).get("projectName") == "74CNN-BRD":
            return w["windowId"]
    return None


def build(board, src, w):
    r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "build_v2.py"),
                        board, src, "--window", w], capture_output=True, timeout=400)
    out = r.stdout.decode("utf-8", errors="replace")
    line = out.strip().splitlines()[-1] if out.strip() else ""
    print("   ", line.encode("ascii", "replace").decode("ascii")[:200], flush=True)


def main():
    for board, src in BOARDS:
        rp = os.path.join(PLANS, board, "sch_build_result.json")
        if os.path.exists(rp):
            print(board, "already done", flush=True)
            continue
        # clean stale progress so each board starts fresh
        for f in glob.glob(os.path.join(PLANS, board, "build_progress.json")):
            os.remove(f)
        print("[start]", board, flush=True)
        w = win() or boot()
        build(board, src, w)
        for attempt in range(4):
            if os.path.exists(rp):
                break
            print("[retry]", board, attempt + 1, flush=True)
            w = boot()
            if not w:
                break
            build(board, src, w)
        print("[end]", board, "OK" if os.path.exists(rp) else "FAILED", flush=True)
    done = sum(1 for b, _ in BOARDS
               if os.path.exists(os.path.join(PLANS, b, "sch_build_result.json")))
    print("FINISHED", done, "/", len(BOARDS), flush=True)


if __name__ == "__main__":
    main()
