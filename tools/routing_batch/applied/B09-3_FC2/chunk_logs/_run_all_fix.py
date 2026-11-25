#!/usr/bin/env python3
"""Serial driver for the 27-chunk B09-3_FC2 reapplication on the 6-layer board."""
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
LOGDIR = os.path.join(ROOT, "tools", "routing_batch", "applied", "B09-3_FC2", "chunk_logs")
RUNNER = os.path.join(LOGDIR, "_run_chunk_fix.sh")
PROGRESS = os.path.join(LOGDIR, "fix_progress.jsonl")
MANIFEST = os.path.join(ROOT, "tools", "routing_batch", "plans", "B09-3_FC2", "chunks", "manifest.json")
BASH = r"C:\Program Files\Git\usr\bin\bash.exe"
WINDOW = sys.argv[1] if len(sys.argv) > 1 else "8502bd52-f3c0-40f8-b7b6-70a2a0ac4271"
start = int(sys.argv[2]) if len(sys.argv) > 2 else 1
end = int(sys.argv[3]) if len(sys.argv) > 3 else 27

manifest = json.load(open(MANIFEST, encoding="utf-8"))
netcounts = [len(c["nets"]) for c in manifest]


def log(line):
    with open(PROGRESS, "a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")
    print(json.dumps(line, ensure_ascii=False), flush=True)


for i in range(start, end + 1):
    idx = "%02d" % i
    print("===== FIX DRIVER chunk %s %s =====" % (idx, datetime.datetime.now().isoformat(timespec="seconds")), flush=True)
    try:
        p = subprocess.run([BASH, RUNNER, idx, WINDOW], cwd=ROOT, capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=1800)
        rc, out = p.returncode, (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired as ex:
        rc = 124
        out = "DRIVER TIMEOUT 1800s"
    drv = os.path.join(LOGDIR, "fix_%s_driver.log" % idx)
    with open(drv, "w", encoding="utf-8") as f:
        f.write(out)
    apply_result = {}
    try:
        s = open(os.path.join(LOGDIR, "fix_%s_apply.log" % idx), encoding="utf-8").read()
        apply_result = json.JSONDecoder().raw_decode(s[s.index("{"):])[0]
    except Exception as e:
        apply_result = {"parse_error": str(e)}
    ok = (rc == 0 and apply_result.get("ok") is True and apply_result.get("reconciled") is True)
    line = {
        "ts": datetime.datetime.now().isoformat(timespec="seconds"), "chunk": idx,
        "nets": netcounts[i - 1], "window": WINDOW,
        "result": "PASS" if ok else "FAIL", "exit": rc,
        "apply_ok": apply_result.get("ok"), "reconciled": apply_result.get("reconciled"),
        "linesCreated": apply_result.get("linesCreated"), "viasCreated": apply_result.get("viasCreated"),
        "mismatches": len(apply_result.get("mismatches", [])),
        "anomaly": None if ok else "apply gate failed; see fix_%s_apply.log" % idx,
    }
    log(line)
    print(out, flush=True)
    if not ok:
        print("STOP: chunk %s failed; no save for this chunk. Driver halted." % idx, flush=True)
        sys.exit(20)

print("ALL 27 FIX CHUNKS APPLIED SUCCESSFULLY", flush=True)
