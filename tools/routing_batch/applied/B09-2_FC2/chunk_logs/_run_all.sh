#!/usr/bin/env bash
# Sequential driver: chunks 02..27. Stops on first failure.
set -u
RUNNER="tools/routing_batch/applied/B09-2_FC2/chunk_logs/_run_chunk.sh"
LOGS="tools/routing_batch/applied/B09-2_FC2/chunk_logs"
for i in $(seq 19 27); do
  IDX=$(printf '%02d' "$i")
  echo "===== DRIVER chunk ${IDX} $(date '+%H:%M:%S') ====="
  bash "$RUNNER" "$IDX" > "${LOGS}/chunk_${IDX}_driver.log" 2>&1
  RC=$?
  tail -3 "${LOGS}/chunk_${IDX}_driver.log"
  echo "DRIVER chunk ${IDX} rc=${RC}"
  # append progress
  python -I - "$IDX" "$RC" <<'PY'
import json,sys,datetime
idx,rc=sys.argv[1],int(sys.argv[2])
logs="tools/routing_batch/applied/B09-2_FC2/chunk_logs"
m=json.load(open("tools/routing_batch/plans/B09-2_FC2/chunks/manifest.json",encoding="utf-8"))
prev=json.load(open("tools/routing_batch/applied/B09-2_FC2/chunk_logs/progress.jsonl",encoding="utf-8")) if False else None
# cumulative from progress lines
cum=0
for line in open(logs+"/progress.jsonl",encoding="utf-8"):
    d=json.loads(line)
    if d.get("result")=="PASS": cum+=d["nets"]
n=m[int(idx)-1]; ok=(rc==0)
cum+=len(n["nets"]) if ok else 0
ar={}
try:
    s=open(logs+"/chunk_%s_apply.log"%idx,encoding="utf-8").read()
    ar=json.JSONDecoder().raw_decode(s[s.index("{"):])[0]
except Exception: pass
line={"ts":datetime.datetime.now().isoformat(timespec="seconds"),"chunk":idx,"nets":len(n["nets"]),"cumulative_nets":cum,"window":"1a8490d1-3bbf-4194-b49a-676742b6799e","result":"PASS" if ok else "FAIL","exit":rc,"apply_ok":ar.get("ok"),"reconciled":ar.get("reconciled"),"linesCreated":ar.get("linesCreated"),"viasCreated":ar.get("viasCreated"),"mismatches":len(ar.get("mismatches",[])),"anomaly":None if ok else "see chunk_%s_apply.log"%idx}
with open(logs+"/progress.jsonl","a",encoding="utf-8") as f: f.write(json.dumps(line,ensure_ascii=False)+"\n")
print(json.dumps(line,ensure_ascii=False),flush=True)
PY
  if [ $RC -ne 0 ]; then echo "STOP: chunk ${IDX} failed; no save for this chunk. HALT."; exit 20; fi
done
echo "ALL CHUNKS 19..27 APPLIED SUCCESSFULLY"
