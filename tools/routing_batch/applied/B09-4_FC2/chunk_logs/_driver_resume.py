#!/usr/bin/env python3
"""Resume driver: chunk 03 split (per-net) then chunks 04..28, serial."""
import json
import os
import subprocess
import datetime
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = r"D:\Document\tempPrj\74Series-CNN"
LOGDIR = os.path.join(ROOT, "tools", "routing_batch", "applied", "B09-4_FC2", "chunk_logs")
PLANRUN = os.path.join(LOGDIR, "_run_plan.sh")
CHUNKRUN = os.path.join(LOGDIR, "_run_chunk.sh")
PROGRESS = os.path.join(LOGDIR, "progress.jsonl")
MANIFEST = os.path.join(ROOT, "tools", "routing_batch", "plans", "B09-4_FC2", "chunks", "manifest.json")
BASH = r"C:\Program Files\Git\usr\bin\bash.exe"
WINDOW = sys.argv[1] if len(sys.argv) > 1 else "6d4695d1-2d1f-4c3f-98b4-203ed6952924"

manifest = json.load(open(MANIFEST, encoding="utf-8"))
netcounts = [len(c["nets"]) for c in manifest]


def log(line):
    with open(PROGRESS, "a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")
    print(json.dumps(line, ensure_ascii=False), flush=True)


def cum_nets():
    cum = 0
    if os.path.exists(PROGRESS):
        for ln in open(PROGRESS, encoding="utf-8"):
            try:
                o = json.loads(ln)
                if o.get("result") == "PASS" and isinstance(o.get("cumulative_nets"), int):
                    cum = o.get("cumulative_nets", cum)
            except Exception:
                pass
    return cum


def run_one(label, plan_path, nets, extra_args=None, chunk_id=None):
    print("===== RESUME %s %s =====" % (label, datetime.datetime.now().isoformat(timespec="seconds")), flush=True)
    args = [BASH, PLANRUN, label, plan_path, WINDOW] if extra_args is None else [BASH, CHUNKRUN, label, WINDOW]
    try:
        p = subprocess.run(args, cwd=ROOT, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=1800)
        rc, out = p.returncode, (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired:
        rc, out = 124, "DRIVER TIMEOUT 1800s"
    drv = os.path.join(LOGDIR, "%s_driver.log" % label)
    with open(drv, "w", encoding="utf-8") as f:
        f.write(out)
    apply_result = {}
    try:
        s = open(os.path.join(LOGDIR, "%s_apply.log" % label), encoding="utf-8").read()
        apply_result = json.JSONDecoder().raw_decode(s[s.index("{"):])[0]
    except Exception as e:
        apply_result = {"parse_error": str(e)}
    ok = (rc == 0 and apply_result.get("ok") is True and apply_result.get("reconciled") is True)
    cum = cum_nets() + (nets if ok else 0)
    line = {
        "ts": datetime.datetime.now().isoformat(timespec="seconds"), "chunk": label,
        "nets": nets, "cumulative_nets": cum, "window": WINDOW,
        "result": "PASS" if ok else "FAIL", "exit": rc,
        "apply_ok": apply_result.get("ok"), "reconciled": apply_result.get("reconciled"),
        "linesCreated": apply_result.get("linesCreated"), "viasCreated": apply_result.get("viasCreated"),
        "mismatches": len(apply_result.get("mismatches", [])),
        "anomaly": None if ok else "apply gate failed; see %s_apply.log" % label,
    }
    log(line)
    print(out, flush=True)
    if not ok:
        print("STOP: %s failed; no save for this plan. Driver halted." % label, flush=True)
        sys.exit(20)
    return True


# chunk 03 split: two per-net plans (overrides original chunk_03 FAIL record)
for k in (1, 2):
    label = "chunk_03_split_%02d" % k
    run_one(label, os.path.join(LOGDIR, label + ".json"), 1)

# remaining chunks 04..28
for i in range(4, 29):
    idx = "%02d" % i
    run_one(idx, None, netcounts[i - 1], extra_args=[], chunk_id=idx)

print("RESUME ALL DONE (03 splits + 04..28)", flush=True)
