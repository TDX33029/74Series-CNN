#!/usr/bin/env python3
"""B09-6_FC2: 6-layer batched official autoroute (6 nets/batch) with per-batch gates.

Usage: python -I _b09_route_driver.py <start_batch> <end_batch_exclusive> [deadline_minutes]
Each batch: autoroute -> save -> doc reload -> native DRC -> Clearance gate.
No shell involved: net names beginning with '/' are passed literally (MSYS_NO_PATHCONV=1).
"""
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
WINDOW = "df24e3d9-5469-4660-b86a-87d218947270"  # re-acquired after EDA recovery at batch 13
PROJ = "74CNN-BRD"
DOC = "dc4f2f8110611757"
LAYERS = "1,2,15,16,17,18"
LOGDIR = os.path.join(HERE, "logs")
os.makedirs(LOGDIR, exist_ok=True)

ENV = os.environ.copy()
ENV["MSYS_NO_PATHCONV"] = "1"

PWR = {"GND", "+5V", "+VLED"}


def is_pwr(n):
    return any(x == n or n.endswith("/" + x) for x in PWR)


def run(cmd, timeout=None):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       timeout=timeout, env=ENV)
    return p.returncode, p.stdout.decode("utf-8", "replace")


def eda(args, timeout=None):
    return run(["easyeda"] + args + ["--project", PROJ, "--doc", DOC, "--window", WINDOW], timeout)


def parse_json(out):
    i = out.find("{")
    if i < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(out[i:])[0]
    except Exception:
        return None


def write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def drc_gate(tag, timeout_s=240):
    rc, out = eda(["pcb", "drc", "--json", "--timeout", str(timeout_s)], timeout=timeout_s + 40)
    p = os.path.join(LOGDIR, tag + "_drc.json")
    write(p, out)
    d = parse_json(out)
    # A dispatch failure / missing violations must never be mistaken for zero violations.
    if not d or "violations" not in d or d.get("ok") is False:
        return -1, -1, -1, {"DRC_UNREADABLE": out[:400]}
    counts = d.get("counts", {})
    clr = counts.get("Clearance Error", 0)
    sig = pwr = 0
    for v in d["violations"]:
        n = v.get("net")
        if n is None:
            continue
        if is_pwr(n):
            pwr += 1
        else:
            sig += 1
    return clr, sig, pwr, counts


data = json.load(open(os.path.join(HERE, "B09-6_FC2_signal_nets.json"), encoding="utf-8"))
nets = data["nets"]
start = int(sys.argv[1])
end = int(sys.argv[2]) if len(sys.argv) > 2 else (len(nets) + 5) // 6
deadline = time.time() + (float(sys.argv[3]) if len(sys.argv) > 3 else 70.0) * 60

print("START batches %d..%d of %d, nets=%d, deadline=%.1f min" %
      (start, end, (len(nets) + 5) // 6, len(nets), (deadline - time.time()) / 60), flush=True)

for idx in range(start, end):
    if time.time() >= deadline:
        print("TIME CAP reached before batch %02d" % idx, flush=True)
        break
    batch = nets[idx * 6:(idx + 1) * 6]
    if not batch:
        break
    cmd = ["easyeda", "pcb", "autoroute", "--project", PROJ, "--doc", DOC, "--window", WINDOW,
           "--timeout", "10m", "--optimize", "completion", "--layers", LAYERS]
    for n in batch:
        cmd += ["--net", n]
    for pwr in ("GND", "+5V", "+VLED"):
        cmd += ["--ignore-net", pwr]
    tag = "batch_%02d" % idx
    t0 = time.time()
    timed_out = False
    try:
        rc, out = run(cmd, timeout=660)
    except subprocess.TimeoutExpired as e:
        timed_out = True
        rc, out = -9, (e.stdout or b"").decode("utf-8", "replace") + "\n[SUBPROCESS TIMEOUT 660s]"
    write(os.path.join(LOGDIR, tag + ".txt"),
          "CMD: " + json.dumps(cmd, ensure_ascii=False) + "\nNETS: " + json.dumps(batch, ensure_ascii=False) +
          "\nEXIT=%d TIMED_OUT=%s\n\n" % (rc, timed_out) + out)
    secs = round(time.time() - t0, 1)

    # gate: save -> reload -> DRC
    _, save_out = eda(["pcb", "save"], timeout=90)
    _, reload_out = run(["easyeda", "doc", "reload", DOC, "--project", PROJ, "--window", WINDOW], timeout=120)
    clr, sig, pwr, counts = drc_gate(tag)

    ok = '"saved": true' in save_out or '"saved":true' in save_out
    reloaded = "reloaded" in reload_out
    entry = {"idx": idx, "nets": batch, "rc": rc, "timed_out": timed_out,
             "secs": secs, "saved": ok, "reloaded": reloaded,
             "clearance": clr, "sig_unconn": sig, "pwr_unconn": pwr,
             "counts": counts, "drc": os.path.join(LOGDIR, tag + "_drc.json")}
    with open(os.path.join(HERE, "_route_progress.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    print("BATCH %02d rc=%s to=%s secs=%s saved=%s reload=%s CLR=%s sig=%s pwr=%s" %
          (idx, rc, timed_out, secs, ok, reloaded, clr, sig, pwr), flush=True)

    if clr != 0:
        print("!!! CLEARANCE=%s after batch %02d -- STOP for manual repair" % (clr, idx), flush=True)
        break

print("DRIVER DONE at %s" % time.strftime("%H:%M:%S"), flush=True)
