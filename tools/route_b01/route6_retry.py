#!/usr/bin/env python3
"""Retry failed 6-layer nets in small sub-batches; fall back to single nets."""
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = "74CNN-BRD"
DOC = "564310954c577de3"
LAYERS = "1,2,15,16,17,18"

failed_idx = [6, 7, 8, 11]
size = 15
nets = json.load(open(os.path.join(HERE, "_multi_pin_nets.json"), encoding="utf-8"))
retry_nets = []
for i in failed_idx:
    retry_nets += nets[i * size:(i + 1) * size]
json.dump(retry_nets, open(os.path.join(HERE, "_route6_failed_nets.json"), "w",
                           encoding="utf-8"), ensure_ascii=False, indent=2)
print("RETRY NETS:", len(retry_nets), flush=True)


def autoroute(batch, tag):
    cmd = ["easyeda", "pcb", "autoroute", "--project", PROJ, "--doc", DOC,
           "--timeout", "10m", "--optimize", "completion", "--layers", LAYERS,
           "--ignore-net", "GND", "--ignore-net", "+5V", "--ignore-net", "+VLED"]
    for n in batch:
        cmd += ["--net", n]
    t0 = time.time()
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=660)
    out = p.stdout.decode("utf-8", "replace")
    rc = p.returncode
    with open(os.path.join(HERE, "_route6_retry_%s.txt" % tag), "w", encoding="utf-8") as f:
        f.write("CMD: " + " ".join(cmd) + "\n\n" + out + "\nEXIT=%d\n" % rc)
    m = re.search(r'"successNetsCount":\s*(\d+)', out)
    return rc, (int(m.group(1)) if m else 0), round(time.time() - t0, 1)


results = []
bs = 3
for i in range(0, len(retry_nets), bs):
    batch = retry_nets[i:i + bs]
    rc, n, secs = autoroute(batch, "b%03d" % i)
    print("retry batch %03d (%d nets): rc=%d success=%d secs=%s" % (i, len(batch), rc, n, secs), flush=True)
    if rc == 0 and n == len(batch):
        results += [(x, True) for x in batch]
    else:
        # fall back to single nets
        for j, x in enumerate(batch):
            rc1, n1, s1 = autoroute([x], "s%03d_%d" % (i, j))
            ok = (rc1 == 0 and n1 == 1)
            print("  single %03d_%d %s: rc=%d success=%d secs=%s" % (i, j, x, rc1, n1, s1), flush=True)
            results.append((x, ok))
            time.sleep(2)
    with open(os.path.join(HERE, "_route6_retry_progress.jsonl"), "a", encoding="utf-8") as f:
        for x, ok in results[len(results) - len(batch):]:
            f.write(json.dumps({"net": x, "ok": ok}, ensure_ascii=False) + "\n")
    time.sleep(3)

print("RETRY DONE: routed %d / %d" % (sum(1 for _, ok in results if ok), len(retry_nets)), flush=True)
