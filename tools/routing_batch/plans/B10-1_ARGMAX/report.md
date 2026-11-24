# B10-1_ARGMAX 信号网离线布线规划报告

- 工程目录：`D:\Document\tempPrj\74Series-CNN`
- 板名：B10-1_ARGMAX（uuid `69883b70d43d1c78`）
- 阶段：第 3 步**纯离线规划**。全程未访问 localhost / 未运行任何连接编辑器的 easyeda 子命令 / 未使用 autoroute、route-short、plan-apply / 未 kill 或启动 lceda-pro / 未改动任何固定对象。
- 基线（来自 `tools/routing_batch/data/board_index.json`）：信号未连接点 **602**，信号网 **247**；原始 DRC 总计 810（Connection Error 809 / Netlist Error 1 为基线既有），Clearance 0。

## 1. 目标网清单

目标网共 **247** 个，完整清单见 `needs.json`（取自 board_index 的 `B10-1_ARGMAX.signal_nets`，按网名去重；全部存在于本板 dump 焊盘网表中，无缺失、无 GND/+5V/+VLED 混入）。

| 分组 | 网数 |
|---|---|
| `$10N*`（内部网） | 9 |
| `$5N*`（内部网） | 96 |
| `/B10_S06_ARGMAX/*`（ARGMAX 状态机/比较/计分逻辑） | 99 |
| `/B10_S12B_SCORELATCH/SCORE_L1` | 1 |
| 全局网（CLK/DATA0..7/RESET_N/ARGMAX_*/MEM_*/SCORE_*/RESULT_IN*/SCORE_ADDR*/SCORE_DATA*/LEDPWR_A 等） | 42 |
| **合计** | **247** |

`needs.json` 按「难网优先」排序：难度分 = 焊盘包围盒对角线长度(mil) + 300×(焊盘数−2)，降序。最难网依次为 `CLK`(10 焊盘)、`RESET_N`(7)、`/B10_S06_ARGMAX/S_LD0`(6)、`DATA0`(跨度 4151 mil) 等。

## 2. 布线来源与方法

- **主规划**：`tools/routing_batch/route_targeted.py`（离线 5 mil 网格 A*，6 层 `[1,2,15,16,17,18]`，H/V/45° + 过孔；已完全布通网的铜自动成为后续网的障碍），通过 `.../B10-1_ARGMAX/_bounded_route.py` 调用其原始 `main()`，参数等价：
  ```
  python -I tools/routing_batch/route_targeted.py \
    --board tools/routing_batch/data/B10-1_ARGMAX.json \
    --needs tools/routing_batch/plans/B10-1_ARGMAX/needs.json \
    --out  tools/routing_batch/plans/B10-1_ARGMAX/plan.json \
    --rounds 0 --max-states 1500000
  ```
  按本板经验指示采用 `--rounds 0`（不做昂贵且常净亏损的 rip-up 轮次）；包装器仅增加：单网 90 s 看门狗（A* 每 256 个 heappop 检查一次，超时即清除该网部分几何并跳过）、全局 1500 s 上限、每 10 网及失败时落盘检查点。
  - 本板 dump 的 `copper.lines / copper.vias` 均为 **0**，`build_seed` 未产生保护障碍（protected nets=0），247 网全部从零起布。
  - pass1 耗时 1521.8 s：144 网成功；103 网失败，其中 43 网为 A* 搜索失败（`unreachable` / `budget`），60 网因触及全局上限而**未尝试**（`global_timeout`）。
- **bounded 补布**（均把已完成网的铜作为障碍 seed，纯离线，不 rip-up 邻网）：
  1. `_continue.py` 对 60 个未尝试网、单网 60 s / 全局 420 s：尝试 40 个，成功 **21** 个（累计 165），耗时 437.8 s；触及上限后停止，未死磕。
  2. 对余下 19 个未尝试网、单网 45 s / 全局 180 s：成功 **15** 个（累计 **180**），耗时 60.1 s。
  3. 对因上限边界漏掉的 1 个网（`$5N3625`）单独补布：24.2 s 后 `unreachable`，按铁律 13 标记跳过。
- 未使用 `easyeda pcb route solve` / `route check`：本板失败网均为多层拥塞导致的 `unreachable` / 状态预算耗尽，超出该命令「单层零过孔」的适用范围。
- 每一条目标网的布线来源均为上述离线 A*（route_targeted + bounded 补布），无 EDA 自动布线、无 GUI 操作。

## 3. 最终指标（plan.json）

| 指标 | 值 |
|---|---|
| 目标网数 | **247** |
| 成功布通网数 | **180**（72.9%） |
| 失败/留待用户处理网数 | **67**（27.1%） |
| 走线段数 | 3,794 |
| 过孔数 | 466 |
| 走线总长 | 417,956.8 mil ≈ 10,616.1 mm |
| H/V 段 | 1,927 |
| 45° 段 | 1,867 |
| 非标准角度段 | **0** |
| H/V/45° 合规率 | **100.0%** |
| 使用层分布（plan Layer 0..5） | 0:1028, 1:1275, 2:516, 3:452, 4:270, 5:253 |

## 4. 失败网清单（全部标记「留待用户处理」）

失败原因分类：`unreachable` 60 网（目标焊盘被已布信号铜/焊盘间距围死，A* 在 1,500,000 状态内无法到达）；`budget` 7 网（状态预算耗尽）。均为离线 6 层 A* 判定，按铁律 13 不死磕、不制造混乱走线或 Clearance 违规，故跳过。

**unreachable（60 网）**

`$5N3359`, `/B10_S06_ARGMAX/EQ2`, `$10N125`, `$5N3660`, `/B10_S06_ARGMAX/NOT_FIRST`, `$5N3681`, `$5N3345`, `$5N3663`, `$5N3545`, `$5N3363`, `/B10_S06_ARGMAX/EQ9`, `/B10_S06_ARGMAX/NOT_BYTE_CLR`, `$10N122`, `$5N3685`, `/B10_S06_ARGMAX/MAX14`, `$5N3513`, `$5N3450`, `$5N3558`, `$10N140`, `RESULT_IN1`, `$5N3670`, `$5N3482`, `$5N3366`, `$5N3349`, `$5N3370`, `$5N3377`, `$5N3664`, `$5N3408`, `$5N3373`, `$5N3593`, `$5N3928`, `/B10_S06_ARGMAX/MAX12`, `$5N3541`, `$5N3555`, `$5N3934`, `/B10_S06_ARGMAX/IDLE`, `$5N3653`, `/B10_S06_ARGMAX/IDLE_OR`, `$5N3667`, `/B10_S06_ARGMAX/S_WAIT`, `$10N143`, `$5N3688`, `/B10_S06_ARGMAX/MAXD15`, `/B10_S06_ARGMAX/CLR_N`, `$5N3356`, `$5N3338`, `$5N3478`, `$5N3583`, `$5N3646`, `$5N3629`, `$5N3516`, `$5N3520`, `$5N3454`, `$5N3576`, `$5N3352`, `$5N3380`, `$5N3580`, `$5N3590`, `$5N3625`, `/B10_S06_ARGMAX/NOT_INIT`

**budget（7 网）**

`/B10_S06_ARGMAX/D_LD0`, `SCORE_ADDR3`, `SCORE_DATA9`, `/B10_S06_ARGMAX/EQ1`, `/B10_S06_ARGMAX/BC1`, `SCORE_DATA14`, `SCORE_DATA15`

按分组：内部网 `$5N*` 43、`$10N*` 4；`/B10_S06_ARGMAX/*` 15；全局网（`RESULT_IN1`）1；SCORE_* 4。

## 5. 电源网处理

- **未生成 `power_plan.json`**。GND / +5V / +VLED 未布任何铜、未铺铜、未打 via-stitch、未建 plane，全部留待用户在 EDA 中手动处理（铁律 3 / PCB_BATCH_PROCESS 铁律 11）。
- `LEDPWR_A` 被 board_index 归入 `signal_nets`（排除电源网后仍有未连接点），按普通信号网处理并已布通，未对其做任何电源铺铜。

## 6. 自检与异常

- `plan.json` 自检通过（`_check_plan.py` / `_selfcheck.log`）：顶层为 JSON 数组；每项含 `net`/`width=10`/`lines`/`vias`/`failed=false`；Layer 均在 0..5；全部线段端点与过孔坐标落在本板 `outline.bbox`（minX=-5, minY=-3233.3465, maxX=3942.0079, maxY=5）内；无 GND/+5V/+VLED；无 needs.json 之外的网；无重复网；0 段非标准角度。
- 固定对象零变动：本规划只产出走线坐标，未修改任何排针 J、板框（layer 11）、LED/Q/R/RP 的几何或层。
- 板框为 dump 中的 AABB 近似（`partial` 字段注明），边缘距离校验为近似值。
- 异常记录：
  - 基线 dump 中没有任何已布铜（copper lines/vias=0），`route_targeted` 的「已布通网络作保护障碍」机制本次实际 seed=0，全部从零起布；这是数据事实，非脚本错误。
  - 依本板经验采用 `--rounds 0` 而非手册示例的 `--rounds 3`，避免大板 rip-up 轮耗时过长/净损失。
  - pass1 全局上限触发 60 网未尝试，已通过两轮 bounded 补布恢复 36 网；余 67 网（含 1 网补布失败）按超时规则标记跳过，未继续死磕。

## 7. 产物

- `tools/routing_batch/plans/B10-1_ARGMAX/plan.json`（**必需**，180 网）
- `tools/routing_batch/plans/B10-1_ARGMAX/report.md`（本文件）
- `tools/routing_batch/plans/B10-1_ARGMAX/needs.json`（247 目标网，难网优先）
- 过程证据：`_bounded_route.py`、`_route.log`（pass1）、`_plan_checkpoint.json`、`_continue.py`、`_continue.log`/`_continue2.log`/`_continue3.log`、`_plan_continue.json`/`_plan_final.json`/`_plan_final2.json`、`_skipped_needs.json`/`_skipped2_needs.json`/`_last_needs.json`、`_check_plan.py`、`_stats.json`、`_selfcheck.log`。
