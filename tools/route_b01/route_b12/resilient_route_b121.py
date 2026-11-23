#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""B12-1_HOSTIO resilient stage runner: auto EDA recovery + fixed window/serial writes.

Mirrors the validated B12-2/B12-3 flow. Only this board is touched.
"""
import json, os, subprocess, sys, time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SCRIPT = os.path.join(ROOT, "tools", "route_b01", "route_b03", "route_board.py")
OUT = os.path.join(ROOT, "tools", "route_b01", "route_b12")
CFG = os.path.join(OUT, "_b12_1_config.json")
RECOVER = os.path.join(ROOT, "tools", "eda_recover.py")
BOARD = "B12-1_HOSTIO"
DOC = "82016c92d0eb15b6"
FIXED_WINDOW = "19c8db19-dcc5-464d-9543-434a51e36e2d"
ENV = os.environ.copy()
ENV["MSYS_NO_PATHCONV"] = "1"
ENV["PYTHONIOENCODING"] = "utf-8"
CAP_S = 4200  # 70 min hard cap, leaves margin for final acceptance inside 1-1.5 h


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


def window_context(window):
    rc, out = run(["easyeda", "health"], 60)
    try:
        i = out.find("{")
        d = json.JSONDecoder().raw_decode(out[i:])[0]
        for w in d["found"]["raw"].get("windows", []):
            if w["windowId"] == window:
                return w.get("context", {})
    except Exception:
        pass
    return {}


def recover():
    print("EDA_STUCK -> eda_recover.py --recover", flush=True)
    rc, out = run(["python", RECOVER, "--recover", "--doc", DOC], 400)
    print(out[-800:], flush=True)
    wins = []
    for _ in range(36):  # connector may need up to 3 min to re-register
        wins = health_windows()
        if wins:
            break
        time.sleep(5)
    if not wins:
        raise SystemExit("no window after recovery")
    w = wins[0]
    print("new window:", w, flush=True)
    # A fresh EDA launch opens the start page: open project + target doc before writes.
    for attempt in range(3):
        ctx = window_context(w)
        if ctx.get("documentUuid") == DOC:
            print("recovery: target doc already active", flush=True)
            return w
        if not ctx.get("projectUuid"):
            run(["easyeda", "project", "open", "--window", w, "--project-uuid",
                 "86c1d8c59be2462ebb49fab075a5c297", "--allow-discard-unsaved"], 120)
        run(["easyeda", "doc", "open", DOC, "--window", w, "--project", "74CNN-BRD"], 180)
        time.sleep(4)
    if window_context(w).get("documentUuid") != DOC:
        raise SystemExit("recovery: could not reopen target doc")
    return w


def stage(window, name, extra):
    cmd = ["python", SCRIPT, name, "--board", BOARD, "--config", CFG,
           "--out-dir", OUT, "--window", window] + extra
    return run(cmd, 3000)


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

    resume = "--resume" in sys.argv
    if resume:
        print("RESUME MODE: skip init/stack, continue route from batch 9", flush=True)
    else:
        window, _ = guarded(window, "init", [], t0)
        window, _ = guarded(window, "stack", [], t0)
    route_extra = ["--size", "6", "--batch-budget", "180"]
    if resume:
        route_extra += ["--start", "12"]
    window, capped = guarded(window, "route", route_extra, t0)
    # H_MEM_SEL4 is a hard net: every legal reroute reintroduced teardrop clearance,
    # so it is deliberately left unrouted and excluded from retry (task hard-net rule).
    window, capped = guarded(window, "retry", ["--budgets", "120,240",
                                               "--exclude", "/B12_S10_TOP_IO/H_MEM_SEL4"], t0)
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
