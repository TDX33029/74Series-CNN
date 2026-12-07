#!/bin/bash
# 云端结果验收：把 16 个向量作业的产物拉回本地并逐层/逐 logits 比对。
#
# 用法（在本地 Git Bash）：
#   bash .cloudsim/collect.ps1          # 拉回 + 比对
#
# 判据：
#   v0..v7  —— cmp_layers.py 七层逐字节（金标准 2026-11-21）
#   v8      —— check_vectors.py 报 UNVERIFIED（上游数据全零）
#   v9..v15 —— cmp_logits.py 十个数逐位
set -uo pipefail

HOST=xc7a75t@cancon.hpccube.com
PORT=65023
KEY=~/.ssh/cancon_rsa
SSH="ssh -i $KEY -p $PORT -o StrictHostKeyChecking=no $HOST"
SCP="scp -i $KEY -P $PORT -o StrictHostKeyChecking=no"
REMOTE=/public/home/xc7a75t/sim72

LOCAL_DEST=Simulation4/cloud_runs
mkdir -p "$LOCAL_DEST"

echo "=== 1. 检查各向量作业状态 ==="
$SSH "for v in \$(seq 0 15); do
  d=$REMOTE/runs/v\$v
  if [ -f \$d/sim.log ]; then
    res=\$(grep -a 'NUMERIC RESULT' \$d/sim.log | tail -1)
    nd=\$(ls \$d/dump_*.hex 2>/dev/null | wc -l)
    echo \"v\$v  dump=\$nd  \$res\"
  else
    echo \"v\$v  未完成\"
  fi
done" 2>&1 | grep -v "WARNING\|post-quantum\|store now\|openssh"

echo
echo "=== 2. 拉回 dump 与日志 ==="
for v in $(seq 0 15); do
  mkdir -p "$LOCAL_DEST/v$v"
  $SCP "$HOST:$REMOTE/runs/v$v/dump_*.hex" "$LOCAL_DEST/v$v/" 2>/dev/null
  $SCP "$HOST:$REMOTE/runs/v$v/sim.log" "$LOCAL_DEST/v$v/" 2>/dev/null
  n=$(ls "$LOCAL_DEST/v$v"/dump_*.hex 2>/dev/null | wc -l)
  echo "v$v: $n 个 dump"
done

echo
echo "=== 3. v0..v7 七层逐字节（金标准 2026-11-21）==="
python Simulation4/work/cmp_layers.py "$LOCAL_DEST" +vfirst=0 +nvec=8

echo
echo "=== 4. v9..v15 logits 独立比对 ==="
for v in $(seq 9 15); do
  d="$LOCAL_DEST/v$v"
  echo "--- v$v ---"
  if [ -f "$d/dump_FC2LOG_$v.hex" ]; then
    python Simulation4/work/cmp_logits.py "$d" "+vfirst=$v" "+nvec=1" 2>/dev/null | tail -3
  else
    echo "  dump_FC2LOG_$v.hex 缺失，跳过"
  fi
done

echo
echo "=== 5. 数据体检（v8 应报 UNVERIFIED）==="
python Simulation4/work/check_vectors.py 2>/dev/null | tail -8
