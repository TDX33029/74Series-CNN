#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""B12-1 safe per-net retry: never keep a net that introduces clearance violations."""
import json, os, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
OUT = os.path.join(ROOT, "tools", "route_b01", "route_b12")
sys.path.insert(0, os.path.join(ROOT, "tools", "route_b01", "route_b03"))
sys.path.insert(0, OUT)
import route_board as rb
import resilient_route_b121 as rr

BOARD = "B12-1_HOSTIO"
DOC = "82016c92d0eb15b6"
HARD = {"/B12_S10_TOP_IO/H_MEM_SEL4", "LOAD_EN"}
DEADLINE_S = 1500  # 25 min soft cap for retry only

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def main():
    rb.OUT_DIR = OUT
    window = rr.health_windows()[0]
    cfg = {"board": BOARD, "doc": DOC, "window": window}
    print("safe retry start window=%s" % window, flush=True)

    def ensure_clean():
        """Return (drc dict, window) with Clearance=0 (rip up offending nets as needed)."""
        nonlocal cfg, window
        for _ in range(5):
            try:
                d, _, _ = rb.drc(cfg)
            except SystemExit as e:
                if "EDA_STUCK" not in str(e):
                    raise
                window = rr.recover()
                cfg["window"] = window
                continue
            if not d:
                window = rr.recover()
                cfg["window"] = window
                continue
            bad = rb.clearance_nets(d)
            if not bad:
                return d
            print("  clean-up rip-up: %s" % bad, flush=True)
            for n in bad:
                rb.run(["easyeda", "pcb", "rip-up", "--net", n,
                        "--window", cfg["window"], "--doc", DOC], 180)
            d, _ = rb.save_reload_drc(cfg)
            if d and rb.clr_of(d) == 0:
                return d
        raise SystemExit("could not restore Clearance=0 before retry")

    d = ensure_clean()
    un = rb.signal_unrouted(d)
    left = {n: c for n, c in un.items() if n in HARD}
    targets = [n for n, _ in sorted(un.items(), key=lambda x: -x[1]) if n not in HARD]
    print("initial signal left nets=%d pts=%d targets=%d hard=%s" %
          (len(un), sum(un.values()), len(targets), sorted(HARD)), flush=True)

    t0 = time.time()
    for n in targets:
        if time.time() - t0 > DEADLINE_S:
            print("SAFE_RETRY TIME CAP reached, leaving %d nets" % (len(targets) - targets.index(n)), flush=True)
            break
        before = rb.signal_unrouted(d or {}).get(n, 0)
        t1 = time.time()
        rc, to, res, raw = rb.autoroute(cfg, [n], 120, "safe-retry")
        try:
            d2, _ = rb.save_reload_drc(cfg)
        except SystemExit as e:
            if "EDA_STUCK" not in str(e):
                raise
            window = rr.recover()
            cfg["window"] = window
            d2, _ = rb.save_reload_drc(cfg)
        if not d2:
            window = rr.recover()
            cfg["window"] = window
            d2 = ensure_clean()
        clr = rb.clr_of(d2)
        after = rb.signal_unrouted(d2).get(n, 0)
        if clr != 0:
            bad = rb.clearance_nets(d2) or [n]
            print("  %s: clearance=%s (%s) -> RIP UP" % (n, clr, bad), flush=True)
            for bn in bad:
                rb.run(["easyeda", "pcb", "rip-up", "--net", bn,
                        "--window", cfg["window"], "--doc", DOC], 180)
            d3, _ = rb.save_reload_drc(cfg)
            d = ensure_clean() if (not d3 or rb.clr_of(d3) != 0) else d3
            left[n] = rb.signal_unrouted(d).get(n, before)
        else:
            d = d2
            if after > 0:
                left[n] = after
            print("  %s: %d->%d pts clr=0 %.1fs" % (n, before, after, time.time() - t1), flush=True)

    json.dump(dict(left), open(os.path.join(OUT, "%s_leave_to_user.json" % BOARD), "w",
                               encoding="utf-8"), ensure_ascii=False, indent=1)
    print("SAFE_RETRY DONE left=%d pts=%d elapsed=%.1fs detail=%s" %
          (len(left), sum(left.values()), time.time() - t0,
           json.dumps(left, ensure_ascii=False)), flush=True)


if __name__ == "__main__":
    main()
