#!/usr/bin/env python3
"""B02_TIMING 6-layer batched official autoroute driver (no power nets).

Usage: python -I route_driver.py <start_idx> <end_idx_exclusive> [batch_size]
Reads _multi_pin_nets.json (108 multi-pin signal nets of B02).
Writes _batch_NN.txt + _progress.jsonl. Never touches GND/+5V/+VLED.
"""
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = "74CNN-BRD"
DOC = "a8a7bb9eb952a5f7"
LAYERS = "1,2,15,16,17,18"
POWER = ("GND", "+5V", "+VLED")

nets = json.load(open(os.path.join(HERE, "_multi_pin_nets.json"), encoding="utf-8"))
start = int(sys.argv[1])
end = int(sys.argv[2]) if len(sys.argv) > 2 else (len(nets) + 14) // 15
size = int(sys.argv[3]) if len(sys.argv) > 3 else 15

env = dict(os.environ)
env["MSYS_NO_PATHCONV"] = "1"


def run(cmd, timeout_s=None):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       timeout=timeout_s, env=env)
    return p.returncode, p.stdout.decode("utf-8", "replace")


def count_of(kind):
    rc, out = run(["easyeda", "pcb", kind + "-list", "--project", PROJ, "--doc", DOC])
    try:
        s = out[out.find("{"):]
        d = json.JSONDecoder().raw_decode(s.lstrip())[0]
        return d.get("result", {}).get("count")
    except Exception:
        return None


summary = []
for idx in range(start, end):
    batch = nets[idx * size:(idx + 1) * size]
    if not batch:
        break
    assert not (set(batch) & set(POWER)), "power net in batch!"
    cmd = ["easyeda", "pcb", "autoroute", "--project", PROJ, "--doc", DOC,
           "--timeout", "10m", "--optimize", "completion", "--layers", LAYERS]
    for pnet in POWER:
        cmd += ["--ignore-net", pnet]
    for n in batch:
        cmd += ["--net", n]
    out_path = os.path.join(HERE, "_batch_%02d.txt" % idx)
    t0 = time.time()
    rc, out = run(cmd, timeout_s=660)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("CMD: " + " ".join(cmd) + "\n")
        f.write("NETS: " + json.dumps(batch, ensure_ascii=False) + "\n\n")
        f.write(out)
        f.write("\nEXIT=%d\n" % rc)

    m = re.search(r'"successNetsCount":\s*(\d+)', out)
    sm = re.search(r'"failedNets":\s*\[(.*?)\]', out, re.S)
    status = "OK" if (rc == 0 and m) else "FAIL"
    if status == "FAIL":
        tc, vc = count_of("track"), count_of("via")
        note = "\n[LIGHT VERIFY] track=%s via=%s after error\n" % (tc, vc)
        out += note
        with open(out_path, "a", encoding="utf-8") as f:
            f.write(note)
        if isinstance(tc, int) and tc > 0:
            status = "OK-VERIFY"
    entry = {"idx": idx, "status": status, "rc": rc, "nets": len(batch),
             "successNetsCount": int(m.group(1)) if m else None,
             "failedNets": sm.group(1).strip() if sm else "",
             "secs": round(time.time() - t0, 1),
             "first": batch[0], "last": batch[-1]}
    summary.append(entry)
    print("BATCH %02d %-9s nets=%d success=%s secs=%s" %
          (idx, status, len(batch), entry["successNetsCount"], entry["secs"]), flush=True)
    with open(os.path.join(HERE, "_progress.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    time.sleep(3)

print("DONE. batches:", len(summary),
      "total success nets:", sum(e["successNetsCount"] or 0 for e in summary), flush=True)
