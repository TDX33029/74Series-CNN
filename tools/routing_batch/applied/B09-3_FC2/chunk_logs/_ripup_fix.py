#!/usr/bin/env python3
"""Rip up all 140 plan_fixed.json nets on B09-3_FC2 via subprocess argv lists.

Batches of at most 12 nets keep the command line short. Uses the current live
window UUID provided on the command line (the reload churned the original W).
"""
import json
import os
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = r"D:\Document\tempPrj\74Series-CNN"
DOC = "4236c1ccc276d795"
PLAN = os.path.join(ROOT, "tools", "routing_batch", "plans", "B09-3_FC2", "plan_fixed.json")
LOGDIR = os.path.join(ROOT, "tools", "routing_batch", "applied", "B09-3_FC2", "chunk_logs")
BATCH = 12

if len(sys.argv) != 3:
    raise SystemExit("usage: _ripup_fix.py <window-uuid> <out-result.json>")
WINDOW = sys.argv[1]
OUT = sys.argv[2]

plan = json.load(open(PLAN, encoding="utf-8"))
nets = [e["net"] for e in plan]
assert len(nets) == 140 and len(set(nets)) == 140

results = []
for start in range(0, len(nets), BATCH):
    group = nets[start:start + BATCH]
    cmd = ["easyeda", "pcb", "rip-up"]
    for net in group:
        cmd += ["--net", net]
    cmd += ["--project", "74CNN-BRD", "--doc", DOC, "--window", WINDOW]
    print("BATCH %d-%d argv=%s" % (start + 1, start + len(group), json.dumps(cmd, ensure_ascii=False)[:400]), flush=True)
    try:
        p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=600)
        rc, so, se = p.returncode, p.stdout or "", p.stderr or ""
    except subprocess.TimeoutExpired as ex:
        rc = 124
        so = (ex.stdout or b"").decode("utf-8", "replace") if isinstance(ex.stdout, bytes) else (ex.stdout or "")
        se = (ex.stderr or b"").decode("utf-8", "replace") if isinstance(ex.stderr, bytes) else (ex.stderr or "")
    ok = rc == 0 and '"ok":true' in so.replace(" ", "")
    print("  exit=%d ok=%s stdout=%s stderr=%s" % (rc, ok, so[:500].replace("\n", " "), se[:300].replace("\n", " ")), flush=True)
    results.append({"start": start + 1, "count": len(group), "nets": group,
                    "exit": rc, "ok": ok, "stdout": so, "stderr": se})
    if not ok:
        break

with open(OUT, "w", encoding="utf-8") as f:
    json.dump({"window": WINDOW, "doc": DOC, "net_count": len(nets),
               "batches": results, "all_ok": len(results) == 12 and all(r["ok"] for r in results)},
              f, ensure_ascii=False, indent=2)
print("ALL_OK=%s batches_done=%d" % (len(results) == 12 and all(r["ok"] for r in results), len(results)), flush=True)
