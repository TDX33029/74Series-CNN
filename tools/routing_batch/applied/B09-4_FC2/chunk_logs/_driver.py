#!/usr/bin/env python3
"""Serial driver for the 28-chunk B09-4_FC2 plan-apply run."""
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
RUNNER = os.path.join(LOGDIR, "_run_chunk.sh")
PROGRESS = os.path.join(LOGDIR, "progress.jsonl")
MANIFEST = os.path.join(ROOT, "tools", "routing_batch", "plans", "B09-4_FC2", "chunks", "manifest.json")
BASH = r"C:\Program Files\Git\usr\bin\bash.exe"
WINDOW = sys.argv[1] if len(sys.argv) > 1 else "6d4695d1-2d1f-4c3f-98b4-203ed6952924"
start = int(sys.argv[2]) if len(sys.argv) > 2 else 1
end = int(sys.argv[3]) if len(sys.argv) > 3 else 28

manifest = json.load(open(MANIFEST, encoding="utf-8"))
netcounts = [len(c["nets"]) for c in manifest]


def log(line):
    with open(PROGRESS, "a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")
    print(json.dumps(line, ensure_ascii=False), flush=True)


for i in range(start, end + 1):
    idx = "%02d" % i
    print("===== DRIVER chunk %s %s =====" % (idx, datetime.datetime.now().isoformat(timespec="seconds")), flush=True)
    try:
        p = subprocess.run([BASH, RUNNER, idx, WINDOW], cwd=ROOT, capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=1800)
        rc, out = p.returncode, (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired as ex:
        rc = 124
        out = "DRIVER TIMEOUT 1800s"
    drv = os.path.join(LOGDIR, "chunk_%s_driver.log" % idx)
    with open(drv, "w", encoding="utf-8") as f:
        f.write(out)
    apply_result = {}
    try:
        s = open(os.path.join(LOGDIR, "chunk_%s_apply.log" % idx), encoding="utf-8").read()
        apply_result = json.JSONDecoder().raw_decode(s[s.index("{"):])[0]
    except Exception as e:
        apply_result = {"parse_error": str(e)}
    ok = (rc == 0 and apply_result.get("ok") is True and apply_result.get("reconciled") is True)
    cum = sum(netcounts[j] for j in range(i) )  # may overcount failed earlier chunks; compute below from progress
    # recompute cumulative from progress file
    cum = 0
    if os.path.exists(PROGRESS):
        for ln in open(PROGRESS, encoding="utf-8"):
            try:
                o = json.loads(ln)
                if o.get("result") == "PASS" and o.get("chunk", "").isdigit():
                    cum = o.get("cumulative_nets", cum)
            except Exception:
                pass
    cum += netcounts[i - 1] if ok else 0
    line = {
        "ts": datetime.datetime.now().isoformat(timespec="seconds"), "chunk": idx,
        "nets": netcounts[i - 1], "cumulative_nets": cum, "window": WINDOW,
        "result": "PASS" if ok else "FAIL", "exit": rc,
        "apply_ok": apply_result.get("ok"), "reconciled": apply_result.get("reconciled"),
        "linesCreated": apply_result.get("linesCreated"), "viasCreated": apply_result.get("viasCreated"),
        "mismatches": len(apply_result.get("mismatches", [])),
        "anomaly": None if ok else "apply gate failed; see chunk_%s_apply.log" % idx,
    }
    log(line)
    print(out, flush=True)
    if not ok:
        print("STOP: chunk %s failed; no save for this chunk. Driver halted." % idx, flush=True)
        sys.exit(20)

print("ALL CHUNKS %02d..%02d APPLIED SUCCESSFULLY" % (start, end), flush=True)
