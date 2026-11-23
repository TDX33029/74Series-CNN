#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Resilient batch runner: route_board stages with automatic EDA recovery on stall."""
import json, os, re, subprocess, sys, time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SCRIPT = os.path.join(ROOT, "tools", "route_b01", "route_b03", "route_board.py")
OUT = os.path.join(ROOT, "tools", "route_b01", "route_b12")
CFG = os.path.join(OUT, "_b12_config.json")
BOARD = "B12-2_HOSTIO"
RECOVER = os.path.join(ROOT, "tools", "eda_recover.py")
DOC = "0a492c0aa955e7cc"
ENV = os.environ.copy()
ENV["MSYS_NO_PATHCONV"] = "1"
ENV["PYTHONIOENCODING"] = "utf-8"


def run(cmd, timeout):
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           timeout=timeout, env=ENV, cwd=ROOT)
        return p.returncode, p.stdout.decode("utf-8", "replace")
    except subprocess.TimeoutExpired as e:
        return -99, (e.stdout or b"").decode("utf-8", "replace") if isinstance(e.stdout, bytes) else ""


def health_windows():
    rc, out = run(["easyeda", "health"], 60)
    try:
        i = out.find("{")
        d = json.JSONDecoder().raw_decode(out[i:])[0]
        return [w["windowId"] for w in d["found"]["raw"].get("windows", [])]
    except Exception:
        return []


def recover():
    print("EDA_STUCK detected -> running eda_recover.py --recover", flush=True)
    rc, out = run(["python", RECOVER, "--recover", "--doc", DOC], 400)
    print(out[-600:], flush=True)
    for _ in range(6):
        wins = health_windows()
        if wins:
            print("new window:", wins[0], flush=True)
            return wins[0]
        time.sleep(5)
    raise SystemExit("no window after recovery")


def stage(window, name, extra):
    cmd = ["python", SCRIPT, name, "--board", BOARD, "--config", CFG,
           "--out-dir", OUT, "--window", window] + extra
    return run(cmd, 1200)


def main():
    name = sys.argv[1]
    extra = sys.argv[2:]
    window = health_windows()
    if not window:
        window = [recover()]
    window = window[0]
    print("stage=%s window=%s extra=%s" % (name, window, extra), flush=True)
    for attempt in range(8):
        rc, out = stage(window, name, extra)
        print(out[-4000:], flush=True)
        if "EDA_STUCK" in out or "no connector" in out.lower():
            window = recover()
            continue
        if rc != 0 and ("Clearance still" in out or "clearance unresolved" in out):
            raise SystemExit("CLEARANCE_UNRESOLVED")
        print("STAGE_DONE rc=%s" % rc, flush=True)
        return rc
    raise SystemExit("too many recoveries")


if __name__ == "__main__":
    main()
