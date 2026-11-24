# B10-2_ARGMAX 单板离线信号布线规划报告

日期：2026-11-24
板名：B10-2_ARGMAX（uuid `fbb1615f3c6c77ed`）
模式：第 3 步**纯离线规划**。

- 全程**未运行任何 EDA 命令**：未访问 localhost:49620 / 60832；未运行任何连接编辑器的 easyeda 子命令（`pcb dump` / `pcb drc` / `pcb save` / `plan-apply` / `autoroute` / `route-short` / `place`）；未运行 `route solve` / `route check`；未 kill / 启动 lceda-pro。
- 全程只用离线脚本 `python -I tools/routing_batch/route_targeted.py`（底层 `manual_router2.py`：5 mil 网格 A*，6 层 `[1,2,15,16,17,18]`，H/V/45° + 过孔）与离线 Python 自检。
- 未运行 `autoroute` / `route-short` / 任何 GUI 自动布线。

## 1. 输入与约束

- 板快照：`tools/routing_batch/data/B10-2_ARGMAX.json`（`pcb dump --include-copper` 完整快照，165 个元件；既有铜 **0 line / 0 via**，全部目标网从零起布）。
- 目标网来源：`tools/routing_batch/data/board_index.json` → `boards[B10-2_ARGMAX].signal_nets`（基线 `signal_unconnected=605`，`signal_nets` 共 **247** 网；DRC 基线 Clearance=0，无其它 DRC 类型）。
- 板框 bbox（mil）：minX=-5，minY=-3233.3465，maxX=3942.0079，maxY=5；板框（layer 11）零变动。
- 固定对象（排针 J、LED/Q/R/RP）：零变动；plan 仅含目标网的 `lines` / `vias`，不含任何元件或板框坐标。
- 焊盘层：524 个 THT/全层（layer 12）与 247 个底层（layer 2），全部 6 层均为 SIGNAL，故允许过孔跨层。
- 247 个目标网均在本板焊盘上实际存在（无虚网）。焊盘数分布：2 焊盘 157 网、3 焊盘 80 网、4 焊盘 3 网、5 焊盘 5 网、7 焊盘 2 网。
- 单网预算：每焊盘对 1,500,000 states；`unreachable` / `budget` 即标记「留待用户处理」并跳过，不死磕。按大板经验全程 `--rounds 0`（禁用耗时且常净损失的 rip-up 轮）。

## 2. 目标网清单与布线来源

目标网 **247** 个，原样写入 `needs.json`。按网名分布：`$5N*` / `$10N*` 自动命名网，`/B10_S06_ARGMAX/*`（SCORE*/MAX*/MAXD*/LT*/EQ*/GT* 等）、`/B10_S12B_SCORELATCH/*` 模块网，以及 `DATA*` / `SCORE_DATA*` / `SCORE_ADDR*` / `CLK` / `ARGMAX_START` / `MEM_DONE` / `RESULT_IN*` 等顶层网。全部成功网的布线来源均为 `route_targeted`。

规划遍次（均为纯离线、`--rounds 0 --max-states 1500000`）：

| 遍次 | needs 顺序 | 成功/目标 | 失败 | 耗时 | 处置 |
|---|---|---|---|---|---|
| 1 | 难网优先（跨度降序、多焊盘优先） | 201/247 | 46（全 `unreachable`） | 646.6s | 被遍次 2 取代 |
| 2 | 遍次 1 的 46 个失败网前置 + 其余原序 | **217/247** | 30（`budget` 1 + `unreachable` 29） | 825.5s | **最终方案** |
| 3 | 遍次 2 的 30 个失败网前置 + 其余原序 | 209/247 | 38 | 787.6s | 净损失 2 网，弃用 |

主规划命令（以最终遍次 2 为例）：
```
python -I tools/routing_batch/route_targeted.py \
  --board tools/routing_batch/data/B10-2_ARGMAX.json \
  --needs tools/routing_batch/plans/B10-2_ARGMAX/needs_pass2.json \
  --out  tools/routing_batch/plans/B10-2_ARGMAX/plan_pass2.json \
  --rounds 0 --max-states 1500000 --verbose
```
因快照既有铜为 0，seed 障碍为空（0 对象 / 0 保护网）。遍次 2 结果复制为最终 `plan.json`，原始顺序留档于 `needs.json`，遍次顺序留档于 `needs_pass2.json` / `needs_pass3.json`。

补充尝试：将遍次 1 独有的 26 条成功布线按 `manual_router2` 的 Clearance 规则（`TRACK_CLEAR=16`，`VIA_TRACK_CLEAR=23`，`VIA_VIA_CLEAR=30` mil）逐段与遍次 2 的铜做几何冲突检测，**26/26 均有冲突**（最少冲突格点 507），合并会引入 Clearance 违规，故不合并。

## 3. 布通率与几何指标（最终 plan.json）

| 指标 | 数值 |
|---|---|
| 目标网数 | 247 |
| 成功规划网数 | **217** |
| 未布通（留待用户处理） | **30** |
| 成功率 | 87.9% |
| 走线段数 | 3988 |
| 过孔数 | 532 |
| 走线总长 | 483426.7 mil |
| H/V/45° 合规率 | **100%**（H 1284 / V 736 / 45° 1968；非标准角 0） |
| 层分布（Layer 索引 0..5 → 物理层 1/2/15/16/17/18） | L0 1062 / L1 1261 / L2 415 / L3 435 / L4 455 / L5 360 |

plan.json 自检 **PASS**：合法 JSON 数组、217 项、无重复网；每项字段恰为 `{"net","width":10,"lines":[{"Layer","X1","Y1","X2","Y2"}],"vias":[[x,y]],"failed":false}`；不含 `GND` / `+5V` / `+VLED`；不含 `needs.json` 之外的网；Layer 索引全在 0..5；所有线段端点与过孔均落在 outline.bbox 内（越界 0）；无 `budget` 项进入 plan。

## 4. 失败网清单（30 网，全部标记「留待用户处理」）

原因：`unreachable` 29 网（目标焊盘被已布网的铜/Clearance 包在 6 层上围死，A* 穷尽可达节点仍无合法出线通道；集中在 `/B10_S06_ARGMAX/*` 密集模块）；`budget` 1 网（`SCORE_DATA24`，1.5M states 内未找到通路）。按铁律 13 跳过，不死磕、不制造混乱走线、不引入 Clearance 违规。

| 网名 | 原因 |
|---|---|
| SCORE_DATA24 | budget |
| SCORE_DATA3 | unreachable |
| /B10_S06_ARGMAX/SCORE30 | unreachable |
| /B10_S06_ARGMAX/EQ4 | unreachable |
| /B10_S06_ARGMAX/MAX29 | unreachable |
| DATA6 | unreachable |
| /B10_S06_ARGMAX/SCORE1 | unreachable |
| SCORE_DATA16 | unreachable |
| /B10_S06_ARGMAX/MAX27 | unreachable |
| /B10_S06_ARGMAX/SCORE26 | unreachable |
| /B10_S06_ARGMAX/SCORE2 | unreachable |
| /B10_S12B_SCORELATCH/SCORE_L3 | unreachable |
| /B10_S06_ARGMAX/MAX0 | unreachable |
| /B10_S06_ARGMAX/MAX4 | unreachable |
| /B10_S06_ARGMAX/MAX5 | unreachable |
| /B10_S06_ARGMAX/EQ0 | unreachable |
| /B10_S06_ARGMAX/GT6 | unreachable |
| /B10_S06_ARGMAX/MAXD23 | unreachable |
| /B10_S06_ARGMAX/EQ6 | unreachable |
| /B10_S06_ARGMAX/MAX6 | unreachable |
| /B10_S06_ARGMAX/MAXD4 | unreachable |
| /B10_S06_ARGMAX/MAXD2 | unreachable |
| /B10_S06_ARGMAX/MAXD3 | unreachable |
| /B10_S06_ARGMAX/GT0 | unreachable |
| /B10_S06_ARGMAX/GT5 | unreachable |
| $5N3422 | unreachable |
| $5N3394 | unreachable |
| $5N3415 | unreachable |
| $5N3429 | unreachable |
| $5N3331 | unreachable |

遍次 1 的 46 个失败网、遍次 3 的 38 个失败网随各自方案一并弃用；另经几何冲突检测确认无法与最终方案安全合并。

## 5. 电源网处理

按铁律 3/11，`GND` / `+5V` / `+VLED` 一律不碰：**未生成 `power_plan.json`**，未铺铜、未 power-plane、未 via-stitch、未给电源网造任何铜/过孔。电源网由用户在 EDA GUI 手动处理，其 Connection Error 不判本规划 FAIL。

## 6. 异常与处置记录

1. 快照既有铜为 0，无保护障碍可继承，247 个目标网全部从零起布。
2. 首遍 46 个 `unreachable` 失败并非全部真实几何封堵——前置后多数布通（遍次 2 达 217/247），与 B08-5_FC1 / B09-5_FC2 的「通道抢占」现象一致，故采用失败网优先方案作为最终方案。
3. 遍次 3 继续前置遍次 2 的失败网导致净损失（209 < 217），已弃用；未再追加更多遍次，避免耗时与混乱走线。
4. 未使用 `route_targeted` 的 `--rounds 3` rip-up 轮；大板多轮 rip-up 常超时/净损失，违反「单网超时即跳过」要求，全程 `--rounds 0`。
5. 未使用 `route solve` / `route check`（用户明确禁止任何 EDA 命令；且本板多为跨层/多焊盘网，超出其单层零过孔能力）。

## 7. 产物路径（均为绝对路径）

- `D:\Document\tempPrj\74Series-CNN\tools\routing_batch\plans\B10-2_ARGMAX\plan.json`（最终，217 网，格式自检 PASS）
- `D:\Document\tempPrj\74Series-CNN\tools\routing_batch\plans\B10-2_ARGMAX\report.md`（本文件）
- 留档：`needs.json`、`needs_pass2.json`、`needs_pass3.json`、`failed_nets.json`、`plan_pass1.json`、`plan_pass2.json`、`plan_pass3.json`、`_run1.log`、`_run2.log`、`_run3.log`
