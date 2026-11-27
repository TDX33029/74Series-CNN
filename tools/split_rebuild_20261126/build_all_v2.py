"""Serial batch driver for build_v2.py with automatic EDA recovery."""
from __future__ import annotations

import glob
import json
import os
import subprocess
import sys
import time

def safe(s):
    return s.encode("ascii", "replace").decode("ascii")

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from eda_boot import boot
PLANS = os.path.join(HERE, "plans")
PART = os.path.join(HERE, "partitions")
REPORTS = os.path.join(HERE, "reports")


def jobs():
    out = []
    for fn in sorted(glob.glob(os.path.join(PART, "*_final.json"))):
        p = json.load(open(fn, encoding="utf-8"))
        for nb in p["new_boards"]:
            rp = os.path.join(PLANS, nb["name"], "sch_build_result.json")
            if os.path.exists(rp):
                continue
            out.append((nb["name"], nb["source"]))
    return out


def have_sources(w, js):
    """Filter out boards whose source board no longer exists in the project."""
    names = set()
    for _ in range(20):
        r = subprocess.run(["easyeda", "board", "list", "--project", "74CNN-BRD",
                            "--window", w], capture_output=True, timeout=120)
        s = r.stdout.decode("utf-8", errors="replace")
        try:
            d = json.loads(s[s.index("{"):s.rindex("}") + 1])
        except Exception:
            time.sleep(3)
            continue
        bs = (d.get("result") or {}).get("boards") or []
        if len(bs) > 50:
            names = {b.get("name") for b in bs}
            break
        time.sleep(3)
    if not names:
        return js
    out = []
    for board, src in js:
        if src in names:
            out.append((board, src))
        else:
            print("SKIP source missing:", board, "needs", src, flush=True)
    return out


def window_alive():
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


def main():
    js = jobs()
    w = window_alive() or boot()
    if not w:
        sys.exit("no window")
    js = have_sources(w, js)
    print("jobs", len(js), flush=True)
    recovers = 0
    for i, (board, src) in enumerate(js, 1):
        rp = os.path.join(PLANS, board, "sch_build_result.json")
        for attempt in range(6):
            if not window_alive():
                w = boot()
                recovers += 1
            print("[%d/%d] %s from %s attempt %d w=%s" %
                  (i, len(js), board, src, attempt + 1, w[:8]), flush=True)
            r = subprocess.run([sys.executable, "-I",
                                os.path.join(HERE, "build_v2.py"),
                                board, src, "--window", w],
                               capture_output=True, timeout=400)
            out = r.stdout.decode("utf-8", errors="replace")
            err = r.stderr.decode("utf-8", errors="replace")
            print(safe(out[-700:]), safe(err[-300:]), flush=True)
            if os.path.exists(rp):
                print("   OK", flush=True)
                break
            print("   FAIL, recovering...", flush=True)
            w = boot()
            recovers += 1
        else:
            print("   GIVE UP", board, flush=True)
        time.sleep(2)
    done = sum(1 for _, b in js if os.path.exists(os.path.join(PLANS, b, "sch_build_result.json")))
    print("DONE", done, "/", len(js), "recovers", recovers, flush=True)


if __name__ == "__main__":
    main()
