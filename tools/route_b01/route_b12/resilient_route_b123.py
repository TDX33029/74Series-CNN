#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""B12-3_HOSTIO resilient stage runner: auto EDA recovery + fixed window/serial writes."""
import json, os, subprocess, sys, time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SCRIPT = os.path.join(ROOT, "tools", "route_b01", "route_b03", "route_board.py")
OUT = os.path.join(ROOT, "tools", "route_b01", "route_b12")
CFG = os.path.join(OUT, "_b12_config.json")
RECOVER = os.path.join(ROOT, "tools", "eda_recover.py")
BOARD = "B12-3_HOSTIO"
DOC = "19fcdf94ef2e226b"
FIXED_WINDOW = "19c8db19-dcc5-464d-9543-434a51e36e2d"
ENV = os.environ.copy()
ENV["MSYS_NO_PATHCONV"] = "1"
ENV["PYTHONIOENCODING"] = "utf-8"
CAP_S = 4500  # 75 min soft cap, leaves time for final acceptance


def run(cmd, timeout):
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           timeout=timeout, env=ENV, cwd=ROOT)
        return p.returncode, p.stdout.decode("utf-8", "replace")
    except subprocess.TimeoutExpired as e:
        out = e.stdout or b""
        return -99, out.decode("utf-8", "replace") if isinstance(out, bytes) else str(out)


def health_windows():
    rc, out = run(["easyeda", "health"], 60)
    try:
        i = out.find("{")
        d = json.JSONDecoder().raw_decode(out[i:])[0]
        return [w["windowId"] for w in d["found"]["raw"].get("windows", [])]
    except Exception:
        return []


def recover():
    print("EDA_STUCK -> eda_recover.py --recover", flush=True)
    rc, out = run(["python", RECOVER, "--recover", "--doc", DOC], 400)
    print(out[-800:], flush=True)
    for _ in range(8):
        wins = health_windows()
        if wins:
            print("new window:", wins[0], flush=True)
            return wins[0]
        time.sleep(5)
    raise SystemExit("no window after recovery")


def stage(window, name, extra):
    cmd = ["python", SCRIPT, name, "--board", BOARD, "--config", CFG,
           "--out-dir", OUT, "--window", window] + extra
    return run(cmd, 1800)


def guarded(window, name, extra, t0):
    for attempt in range(8):
        if time.time() - t0 > CAP_S and name in ("route", "retry"):
            print("TIME_CAP reached, skipping stage %s" % name, flush=True)
            return window, True
        rc, out = stage(window, name, extra)
        print(out[-3500:], flush=True)
        if "EDA_STUCK" in out or "no connector" in out.lower() or not health_windows():
            window = recover()
            continue
        if rc != 0:
            raise SystemExit("STAGE %s FAILED rc=%s" % (name, rc))
        print("STAGE %s DONE" % name, flush=True)
        return window, False
    raise SystemExit("too many recoveries in stage %s" % name)


def main():
    t0 = time.time()
    wins = health_windows()
    window = wins[0] if wins else recover()
    print("start window=%s (fixed=%s)" % (window, FIXED_WINDOW), flush=True)
    if window != FIXED_WINDOW:
        print("NOTE: window differs from fixed baseline (after recovery)", flush=True)

    window, _ = guarded(window, "init", [], t0)
    window, _ = guarded(window, "stack", [], t0)
    window, _ = guarded(window, "route", ["--size", "6", "--batch-budget", "180"], t0)
    window, capped = guarded(window, "retry", ["--budgets", "120,240"], t0)
    window, _ = guarded(window, "final", [], t0)

    # Second DRC after a fresh doc reload, native raw output archived verbatim.
    run(["easyeda", "doc", "reload", "--window", window, "--doc", DOC], 180)
    rc, out = run(["easyeda", "pcb", "drc", "--json", "--timeout", "120",
                   "--window", window, "--doc", DOC], 220)
    with open(os.path.join(OUT, "%s_final_drc_window2.json" % BOARD), "w", encoding="utf-8") as f:
        f.write(out)
    print("WINDOW2 DRC rc=%s bytes=%d elapsed=%.1fs" % (rc, len(out), time.time() - t0), flush=True)


if __name__ == "__main__":
    main()
