#!/usr/bin/env python3
"""Run one batched official autoroute call on B01, writing raw output to a file.

Usage: python -I route_batch.py <batch_index> <batch_size>
Reads tools/route_b01/_routable_nets.json; writes _route_batch_<idx>.txt.
"""
import json
import subprocess
import sys
import os

HERE = os.path.dirname(os.path.abspath(__file__))
idx = int(sys.argv[1])
size = int(sys.argv[2]) if len(sys.argv) > 2 else 20
nets = json.load(open(os.path.join(HERE, "_routable_nets.json"), encoding="utf-8"))
batch = nets[idx * size:(idx + 1) * size]
if not batch:
    print("EMPTY_BATCH")
    sys.exit(0)

cmd = ["easyeda", "pcb", "autoroute",
       "--project", "74CNN-BRD", "--doc", "564310954c577de3",
       "--timeout", "15m", "--optimize", "completion",
       "--ignore-net", "GND", "--ignore-net", "+5V", "--ignore-net", "+VLED"]
for n in batch:
    cmd += ["--net", n]

out_path = os.path.join(HERE, "_route_batch_%s.txt" % idx)
print("BATCH", idx, "nets", len(batch), "first", batch[0], "last", batch[-1], flush=True)
with open(out_path, "w", encoding="utf-8") as f:
    f.write("CMD: " + " ".join(repr(a) if (" " in a or "$" in a or "/" in a) else a for a in cmd) + "\n")
    f.write("NETS: " + json.dumps(batch, ensure_ascii=False) + "\n")
    f.flush()
    p = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT)
    f.write("\nEXIT=%d\n" % p.returncode)
print("DONE batch", idx, "exit", p.returncode, "out", out_path, flush=True)
