#!/bin/bash
# usage: run_batch.sh <group> <concurrency>
cd /d/Document/tempPrj/74Series-CNN
G=$1; C=${2:-5}
export MSYS_NO_PATHCONV=1
mkdir -p .work_b05r_route_20261202/out
run_one() {
  f="$1"
  n=$(basename "$f" .json)
  if [ -f ".work_b05r_route_20261202/out/$n/plan_final.json" ]; then echo "skip $n"; return; fi
  python -u .work_b05r_route_20261202/route_board.py "$f" ".work_b05r_route_20261202/out/$n" --step 10 --time 2400 > ".work_b05r_route_20261202/out/$n.log" 2>&1
  echo "done $n rc=$?"
}
export -f run_one
ls .work_b05r_route_20261202/$G/*_PCB_*.json | grep -v capture | xargs -I{} -P "$C" bash -c 'run_one "$@"' _ {}
echo BATCHDONE $G
