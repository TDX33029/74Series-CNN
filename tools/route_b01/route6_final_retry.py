#!/usr/bin/env python3
"""One final single-net retry pass for the remaining unrouted nets."""
import json
import os
import re
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ, DOC = "74CNN-BRD", "564310954c577de3"
LAYERS = "1,2,15,16,17,18"
progress = [json.loads(l) for l in open(os.path.join(HERE, "_route6_retry_progress.jsonl"), encoding="utf-8")]
remaining = [p["net"] for p in progress if not p["ok"]]
print("REMAINING:", len(remaining), remaining, flush=True)
ok = []
for i, n in enumerate(remaining):
    cmd = ["easyeda", "pcb", "autoroute", "--project", PROJ, "--doc", DOC,
           "--timeout", "10m", "--optimize", "completion", "--layers", LAYERS,
           "--ignore-net", "GND", "--ignore-net", "+5V", "--ignore-net", "+VLED",
           "--net", n]
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=660)
    out = p.stdout.decode("utf-8", "replace")
    with open(os.path.join(HERE, "_route6_final_retry_%02d.txt" % i), "w", encoding="utf-8") as f:
        f.write("NET: %s\n\n" % n + out + "\nEXIT=%d\n" % p.returncode)
    m = re.search(r'"successNetsCount":\s*(\d+)', out)
    good = (p.returncode == 0 and m and int(m.group(1)) >= 1)
    print("  %02d %-45s %s" % (i, n, "OK" if good else "FAIL"), flush=True)
    if good:
        ok.append(n)
    time.sleep(3)
print("FINAL RETRY ROUTED:", len(ok), "/", len(remaining), flush=True)
