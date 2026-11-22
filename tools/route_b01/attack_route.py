#!/usr/bin/env python3
"""Batched official autoroute for B01 attack experiments.

Usage: python -I attack_route.py <netlist_file> <batch_index> <batch_size> <tag> [layers_csv]

Writes tools/route_b01/_attack_<tag>_batch_<idx>.txt
"""
import json
import subprocess
import sys
import os
import time

HERE = os.path.dirname(os.path.abspath(__file__))
netfile, idx_s, size_s, tag = sys.argv[1:5]
layers = sys.argv[5] if len(sys.argv) > 5 else ""
idx = int(idx_s)
size = int(size_s)
nets = json.load(open(os.path.join(HERE, netfile), encoding="utf-8"))
batch = nets[idx * size:(idx + 1) * size]
if not batch:
    print("EMPTY_BATCH")
    sys.exit(0)

cmd = ["easyeda", "pcb", "autoroute",
       "--project", "74CNN-BRD", "--doc", "564310954c577de3",
       "--timeout", "15m", "--optimize", "completion",
       "--ignore-net", "GND", "--ignore-net", "+5V", "--ignore-net", "+VLED"]
if layers:
    cmd += ["--layers", layers]
for n in batch:
    cmd += ["--net", n]

out_path = os.path.join(HERE, "_attack_%s_batch_%s.txt" % (tag, idx))
print("BATCH", tag, idx, "nets", len(batch), "first", batch[0], "last", batch[-1], flush=True)
with open(out_path, "w", encoding="utf-8") as f:
    f.write("CMD: " + " ".join(cmd) + "\n")
    f.write("LAYERS: %s\n" % layers)
    f.write("NETS: " + json.dumps(batch, ensure_ascii=False) + "\n")
    f.flush()
    p = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT)
    f.write("\nEXIT=%d\n" % p.returncode)
print("DONE batch", tag, idx, "exit", p.returncode, "out", out_path, flush=True)
