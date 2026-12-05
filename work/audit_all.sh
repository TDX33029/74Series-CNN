#!/bin/bash
for g in B06A_CONV2 B07A_POOL2 B08A_FC1 B09A_FC2 B10A_ARGMAX; do
  echo "=== $g"
  python work/conn_audit.py $g >> .work_b05_fix_20261205/audit_all.log 2>&1
done
echo ALLDONE >> .work_b05_fix_20261205/audit_all.log
