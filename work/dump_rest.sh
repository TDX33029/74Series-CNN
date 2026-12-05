#!/bin/bash
set -u
cd /d/Document/tempPrj/74Series-CNN || exit 1
OUT=.work_route_20261205
for g in B06A_CONV2 B07A_POOL2 B08A_FC1 B09A_FC2 B10A_ARGMAX; do
  echo "########## dump $g $(date +%H:%M:%S)"
  for try in 1 2 3; do
    python work/dump_group.py "$g" --skip-existing >> "$OUT/dump_all.log" 2>&1
    rc=$?
    [ $rc -eq 0 ] && break
    echo "  retry $try rc=$rc $(date +%H:%M:%S)" >> "$OUT/dump_all.log"
    sleep 20
  done
  echo "  $g rc=$rc"
done
touch "$OUT/DUMP_ALL_DONE"
echo "DUMP_ALL_DONE $(date +%H:%M:%S)"
