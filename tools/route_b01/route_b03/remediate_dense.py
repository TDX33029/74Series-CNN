#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Dense-board remediation: route remaining signal nets ONE AT A TIME on 2 layers
(fast), with save->reload->DRC gate. If a route introduces Clearance, rip it up and
retry on inner layers only; if still bad, rip up and leave that net for the user.

Usage: python remediate_dense.py --board B04-2_CONV1 --config _b04_boards.json \
       --out-dir ../route_b04 --limit 8 --budget 120
"""
import argparse
import json
import os
import subprocess
import time
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
POWER = ["GND", "+5V", "+VLED"]
POWER_SET = set(POWER)
_env = os.environ.copy()
_env["MSYS_NO_PATHCONV"] = "1"


def run(cmd, t=300):
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           timeout=t, env=_env, shell=False)
        return p.returncode, p.stdout.decode("utf-8", "replace"), False
    except subprocess.TimeoutExpired as e:
        return -999, "", True


def pj(text):
    i = text.find("{")
    if i < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(text[i:])[0]
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", required=True)
    ap.add_argument("--config", default="_b04_boards.json")
    ap.add_argument("--out-dir", default="../route_b04")
    ap.add_argument("--window", default="e66e2a9d-73bb-47ec-9969-52e82c54d784")
    ap.add_argument("--limit", type=int, default=8)
    ap.add_argument("--budget", type=int, default=120)
    a = ap.parse_args()
    cfgpath = a.config if os.path.isabs(a.config) else os.path.join(HERE, a.config)
    doc = json.load(open(cfgpath, encoding="utf-8"))[a.board]["doc"]
    outdir = a.out_dir if os.path.isabs(a.out_dir) else os.path.join(HERE, a.out_dir)
    os.makedirs(outdir, exist_ok=True)
    b = a.board
    base = ["--window", a.window, "--doc", doc]
    logp = os.path.join(outdir, "%s_remediate_progress.jsonl" % b)

    def drc():
        for attempt in range(3):
            rc, out, to = run(["easyeda", "pcb", "drc", "--json", "--timeout", "120"] + base, 220)
            d = pj(out)
            if isinstance(d, dict) and isinstance(d.get("counts"), dict) and d.get("violations"):
                return d
            time.sleep(20)
            run(["easyeda", "pcb", "layers"] + base, 90)
            time.sleep(5)
        return None

    def save_reload():
        run(["easyeda", "pcb", "save"] + base, 120)
        run(["easyeda", "doc", "reload"] + base, 180)

    def route(net, layers, budget):
        cmd = ["easyeda", "pcb", "autoroute", "--timeout", "%ds" % budget,
               "--optimize", "completion", "--layers", layers, "--net", net]
        for pn in POWER:
            cmd += ["--ignore-net", pn]
        return run(cmd + base, budget + 60)

    d = drc()
    if not d:
        raise SystemExit("initial DRC unreadable")
    un = Counter(v.get("net") for v in d.get("violations", [])
                 if v.get("rule") == "Connection Error"
                 and v.get("net") and v.get("net") not in POWER_SET)
    print("REMEDIATE entry: nets=%d pts=%d clearance=%s" %
          (len(un), sum(un.values()), d.get("counts", {}).get("Clearance Error", 0)), flush=True)
    if d.get("counts", {}).get("Clearance Error", 0) != 0:
        raise SystemExit("entry clearance != 0")
    tried = 0
    for net, pts in sorted(un.items(), key=lambda x: -x[1]):
        if tried >= a.limit:
            break
        t0 = time.time()
        tried += 1
        rc, out, to = route(net, "1,2", a.budget)
        save_reload()
        d2 = drc()
        if not d2:
            print("  %s DRC unreadable after 2-layer route — skip" % net, flush=True)
            continue
        clr = d2.get("counts", {}).get("Clearance Error", 0)
        left = Counter(v.get("net") for v in d2.get("violations", [])
                       if v.get("rule") == "Connection Error" and v.get("net") == net).get(net, 0)
        status = "ok"
        if clr > 0:
            # repair: rip up and retry on inner layers only
            run(["easyeda", "pcb", "rip-up", "--net", net] + base, 180)
            rc2, out2, to2 = route(net, "15,16,17,18", max(120, a.budget))
            save_reload()
            d3 = drc()
            clr3 = (d3 or {}).get("counts", {}).get("Clearance Error", 0)
            left3 = Counter(v.get("net") for v in (d3 or {}).get("violations", [])
                            if v.get("rule") == "Connection Error" and v.get("net") == net).get(net, 0)
            status = "inner_fix"
            clr, left = clr3, left3
            if clr3 > 0:
                run(["easyeda", "pcb", "rip-up", "--net", net] + base, 180)
                save_reload()
                d4 = drc()
                clr = (d4 or {}).get("counts", {}).get("Clearance Error", 0)
                left = pts
                status = "reverted"
        entry = {"board": b, "net": net, "pts_before": pts, "pts_after": left,
                 "clearance": clr, "status": status, "secs": round(time.time() - t0, 1),
                 "rc": rc, "timeout": to}
        with open(logp, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        print("  %s: %d->%d pts clr=%s status=%s %.1fs" %
              (net, pts, left, clr, status, entry["secs"]), flush=True)
        if clr != 0:
            raise SystemExit("clearance unresolved; stopped")
    print("REMEDIATE chunk done tried=%d" % tried, flush=True)


if __name__ == "__main__":
    main()
