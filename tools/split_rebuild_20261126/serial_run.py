"""Run build_v2 one board at a time; recover on crash; stop on repeated failure."""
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
PART = os.path.join(HERE, "partitions")
WIN = sys.argv[1]


def jobs():
    out = []
    for fn in sorted(glob.glob(os.path.join(PART, "*_final.json"))):
        for nb in json.load(open(fn, encoding="utf-8"))["new_boards"]:
            rp = os.path.join(PLANS, nb["name"], "sch_build_result.json")
            if not os.path.exists(rp) and nb["source"] != "B04-2_CONV1":
                out.append((nb["name"], nb["source"]))
    return out


def build(board, src, win):
    r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "build_v2.py"),
                        board, src, "--window", win], capture_output=True, timeout=400)
    out = r.stdout.decode("utf-8", errors="replace")
    err = r.stderr.decode("utf-8", errors="replace")
    print(out.strip().splitlines()[-1] if out.strip() else "", err[-150:], flush=True)


def main():
    js = jobs()
    print("jobs", len(js), flush=True)
    win = WIN
    for i, (board, src) in enumerate(js, 1):
        rp = os.path.join(PLANS, board, "sch_build_result.json")
        print("[%d/%d] %s" % (i, len(js), board), end=" ", flush=True)
        build(board, src, win)
        if os.path.exists(rp):
            continue
        # crash -> reboot once and retry
        win = boot()
        if not win:
            print("boot failed, stop", flush=True)
            break
        print("   retry", board, end=" ", flush=True)
        build(board, src, win)
        print("   result", os.path.exists(rp), flush=True)
    done = sum(1 for _, b in jobs() if os.path.exists(os.path.join(PLANS, b, "sch_build_result.json")))
    print("FINISHED done", done, "remaining", len(jobs()), flush=True)


if __name__ == "__main__":
    main()
