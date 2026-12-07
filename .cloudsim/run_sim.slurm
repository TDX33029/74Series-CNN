#!/bin/bash
#SBATCH --job-name=cnn72sim
#SBATCH --partition=kshdtest01
#SBATCH --account=xc7a75t
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=28000M
#SBATCH --time=3-00:00:00
#SBATCH --output=/public/home/xc7a75t/sim72/slurm-%j.out
#SBATCH --error=/public/home/xc7a75t/sim72/slurm-%j.err
#
# 72 板联合门级仿真 —— 云端跑（2026-12-07）
#
# 背景（实测）：
#   * 本集群**没有 ModelSim / Questa**，/public/software 全盘搜索无 vsim/vlog。
#   * 但有 apptainer 1.2.4，且登录节点可访问 github / mirrors.aliyun.com。
#   * 因此改用 **Icarus Verilog 12**（自编译，纯 Verilog-2001，无 PLI 依赖）。
#   * DUT/测试台只用到标准系统任务（$display/$fwrite/$readmemh/$sformat/
#     $value$plusargs/$test$plusargs），iverilog 全部支持。
#
# 账户规格（2026-12-06 实测）：
#   * 共享型账户，单用户最多 20 个运行/提交作业 ⇒ 多提交作业比要满节点快。
#   * 16 核 / 56 GB / 并发 15 是实测能排上的规格。
#   * 本作业只需 8 核（单进程仿真，iverilog 是单线程）。
#
# 提交：  sbatch ~/sim72/run_sim.slurm
# 看日志：tail -f ~/sim72/slurm-<jobid>.out
# 取消：  scancel <jobid>

set -uo pipefail

SIMROOT=/public/home/xc7a75t/sim72
IVE=$SIMROOT/icarus/src/iverilog-v12
export PATH="$IVE:$SIMROOT/icarus/bin:$PATH"

RUN=$SIMROOT/run
RTL=$SIMROOT/Simulation4/rtl_eda
WB=$SIMROOT/weights/x28s/

NVEC="${NVEC:-8}"
VFIRST="${VFIRST:-0}"
TAG="${TAG:-v${VFIRST}}"

echo "=== 作业开始 $(date '+%F %T') ==="
echo "节点 $(hostname)   核数 $(nproc)   内存 $(free -g | awk '/^Mem:/{print $2}') GB"
echo "iverilog: $($IVE/iverilog -V 2>&1 | head -1)"

mkdir -p "$RUN"
cd "$RUN" || { echo "!! 无法进入 $RUN"; exit 1; }

# init/ 必须与本目录同级存在（DUT 里写的是相对路径 .INIT("init/xxx.hex")）
if [ ! -d init ]; then
  cp -r "$RTL/init" ./init || { echo "!! init 拷贝失败"; exit 1; }
fi
[ "$(ls init | wc -l)" -eq 12 ] || { echo "!! init 文件数不是 12"; exit 1; }

echo "--- 编译 ---"
"$IVE/iverilog" -g2012 -o sim.vvp \
    -I "$RTL" \
    "$RTL/models_eda.v" \
    "$RTL/cnn74_top_eda.v" \
    "$RTL/tb_numeric_current.v" 2>&1 | tee compile.log
rc=${PIPESTATUS[0]}
if [ $rc -ne 0 ]; then
  echo "!! 编译失败 rc=$rc"
  exit 1
fi
echo "编译 OK"

echo "--- 仿真 向量 $VFIRST .. $((VFIRST+NVEC-1)) ---"
/usr/bin/time -v "$IVE/vvp" sim.vvp \
    "+nvec=$NVEC" "+vfirst=$VFIRST" "+wbase=$WB" 2>&1 | tee sim_$TAG.log
rc=${PIPESTATUS[0]}

echo
echo "=== 作业结束 $(date '+%F %T')  rc=$rc ==="
grep -aE "NUMERIC RESULT|VECTOR [0-9]+:|End time|Errors:" sim_$TAG.log 2>/dev/null | tail -20
exit $rc
