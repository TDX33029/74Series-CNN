# 仿真并行加速考古报告（2026-11-28）

只读考古，未运行任何 vsim/vlog/vlib 命令，未改任何仿真文件。
所有路径相对项目根 `D:/Document/tempPrj/74Series-CNN/`。

## 1. 结论：历史上"10 分钟跑完 16 向量"的真实做法

**没有任何隐藏的加速黑科技。历史上成功的并行方案就是主控今天用的那种：16 个独立 vsim 进程，每个跑 1 个向量（`+nvec=1 +vfirst=K`），每个进程在自己的 `sim_vK/` 目录里独立 `vlib work` + `vlog` 编译、独立 dump 文件，命令行完全一样。**

证据链：

1. 黄金脚本 `Simulation/final_sim_20261121/run_numeric16.sh:11-29`：
   - 第 11 行 `for k in 0 ... 15`，第 16-27 行 `( ... ) &` 后台起 16 个进程，第 29 行 `wait`。
   - 第 18-19 行：每个目录独立 `vlib work` / `vlog -sv -work work ../rtl_eda/models_eda.v ../rtl_eda/cnn74_top_eda.v ../rtl_eda/tb_numeric.v`。
   - 第 24-25 行：`vsim -c -voptargs="+acc" work.tb_numeric "+nvec=1" "+vfirst=$k" "+wbase=$WBASE" -do "run -all; quit -f"`。
2. 黄金报告 `Simulation/final_sim_20261121/FINAL_SIM_REPORT.md:65` 原文：
   "16 个向量按每进程 1 向量并行（`run_numeric16.sh`，`sim_v0..sim_v15/`）"。
3. 更早的并行脚本 `Simulation/rtl/run_par.sh:2-5`、 `Simulation/rtl_eda/run_par_eda.sh:2-5` 注释即写明：
   "Parallel one-vector-per-core regression: 8 vsim processes, each runs exactly one vector (+nvec=1 +vfirst=K) in its own directory with its own compiled library. ModelSim ASE is single-threaded per process, so the only way to use all cores is process-level parallelism."
   实际跑过 16 路：`Simulation/rtl_eda/run_par16_eda.log:1-17`，16 个 `exit=0`。
4. **从未用过共享 work 库、vopt 预编译、`-novopt`、`-O0..O3` 或 dump 关闭开关。**
   全项目 grep（`*.sh *.py *.do *.tcl *.bat *.ps1 *.md *.txt *.log`）中 `vopt` 只出现在 `-voptargs="+acc"` 这一种形式，没有 `-O` 等级、没有 `-novopt`。
5. **`+nvec=8` 历史上只用过一次，且不是 16 向量黄金轮的方案。**
   唯一实例 `Simulation/rtl/sim_eda45_vec8.log:5`：`vsim -c -voptargs="+acc" tb_numeric "+nvec=8" -do "run -all; quit -f"`；
   第 2833 行 `8/8 vectors pass`，第 2837 行 `Elapsed time: 0:30:46`——8 向量串行批处理要 30 分钟，远慢于 16 并行的 8 分半。没有任何 `+nvec=8` + `+vfirst=8` 两批跑法的痕迹。
6. 黄金轮真实墙钟：`run_numeric16.sh` 文件时间 21:50:11，`sim_par_status.txt` 21:58:50，`run_numeric16.log` 21:58:50 —— **8 分 39 秒**（用户所说"约 10 分钟"是约数）。各进程自报 8:10–8:30，因为 16 进程同时争抢 CPU，单进程被拉慢。

## 2. 逐字可执行的推荐命令

在 `D:/Document/tempPrj/74Series-CNN/.work_20261128/sandbox_equiv/sim/` 下，用 Git Bash 执行（这就是黄金脚本的等价复刻；它今天已由主控写入为 `.work_20261128/sandbox_equiv/sim/run16.sh`，无需再改文件）：

```bash
export PATH="/c/intelFPGA/18.0/modelsim_ase/win32aloem:$PATH"
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE" || exit 1
WBASE="$(cd "$HERE/../../.." && pwd -W)/weights/x28s/"
: > sim_par_status.txt
for k in 0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do
  d=sim_v$k
  rm -rf "$d"; mkdir -p "$d"; cp -r rtl_eda/init "$d/init"
  (
    cd "$d" || exit 1
    vlib work > vlib.log 2>&1
    vlog -sv -work work ../rtl_eda/models_eda.v ../rtl_eda/cnn74_top_eda.v ../rtl_eda/tb_numeric.v > vlog.log 2>&1
    if [ $? -ne 0 ]; then echo "v$k compile FAILED" >> ../sim_par_status.txt; exit 1; fi
    vsim -c -voptargs="+acc" work.tb_numeric "+nvec=1" "+vfirst=$k" "+wbase=$WBASE" -do "run -all; quit -f" > sim.log 2>&1
    echo "v$k exit=$?" >> ../sim_par_status.txt
  ) &
done
wait
cat sim_par_status.txt
```

执行前置条件（避免重演卡死，见第 4 节）：
- 确认 `tasklist | grep -i vsim` 为空（今天 05:47 观测到残留 `vsim.exe`/`vsimk.exe`）。
- 不要与其他 ModelSim 作业（含主控串行回归）同时跑。
- 不要加 `+vcd`（`rtl_eda/tb_numeric.v:1248-1250` 只有 `+vcd` 才开 dump，开后会写巨大波形文件）。
- 每个 `sim_vK/` 必须独立 `work` 库、独立 dump 目录；不要共享 work。

## 3. 实测数据表：黄金 16 并行（`Simulation/final_sim_20261121/`）

每行证据为该 `sim_vK/sim.log` 第 6 行 `Start time:`、末行 `End time: .../Elapsed time:`、
第 1268 行 `starting vectors K..K`（行号在各日志中一致）。

| 向量 | Start (Nov 21) | End (Nov 21) | Elapsed | 向量范围 | 结果 |
|---|---|---|---|---|---|
| v0  | 21:50:17 | 21:58:45 | 0:08:28 | 0..0  | PASS |
| v1  | 21:50:17 | 21:58:27 | 0:08:10 | 1..1  | PASS |
| v2  | 21:50:17 | 21:58:47 | 0:08:30 | 2..2  | PASS |
| v3  | 21:50:17 | 21:58:46 | 0:08:29 | 3..3  | PASS |
| v4  | 21:50:17 | 21:58:32 | 0:08:15 | 4..4  | PASS |
| v5  | 21:50:18 | 21:58:41 | 0:08:23 | 5..5  | PASS |
| v6  | 21:50:18 | 21:58:47 | 0:08:29 | 6..6  | PASS |
| v7  | 21:50:18 | 21:58:40 | 0:08:22 | 7..7  | PASS |
| v8  | 21:50:18 | 21:58:42 | 0:08:24 | 8..8  | PASS |
| v9  | 21:50:18 | 21:58:42 | 0:08:24 | 9..9  | PASS |
| v10 | 21:50:19 | 21:58:39 | 0:08:20 | 10..10 | PASS |
| v11 | 21:50:19 | 21:58:47 | 0:08:28 | 11..11 | PASS |
| v12 | 21:50:19 | 21:58:48 | 0:08:29 | 12..12 | PASS |
| v13 | 21:50:20 | 21:58:50 | 0:08:30 | 13..13 | PASS |
| v14 | 21:50:20 | 21:58:33 | 0:08:13 | 14..14 | PASS |
| v15 | 21:50:20 | 21:58:48 | 0:08:28 | 15..15 | PASS |

- 启动确认同时：16 个 vsim 的 Start time 集中在 21:50:17–21:50:20（4 秒窗口）；16 个 vlog 的 Start time 在 21:50:16–21:50:19（如 `sim_v0/vlog.log:2` 为 21:50:16，`sim_v15/vlog.log:2` 为 21:50:19）。**是真同时启动，不是分批。**
- 结束确认同时：21:58:27–21:58:50（23 秒窗口），`sim_par_status.txt:1-16` 全部 `exit=0`。
- 墙钟 8:39（21:50:11 → 21:58:50，来自文件 mtime）。
- 每个进程都有独立 `work/`（约 5.5 MB/进程），`vlog.log` 显示每进程重新编译全部 RTL；编译时间 0–1 秒（`sim_v0/vlog.log` 末行 `Elapsed time: 0:00:00`，`sim_v15/vlog.log` 末行 `0:00:01`），**重复编译开销可忽略**。每个目录 7 个 `dump_*.hex`，互不冲突。
- 更早一轮 16 并行 `Simulation/rtl_eda/run_par16_eda.log` + `sim_v0/sim.log:6,1878` / `sim_v15/sim.log:6,1878`：Start 14:44:46 / 14:44:50，End 14:53:55 / 14:53:56，Elapsed 9:09 / 9:06，16/16 exit=0。同样方案、同样墙钟量级。

## 4. 主控今天 16 并发卡死的原因

**先说清楚今天与黄金的命令行差异：没有差异。**

| 项 | 黄金 `run_numeric16.sh` | 今天 `run16.sh` | 今天 `run_serial.sh` |
|---|---|---|---|
| vsim | `-c -voptargs="+acc" work.tb_numeric +nvec=1 +vfirst=$k +wbase=$WBASE -do "run -all; quit -f"` | 同左（逐字相同） | 同左 |
| vlog/vlib | 每目录独立 | 每目录独立 | 每目录独立 |
| WBASE | `D:/.../weights/x28s/` | `D:/.../weights/x28s/`（HERE/../../..） | 硬编码同路径 |
| dump | 无 `+vcd` | 无 `+vcd` | 无 `+vcd` |

（证据：黄金 `run_numeric16.sh:24-25`；今天 `run16.sh:13-16`；`run_serial.sh:11-14`；黄金 `sim_v0/sim.log:5` 与今天 `.work_20261128/sandbox_equiv/sim/sim_v0/sim.log:5` 的命令回显逐字一致。）

源文件差异仅一处无语义的网表名改写：今天 DUT 与黄金 DUT 只有 2 行不同
（`B06_4A_CONV2___2N2673` vs `B06_4_CONV2___2N2673`，`diff -u` 共 20 行全是这一对名字），
`tb_numeric.v` 与 `models_eda.v` 的 md5 完全相同（`d75427984036f7d84f0920d7c5f634f8` / `07ceb07ff5df9a04aa5c0325f3779c32`）。DUT 差异不能解释卡死，因为今天的串行单向量已用同一份 DUT 跑通（`sim_v0..v5` 全 PASS）。

**卡死原因（推断，非实测证实）**：今天并行尝试的原始日志已被串行 `run_serial.sh:9` 的 `rm -rf "$d"` 清除，
`sim_v7..sim_v15/` 全空、目录里没有 `sim_par_status.txt`，所以**没有留下可直接取证的卡死日志，也无法从文件证明 CPU=0/t=40.6s**。
在命令行 identical 的前提下，最可能的是**全局资源争用而非脚本问题**：

- 推断 A（最可能）：ModelSim ASE 的 license/共享运行时资源在 16 个进程同时初始化时被锁住。16 个进程全部卡在同一仿真时刻（用户观测 t=40.6s）且 CPU 为 0，是典型的"所有进程等同一个锁/token"特征；黄金轮没遇到，说明是偶发而非确定性。
- 推断 B：机器上有其他重负载（今天 05:11–05:21 期间同时有多个 EDA/原理图代理在跑，本机 14 核 / 20 逻辑线程，而黄金轮 16 进程已把单进程拖到 8:30），叠加后触发 ModelSim ASE 的调度/IO 死锁。
- 推断 C：残留 vsim 进程未清理——05:47 实测仍有 `vsim.exe`(PID 2800) 与 `vsimk.exe`(PID 10152) 存活；若并行轮之前有残留实例，可能造成 license/临时文件冲突。
- 可排除：`+nvec` 用法错误、WBASE 路径错误、`+vcd` 波形爆炸、共享 work 库冲突、`-novopt`/`-O` 等级差异——这些在两轮中完全相同或根本不存在。

对照数据：今天串行单向量 `sim_v0..v5` 的 Elapsed 为 5:24 / 5:39 / 5:02 / 4:16 / 4:19 / 4:02
（`.work_20261128/sandbox_equiv/sim/sim_vK/sim.log` 末行），比黄金并行单进程（8:10–8:30）快得多，说明独占 CPU 时 DUT 本身没问题。

## 5. 推荐方案 + 总耗时估算

**推荐方案**：原样复刻黄金 `run_numeric16.sh`（第 2 节命令），16 路并行、每进程 1 向量、每目录独立 work 库。
不要改用 `+nvec=8`（有 history 的实测：8 向量 30:46，两批至少 61 分钟），不要把 16 路降到 `nvec=8` 两批，不要改命令行开关。

执行前检查（避免推断 A/C）：
1. `tasklist | grep -i vsim` 必须为空，否则先清理残留。
2. 不与其它仿真/EDA 重负载作业重叠。
3. 起跑后 2 分钟抽查每个 `sim_vK/sim.log` 的仿真时刻是否在推进；若全体卡在同一时刻且 CPU 为 0，杀掉全部并重跑一次（黄金轮的偶发问题，重试通常可过）。

**总耗时估算**：
- 按黄金实测：墙钟 8:39（≈9 分钟），各进程 8:10–8:30，16/16 PASS。
- 按用户所说"约 10 分钟"：与实测同一量级。
- 若今天串行单向量速度（4–5.6 分钟）能在并行轮保持，理论墙钟 5–6 分钟；但黄金实测并行时每进程被拖慢，保守按 **8–10 分钟**估算。
- 串行基线：16 × ~5 分钟 ≈ 80 分钟（今天实测 v0–v5 平均约 4:44），不可接受。
- `+nvec=8` 两批基线：2 × 30:46 ≈ 61 分钟，也不可接受。

## 6. 未找到的东西（明确声明）

- 没有 `Simulation/final_sim_20261121/eda_export/experiment_archive/` 目录；该路径下只有 `boards/`、`export.log`、`gen_dut.log`、`gen_eda_dut.py`、`merge_boards.py`、`merged_system.json` 等，与仿真加速无关。
- `Simulation/rtl_eda/sim_noeco/` 目录不存在；只有 `Simulation/rtl/sim_noeco/sim_noeco_v0.log`，其第 5 行是 `+nvec=1` 单向量，无加速信息。
- `tools/` 下没有自定义的 vsim 并行调度器；`tools/split_rebuild_20261126/run_sim_regression.py:76-79` 只是做 DUT 字节比对，不跑 vsim。
- 项目根没有 `*.sh *.bat *.ps1 *.do`；git log 中没有与并行加速相关的专门提交（最早引入并行脚本的是 `936cca4`）。
- 历史上没有任何"共享 work 库 + vopt 预编译"的做法证据。
