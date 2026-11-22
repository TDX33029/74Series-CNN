#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""B03-1 hard-net retry pass. Reads fresh DRC, retries each still-unrouted signal
net individually with official autoroute; optional route-short fallback.
Per net: save -> reload -> DRC, gate Clearance=0. Logs every attempt.

Usage: python route_b03_retry.py [max_rounds]
"""
import json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
WIN = "5f9bd39e-f5b5-4f99-a343-c37a86c1dc0e"
DOC = "d760df1fa8af5bfc"
LAYERS = "1,2,15,16,17,18"
POWER = ["GND", "+5V", "+VLED"]
_env = os.environ.copy(); _env["MSYS_NO_PATHCONV"] = "1"


def run(cmd, timeout_s=None):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       timeout=timeout_s, env=_env)
    return p.returncode, p.stdout.decode("utf-8", "replace")


def parse_json(text):
    i = text.find("{")
    if i < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(text[i:].lstrip())[0]
    except Exception:
        return None


def drc():
    rc, out = run(["easyeda", "pcb", "drc", "--json", "--timeout", "120",
                   "--window", WIN, "--doc", DOC], timeout_s=200)
    d = parse_json(out)
    return d, out


def still_unrouted(d):
    if not d:
        return {}, -1, -1
    counts = d.get("counts", {})
    from collections import Counter
    c = Counter(v.get("net") for v in d.get("violations", [])
                if v.get("net") not in POWER and v.get("rule") == "Connection Error")
    return dict(c), counts.get("Clearance Error", 0), counts.get("Connection Error", 0)


rounds = int(sys.argv[1]) if len(sys.argv) > 1 else 2
budget_s = int(sys.argv[2]) if len(sys.argv) > 2 else 100  # per-net router budget (seconds)
LOG = os.path.join(HERE, "_b03_retry_progress.jsonl")
for rnd in range(rounds):
    d, out = drc()
    json.dump(d, open(os.path.join(HERE, "_b03_retry_r%d_drc.json" % rnd), "w"), ensure_ascii=False)
    nets, clr, conn = still_unrouted(d)
    print("ROUND %d: signal nets still unrouted=%d, signal pts=%d, clearance=%s, total conn=%s" %
          (rnd, len(nets), sum(nets.values()), clr, conn), flush=True)
    if clr != 0:
        print("!! clearance != 0 at retry entry — STOP, must fix before continuing", flush=True)
        break
    if not nets:
        print("No signal nets left. Done.", flush=True)
        break
    # hardest first
    for n, cnt in sorted(nets.items(), key=lambda x: -x[1]):
        t0 = time.time()
        cmd = ["easyeda", "pcb", "autoroute", "--timeout", "%ds" % budget_s,
               "--optimize", "completion", "--layers", LAYERS, "--net", n]
        for p in POWER:
            cmd += ["--ignore-net", p]
        cmd += ["--window", WIN, "--doc", DOC]
        rc, aout = run(cmd, timeout_s=budget_s + 60)
        run(["easyeda", "pcb", "save", "--window", WIN, "--doc", DOC], timeout_s=120)
        run(["easyeda", "doc", "reload", "--window", WIN, "--doc", DOC], timeout_s=180)
        d2, _ = drc()
        n2, clr2, conn2 = still_unrouted(d2)
        left = n2.get(n, 0)
        entry = {"round": rnd, "net": n, "pts_before": cnt, "pts_after": left,
                 "clearance": clr2, "total_conn": conn2,
                 "secs": round(time.time() - t0, 1), "rc": rc}
        print("  %s: %d->%d pts, clearance=%s, totalconn=%s, %.1fs" %
              (n, cnt, left, clr2, conn2, entry["secs"]), flush=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        if clr2 != 0:
            # targeted fix: rip-up + reroute this net, then recheck
            print("   !! clearance introduced by %s -> rip-up + reroute" % n, flush=True)
            run(["easyeda", "pcb", "rip-up", "--net", n, "--window", WIN, "--doc", DOC], timeout_s=180)
            rc2, _ = run(cmd, timeout_s=budget_s + 60)
            run(["easyeda", "pcb", "save", "--window", WIN, "--doc", DOC], timeout_s=120)
            run(["easyeda", "doc", "reload", "--window", WIN, "--doc", DOC], timeout_s=180)
            d3, _ = drc()
            _, clr3, conn3 = still_unrouted(d3)
            print("   after fix: clearance=%s totalconn=%s" % (clr3, conn3), flush=True)
            with open(LOG, "a", encoding="utf-8") as f:
                f.write(json.dumps({"round": rnd, "net": n, "fix": True,
                                    "clearance_after_fix": clr3, "total_conn_after_fix": conn3},
                                   ensure_ascii=False) + "\n")
            if clr3 != 0:
                print("   CLEARANCE STILL BAD — stop and escalate", flush=True)
                sys.exit(2)
print("RETRY DONE", flush=True)
