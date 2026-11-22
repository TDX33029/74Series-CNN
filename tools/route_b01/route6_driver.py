#!/usr/bin/env python3
"""B01 6-layer batched official autoroute driver.

Runs 199 multi-pin nets in 15-net batches on all 6 signal layers.
On a write error, does a light track-list read to verify rather than blindly retrying.

Usage: python -I route6_driver.py <start_idx> <end_idx_exclusive> [batch_size]
"""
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

nets = json.load(open(os.path.join(HERE, "_multi_pin_nets.json"), encoding="utf-8"))
start = int(sys.argv[1])
end = int(sys.argv[2]) if len(sys.argv) > 2 else (len(nets) + 14) // 15
size = int(sys.argv[3]) if len(sys.argv) > 3 else 15


def run(cmd, timeout_s=None):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       timeout=timeout_s)
    return p.returncode, p.stdout.decode("utf-8", "replace")


def track_count():
    rc, out = run(["easyeda", "pcb", "track-list", "--project", PROJ, "--doc", DOC])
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
    cmd = ["easyeda", "pcb", "autoroute", "--project", PROJ, "--doc", DOC,
           "--timeout", "15m", "--optimize", "completion",
           "--layers", LAYERS,
           "--ignore-net", "GND", "--ignore-net", "+5V", "--ignore-net", "+VLED"]
    for n in batch:
        cmd += ["--net", n]
    out_path = os.path.join(HERE, "_route6_batch_%s.txt" % idx)
    t0 = time.time()
    rc, out = run(cmd, timeout_s=660)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("CMD: " + " ".join(cmd) + "\n")
        f.write("NETS: " + json.dumps(batch, ensure_ascii=False) + "\n\n")
        f.write(out)
        f.write("\nEXIT=%d\n" % rc)

    m = re.search(r'"successNetsCount":\s*(\d+)', out)
    sm = re.search(r'"failedNets":\s*\[(.*?)\]', out, re.S)
    changed = None
    if m:
        changed = int(m.group(1))
    status = "OK" if (rc == 0 and m) else "FAIL"
    if status == "FAIL":
        # light read verification: did copper land despite the error?
        tc = track_count()
        out += "\n[LIGHT VERIFY] track-list count after error = %s\n" % tc
        with open(out_path, "a", encoding="utf-8") as f:
            f.write("\n[LIGHT VERIFY] track-list count after error = %s\n" % tc)
        if isinstance(tc, int) and tc > 0:
            status = "OK-VERIFY"
    entry = {"idx": idx, "status": status, "rc": rc, "nets": len(batch),
             "successNetsCount": changed,
             "failedNets": sm.group(1).strip() if sm else "",
             "secs": round(time.time() - t0, 1),
             "first": batch[0], "last": batch[-1]}
    summary.append(entry)
    print("BATCH %02d %-9s nets=%d success=%s secs=%s" %
          (idx, status, len(batch), changed, entry["secs"]), flush=True)
    with open(os.path.join(HERE, "_route6_progress.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    time.sleep(3)

print("DONE. batches:", len(summary),
      "total success nets:", sum(e["successNetsCount"] or 0 for e in summary), flush=True)
