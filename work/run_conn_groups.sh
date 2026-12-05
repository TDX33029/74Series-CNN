#!/bin/bash
# B07~B10 连接器整改流水线：原理图改网 → PCB 焊盘改网 → 现场接缝验收
# 每步自带看门狗（groups.call），失败即停并留原始日志。
set -u
cd /d/Document/tempPrj/74Series-CNN || exit 1
OUT=.work_b05_fix_20261205
mkdir -p "$OUT"
for g in B07A_POOL2 B08A_FC1 B09A_FC2 B10A_ARGMAX; do
  echo "########## $g $(date +%H:%M:%S)"
  python work/seam_selfcheck.py "$g" >> "$OUT/seams_offline.log" 2>&1 \
    || { echo "!! $g 离线自检失败"; exit 2; }
  python work/sch_sync_group.py "$g" > "$OUT/sch_${g%%_*}.log" 2>&1
  rc=$?
  grep -E "导出|合计" "$OUT/sch_${g%%_*}.log" | tail -3
  [ $rc -ne 0 ] && { echo "!! $g 原理图失败 rc=$rc"; exit 3; }
  python work/padnets_group.py "$g" > "$OUT/pad_${g%%_*}.log" 2>&1
  rc=$?
  grep -E "reload 后|合计" "$OUT/pad_${g%%_*}.log" | tail -3
  [ $rc -ne 0 ] && { echo "!! $g 焊盘失败 rc=$rc"; exit 4; }
  python work/verify_seams.py "$g" --json "$OUT/seams_${g%%_*}.json" > "$OUT/verify_${g%%_*}.log" 2>&1
  rc=$?
  grep -E "PASS|FAIL|结论" "$OUT/verify_${g%%_*}.log" | tail -4
  [ $rc -ne 0 ] && { echo "!! $g 接缝验收失败 rc=$rc"; exit 5; }
done
echo "ALL_CONN_DONE $(date +%H:%M:%S)"
