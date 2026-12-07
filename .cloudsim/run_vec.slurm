#!/bin/bash
#SBATCH --job-name=cnn72v
#SBATCH --partition=kshdtest01
#SBATCH --account=xc7a75t
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=4000M
#SBATCH --time=1-00:00:00
#SBATCH --array=0-15
#SBATCH --output=/public/home/xc7a75t/sim72/logs/v%a.out
#SBATCH --error=/public/home/xc7a75t/sim72/logs/v%a.err
#
# 72 板联合门级仿真：一个向量一个作业（2026-12-07）
#
# 为什么按向量分作业：
#   * iverilog 是单线程，单向量实测约 40-60 分钟（ModelSim 16 向量共 52 分钟，
#     Icarus 慢 10~20 倍），单作业跑 16 向量会超 3 天时限。
#   * 账户可同时提交 20 个作业，16 个向量可以完全并行。
#   * 每个作业独立目录，互不干扰，某个向量挂了不影响其它。
#
# 提交：sbatch ~/sim72/run_vec.slurm
# 看进度：squeue -u $USER -o "%.10i %.9P %.8j %.2t %.10M %R"

set -uo pipefail

SIMROOT=/public/home/xc7a75t/sim72
IVE=$SIMROOT/icarus/src/iverilog-v12
RTL=$SIMROOT/Simulation4/rtl_eda
WB=$SIMROOT/weights/x28s/

V=${SLURM_ARRAY_TASK_ID}
RUN=$SIMROOT/runs/v$V

echo "=== 向量 $V 开始 $(date '+%F %T') 节点 $(hostname) ==="
echo "iverilog: $($IVE/iverilog -V 2>&1 | head -1)"

rm -rf "$RUN"
mkdir -p "$RUN"
cd "$RUN" || { echo "!! cd 失败"; exit 1; }

# init/ 必须与可执行文件同目录（DUT 用相对路径 .INIT("init/xxx.hex")）
cp -r "$RTL/init" ./init || { echo "!! init 拷贝失败"; exit 1; }
n=$(ls init | wc -l)
[ "$n" -eq 12 ] || { echo "!! init 文件数 $n != 12"; exit 1; }
echo "init: $n 个文件"

echo "--- 编译 ---"
"$IVE/iverilog" -g2012 -o sim.vvp \
    -I "$RTL" \
    "$RTL/models_eda.v" \
    "$RTL/cnn74_top_eda.v" \
    "$RTL/tb_numeric_current.v" > compile.log 2>&1
rc=$?
if [ $rc -ne 0 ]; then
  echo "!! 编译失败 rc=$rc"
  tail -20 compile.log
  exit 1
fi
echo "编译 OK"

echo "--- 仿真 ---"
/usr/bin/time -v "$IVE/vvp" sim.vvp +nvec=1 +vfirst=$V "+wbase=$WB" \
    > sim.log 2> time.log
rc=$?
echo "vvp rc=$rc"
grep -E "Elapsed \(wall|Maximum resident" time.log

echo
echo "=== 向量 $V 结束 $(date '+%F %T') rc=$rc ==="
grep -a "NUMERIC RESULT" sim.log | tail -2
grep -a "VECTOR $V:" sim.log | tail -3
echo "--- 生成的 dump ---"
ls -la dump_*.hex 2>/dev/null | head -10

exit $rc
