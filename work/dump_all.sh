#!/bin/bash
set -u
cd /d/Document/tempPrj/74Series-CNN || exit 1
OUT=.work_route_20261205
mkdir -p "$OUT/dumps"
for g in B05A_POOL1 B06A_CONV2 B07A_POOL2 B08A_FC1 B09A_FC2 B10A_ARGMAX; do
  echo "########## dump $g $(date +%H:%M:%S)"
  python work/dump_group.py "$g" >> "$OUT/dump_all.log" 2>&1
  echo "  rc=$? $(grep -c 'dump=OK' "$OUT/dump_all.log") 板 OK 累计"
done
echo "DUMP_ALL_DONE $(date +%H:%M:%S)"
