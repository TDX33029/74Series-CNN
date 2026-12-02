#!/bin/bash
cd /d/Document/tempPrj/74Series-CNN
export MSYS_NO_PATHCONV=1
LOG=.work_b05r_route_20261202/drive.log
while true; do
  n=$(ls .work_b05r_route_20261202/out/*/apply_apply_summary.json 2>/dev/null | wc -l)
  echo "=== $(date +%H:%M) applied_summaries=$n" >> $LOG
  if [ "$n" -ge 46 ]; then echo DRIVEDONE >> $LOG; break; fi
  timeout 3600 python -u .work_b05r_route_20261202/apply_project.py --chunk 15 >> $LOG 2>&1
  sleep 120
done
