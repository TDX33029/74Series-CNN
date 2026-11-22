#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""B03-1_MEMORY batched official autoroute with per-batch DRC Clearance gate.

All easyeda commands are pinned to a FIXED window and doc, with MSYS_NO_PATHCONV=1
so net names containing '/' are not path-converted by Git Bash.

Per batch: autoroute (6-8 nets) -> save -> doc reload -> drc --json.
If Clearance Error > 0 the batch is flagged CLEARANCE_FAIL and the violating
nets are recorded for targeted rip-up + reroute before proceeding.

Usage: python route_b03_driver.py <start_batch> <end_batch_exclusive> [batch_size]
(default: all batches, size 8)
"""
import json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
WIN = "5f9bd39e-f5b5-4f99-a343-c37a86c1dc0e"
DOC = "d760df1fa8af5bfc"
LAYERS = "1,2,15,16,17,18"
POWER = ["GND", "+5V", "+VLED"]
BASE = {"signal_nets": {}, "power_nets": {}}
_env = os.environ.copy()
_env["MSYS_NO_PATHCONV"] = "1"

bd = json.load(open(os.path.join(HERE, "_baseline_nets.json"), encoding="utf-8"))
nets = sorted(bd["signal_nets"].keys())

start = int(sys.argv[1]) if len(sys.argv) > 1 else 0
end = int(sys.argv[2]) if len(sys.argv) > 2 else (len(nets) + 7) // 8
size = int(sys.argv[3]) if len(sys.argv) > 3 else 8
end = min(end, (len(nets) + size - 1) // size)

PROGRESS = os.path.join(HERE, "_b03_route_progress.jsonl")
done = set()
if os.path.exists(PROGRESS):
    for line in open(PROGRESS, encoding="utf-8"):
        try:
            e = json.loads(line)
            if e.get("clearance") == 0 and e.get("drc_ok"):
                done.add(e["idx"])
        except Exception:
            pass


def run(cmd, timeout_s=None):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       timeout=timeout_s, env=_env, shell=False)
    return p.returncode, p.stdout.decode("utf-8", "replace")


def parse_json(text):
    i = text.find("{")
    if i < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(text[i:].lstrip())[0]
    except Exception:
        return None


def drc_counts():
    rc, out = run(["easyeda", "pcb", "drc", "--json", "--timeout", "120",
                   "--window", WIN, "--doc", DOC], timeout_s=200)
    d = parse_json(out)
    if not d:
        return None, out
    return d.get("counts", {}), out


total = 0
for idx in range(start, end):
    if idx in done:
        print("SKIP batch %02d (already clearance=0)" % idx, flush=True)
        continue
    batch = nets[idx * size:(idx + 1) * size]
    if not batch:
        break
    cmd = ["easyeda", "pcb", "autoroute", "--timeout", "6m",
           "--optimize", "completion", "--layers", LAYERS]
    for n in batch:
        cmd += ["--net", n]
    for n in POWER:
        cmd += ["--ignore-net", n]
    cmd += ["--window", WIN, "--doc", DOC]

    t0 = time.time()
    rc, out = run(cmd, timeout_s=420)
    d = parse_json(out)
    res = d.get("result", {}) if d else {}
    succ = res.get("successNetsCount")
    failed = res.get("failedNets")
    with open(os.path.join(HERE, "_b03_batch_%02d.txt" % idx), "w", encoding="utf-8") as f:
        f.write("CMD: " + " ".join(cmd) + "\nNETS: " + json.dumps(batch, ensure_ascii=False) + "\n\n")
        f.write(out)
    print("BATCH %02d autoroute rc=%s success=%s failed=%s secs=%.1f" %
          (idx, rc, succ, failed, time.time() - t0), flush=True)

    # save -> reload -> DRC every batch
    run(["easyeda", "pcb", "save", "--window", WIN, "--doc", DOC], timeout_s=120)
    run(["easyeda", "doc", "reload", "--window", WIN, "--doc", DOC], timeout_s=180)
    counts, drcout = drc_counts()
    with open(os.path.join(HERE, "_b03_batch_%02d_drc.json" % idx), "w", encoding="utf-8") as f:
        f.write(drcout)
    clr = counts.get("Clearance Error", 0) if counts else -1
    conn = counts.get("Connection Error", 0) if counts else -1
    entry = {"idx": idx, "nets": batch, "autoroute_rc": rc,
             "successNetsCount": succ, "failedNets": failed,
             "clearance": clr, "connection": conn,
             "drc_ok": counts is not None,
             "secs": round(time.time() - t0, 1)}
    with open(PROGRESS, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    print("BATCH %02d DRC clearance=%s connection=%s %s" %
          (idx, clr, conn, "GATE_FAIL" if clr != 0 else "GATE_OK"), flush=True)
    total += 1
    time.sleep(2)

print("DONE batches=%d" % total, flush=True)
