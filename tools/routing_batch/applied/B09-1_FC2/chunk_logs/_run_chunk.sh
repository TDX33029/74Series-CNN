#!/usr/bin/env bash
# Run exactly ONE chunk of B09-1_FC2: selfcheck -> dry-run -> apply -> gate -> save -> health.
# Usage: bash _run_chunk.sh <two-digit index>   e.g. bash _run_chunk.sh 01
set -u
IDX="$1"
WW="${B09_WINDOW:-7180491c-ac77-4649-9495-7aa3c6bb801b}"
DOC="8a3a76f2e90b7946"
PLAN="tools/routing_batch/plans/B09-1_FC2/chunks/chunk_${IDX}.json"
C="tools/routing_batch/applied/B09-1_FC2/chunk_logs/chunk_${IDX}"
LM="0=1,1=2,2=15,3=16,4=17,5=18"
PU="86c1d8c59be2462ebb49fab075a5c297"

echo "===== CHUNK ${IDX} START $(date '+%H:%M:%S') ====="

python -I tools/routing_batch/_selfcheck/check_plan2.py "$PLAN" > "${C}_selfcheck.log" 2>&1
SC=$(grep '^RESULT:' "${C}_selfcheck.log")
echo "selfcheck: $SC"
if [ "$SC" != "RESULT: PASS" ]; then echo "STOP: selfcheck failed"; exit 10; fi

easyeda pcb plan-apply --plan "$PLAN" --project-uuid "$PU" --layer-map "$LM" \
  --doc "$DOC" --window "$WW" --project 74CNN-BRD --dry-run \
  > "${C}_dryrun.log" 2>&1
echo "dryrun exit=$?"

easyeda pcb plan-apply --plan "$PLAN" --project-uuid "$PU" --layer-map "$LM" \
  --doc "$DOC" --window "$WW" --project 74CNN-BRD \
  > "${C}_apply.log" 2>&1
echo $? > "${C}.exit"
echo "apply exit=$(cat "${C}.exit")"

python -I -c "
import json,sys
s=open(sys.argv[1],encoding='utf-8').read(); d=json.JSONDecoder().raw_decode(s[s.index('{'):])[0]
print('apply ok=%s reconciled=%s dryRun=%s passes=%s linesCreated=%s viasCreated=%s mismatches=%d otherNetsIntact=%s'%(d.get('ok'),d.get('reconciled'),d.get('dryRun'),d.get('passes'),d.get('linesCreated'),d.get('viasCreated'),len(d.get('mismatches',[])),d.get('otherNetsIntact')))
" "${C}_apply.log" 2>&1 || echo "apply log parse FAILED"

python -I -c "
import json,sys
s=open(sys.argv[1],encoding='utf-8').read(); d=json.JSONDecoder().raw_decode(s[s.index('{'):])[0]
ec=int(open(sys.argv[2],encoding='utf-8').read().strip())
sys.exit(0 if (d.get('ok') is True and d.get('reconciled') is True and ec==0) else 1)
" "${C}_apply.log" "${C}.exit"
if [ $? -ne 0 ]; then
  echo "STOP: apply gate failed (ok/reconciled/exit). No save issued."
  easyeda health --project 74CNN-BRD > "${C}_health.log" 2>&1
  echo "health snapshot written"
  exit 11
fi

easyeda pcb save --doc "$DOC" --window "$WW" --project 74CNN-BRD \
  > "${C}_save.log" 2>&1
echo "save exit=$?"
python -I -c "
import sys
s=open(sys.argv[1],encoding='utf-8').read()
saved='\"saved\": true' in s
print('saved=', saved)
sys.exit(0 if saved else 1)
" "${C}_save.log" || { echo "STOP: save did not report saved=true"; exit 12; }

easyeda health --project 74CNN-BRD > "${C}_health.log" 2>&1
NW=$(grep -c '"windowId"' "${C}_health.log")
echo "health: $(grep -c '✓' "${C}_health.log") checks OK; windows=$NW"
if [ "$NW" -lt 1 ]; then echo "STOP: EDA connector disconnected (windows=[])"; exit 13; fi
echo "===== CHUNK ${IDX} END $(date '+%H:%M:%S') ====="
