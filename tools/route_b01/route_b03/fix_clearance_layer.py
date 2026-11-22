#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Repair a post-autoroute Clearance violation by rerouting the offending net
with the conflicting inner layer excluded. Repeat until Clearance=0.

Usage: python fix_clearance_layer.py --board B03-3_MEMORY [--budget 150]
"""
import argparse
import json
import os
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = HERE
BOARDS = json.load(open(os.path.join(HERE, "_b03_remaining_boards.json"), encoding="utf-8"))
POWER = ["GND", "+5V", "+VLED"]
LAYER_IDS = {"Top": 1, "Bottom": 2, "Inner1": 15, "Inner2": 16, "Inner3": 17, "Inner4": 18}
ALL = [1, 2, 15, 16, 17, 18]
_env = os.environ.copy()
_env["MSYS_NO_PATHCONV"] = "1"


def run(cmd, t=300):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       timeout=t, env=_env, shell=False)
    return p.returncode, p.stdout.decode("utf-8", "replace")


def pj(text):
    i = text.find("{")
    if i < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(text[i:])[0]
    except Exception:
        return None


def main():
    global OUT_DIR, BOARDS
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", required=True)
    ap.add_argument("--window", default="f98b42c9-6c8c-4bbe-82cf-6518b7e5bcbb")
    ap.add_argument("--budget", type=int, default=150)
    ap.add_argument("--config", default="_b03_remaining_boards.json")
    ap.add_argument("--out-dir", default=None)
    a = ap.parse_args()
    BOARDS = json.load(open(a.config if os.path.isabs(a.config) else os.path.join(HERE, a.config),
                            encoding="utf-8"))
    if a.out_dir:
        OUT_DIR = a.out_dir if os.path.isabs(a.out_dir) else os.path.join(HERE, a.out_dir)
    os.makedirs(OUT_DIR, exist_ok=True)
    b = a.board
    doc = BOARDS[b]["doc"]
    w = a.window
    base = ["--window", w, "--doc", doc]

    for attempt in range(1, 5):
        bad = {}
        rc, out = run(["easyeda", "pcb", "drc", "--json", "--timeout", "120"] + base, 220)
        d = pj(out)
        if not d:
            print("DRC unreadable — pause and light read", flush=True)
            time.sleep(20)
            run(["easyeda", "pcb", "layers"] + base, 90)
            time.sleep(5)
            rc, out = run(["easyeda", "pcb", "drc", "--json", "--timeout", "120"] + base, 220)
            d = pj(out)
        if not d:
            raise SystemExit("DRC still unreadable")
        clr = d.get("counts", {}).get("Clearance Error", 0)
        print("attempt %d clearance=%s" % (attempt, clr), flush=True)
        if clr == 0:
            # drop stale "solved" retry records for nets touched by the repair,
            # so a later retry chunk can revisit any net that regressed
            prog = os.path.join(OUT_DIR, "%s_retry_progress.jsonl" % b)
            if os.path.exists(prog):
                keep = []
                for line in open(prog, encoding="utf-8"):
                    try:
                        e = json.loads(line)
                    except Exception:
                        keep.append(line)
                        continue
                    if e.get("net") in bad and e.get("pts_after") == 0:
                        continue
                    keep.append(line)
                open(prog, "w", encoding="utf-8").writelines(keep)
            print("CLEARANCE_FIXED", flush=True)
            return
        for v in d.get("violations", []):
            if "clearance" in str(v.get("rule", "")).lower():
                net = v.get("net")
                lay = LAYER_IDS.get(str(v.get("layer", "")).split()[0])
                if net and net not in POWER:
                    bad.setdefault(net, set()).add(lay)
        print("offending nets:", {k: sorted(x) for k, x in bad.items()}, flush=True)
        if not bad:
            raise SystemExit("clearance violations but no signal net identified")
        for net, lays in bad.items():
            run(["easyeda", "pcb", "rip-up", "--net", net] + base, 180)
            excluded = {x for x in lays if x}
            # exclude the conflicting layer plus one extra on later attempts
            if attempt >= 2:
                extra = [x for x in ALL if x not in excluded and x not in (1, 2)]
                if extra:
                    excluded.add(extra[(attempt - 2) % len(extra)])
            use = [x for x in ALL if x not in excluded]
            cmd = ["easyeda", "pcb", "autoroute", "--timeout", "%ds" % a.budget,
                   "--optimize", "completion", "--layers", ",".join(str(x) for x in use),
                   "--net", net]
            for pn in POWER:
                cmd += ["--ignore-net", pn]
            cmd += base
            run(cmd, a.budget + 60)
        run(["easyeda", "pcb", "save"] + base, 120)
        run(["easyeda", "doc", "reload"] + base, 180)
        time.sleep(3)
    raise SystemExit("CLEARANCE STILL BAD after 4 attempts — escalate")


if __name__ == "__main__":
    main()
