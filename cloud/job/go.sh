#!/usr/bin/env bash
# 云端一键启动（Linux）。用法：
#   bash go.sh                  # 自动用 (核数-1) 并发
#   bash go.sh 32               # 指定 32 并发
#   bash go.sh 32 --resume      # 断点续跑
set -euo pipefail
cd "$(dirname "$0")"

W="${1:-}"
shift || true
EXTRA="${*:-}"

# 1) 依赖（debian/ubuntu 与 rhel 系都覆盖）
if ! python3 -c 'import numpy, scipy' >/dev/null 2>&1; then
  echo "[setup] 安装 numpy/scipy ..."
  if command -v apt-get >/dev/null 2>&1; then
    (sudo apt-get update -qq && sudo apt-get install -y -qq python3-numpy python3-scipy) \
      || pip3 install --quiet numpy scipy
  elif command -v yum >/dev/null 2>&1; then
    sudo yum install -y -q numpy scipy || pip3 install --quiet numpy scipy
  else
    pip3 install --quiet numpy scipy
  fi
fi
python3 - <<'PY'
import numpy, scipy, sys
print('[setup] python %s / numpy %s / scipy %s'
      % (sys.version.split()[0], numpy.__version__, scipy.__version__))
PY

# 2) 核数
NPROC=$(python3 -c 'import os;print(os.cpu_count() or 4)')
MEMGB=$(python3 - <<'PY'
try:
    with open('/proc/meminfo') as f:
        for ln in f:
            if ln.startswith('MemTotal'):
                print(round(int(ln.split()[1]) / 1024 / 1024)); break
    else:
        print(0)
except Exception:
    print(0)
PY
)
echo "[setup] 核数 $NPROC，内存 ${MEMGB} GB"

# 3) 并发：内存是硬约束（单板峰值 ~500MB），取核数与内存两个上限的较小值
if [ -z "$W" ]; then
  W=$((NPROC - 1))
  [ "$W" -lt 1 ] && W=1
  if [ "$MEMGB" -gt 0 ]; then
    MW=$((MEMGB * 2 / 1))
    [ "$MW" -lt "$W" ] && W=$MW
  fi
fi
echo "[run] 并发 $W"

# 4) 跑
exec python3 -u run_cloud.py --all --workers "$W" \
     --time 7200 --rounds 3 $EXTRA
