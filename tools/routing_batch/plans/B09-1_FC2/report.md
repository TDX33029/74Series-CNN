# B09-1_FC2 信号网离线布线规划报告

- 工程目录：`D:\Document\tempPrj\74Series-CNN`
- 板名：B09-1_FC2（uuid 8a3a76f2e90b7946）
- 阶段：第 3 步纯离线规划（未运行任何 EDA 命令；未访问 localhost；未运行 autoroute / route-short / plan-apply；未 kill/启动 lceda-pro）
- 基线：617 信号未连接点 / 250 信号网（来源于 `tools/routing_batch/data/board_index.json`）

## 1. 目标网清单

目标网 250 个，完整清单见 `needs.json`（直接取自 board_index 的 `B09-1_FC2.signal_nets`，按网名去重后全部存在于本板 dump 的焊盘网表中，无缺失、无电源网混入）。

按名称分组统计：

| 分组 | 网数 |
|---|---|
| `$3N*` / `$4N*`（内部网） | 63 |
| `/B09_S09_FC2/*`（FC 累加/输出/求和/位积） | 106 |
| `/B09_S17_FC2/*`（FC 请求/量化） | 59 |
| `CLK` / `DATA0..7` | 9 |
| `FC2_ACC*` / `FC2_BYTE*` / `FC2_REQ_Q*` | 12 |
| `LEDPWR_A` | 1 |
| **合计** | **250** |

说明：`LEDPWR_A` 由 board_index 归入 `signal_nets`（即排除 GND/+5V/+VLED 后仍有未连接点），故按信号网处理；未生成任何电源铜/过孔。

## 2. 布线来源与方法

- 主规划：`python -I tools/routing_batch/route_targeted.py --board tools/routing_batch/data/B09-1_FC2.json --needs .../needs.json --out .../plan.json --rounds 3 --max-states 1500000`
  - 本板 dump 的 `copper.lines / copper.vias` 均为 0（完整快照中尚无已布铜），因此 `build_seed` 未产生保护障碍、protected nets=0；250 个目标网全部从零起布。
  - 采用离线 5mil 网格 A*（6 层 [1,2,15,16,17,18]，H/V/45°，过孔换层），已完全布通网的铜自动成为后续网的障碍。
  - pass1：222 网成功 / 28 网失败，598.9 s；rip-up 轮次 round1 plan=221/failed=29，round2 plan=227/failed=23，round3 plan=230/failed=20；主命令总耗时 2300 s。
- 补证/补布：对主命令遗留的 20 网用离线脚本 `.../_retry_failed.py`（基于同一 `manual_router2.Router`）以已生成的 230 网铜为障碍做局部 rip-up 重布，最多拆 4 个邻近网，拆后无法复布的网回滚为原几何。耗时 345.8 s，新增布通 2 网（`/B09_S09_FC2/FC_OUT_DATA5`、`/B09_S17_FC2/FC_RQ_B23_3`），最终 232 网。
- 未使用 `easyeda pcb route solve` / `route check`：本板失败网多为多层拥塞导致的 `unreachable`，超出该命令"单层零过孔"的适用范围，强行使用无意义。
- 每一目标网的布线来源均为上述离线 route_targeted（含离线补布），无 EDA 自动布线、无 GUI 操作。

## 3. 最终指标（plan.json）

| 指标 | 值 |
|---|---|
| 目标网数 | 250 |
| 成功布通网数 | **232**（92.8%） |
| 失败/留待用户处理网数 | **18**（7.2%） |
| 走线段数 | 4,373 |
| 过孔数 | 497 |
| 走线总长 | 458,264.7 mil ≈ 11,639.9 mm |
| H/V 段 | 2,249 |
| 45° 段 | 2,124 |
| 非标准角度段 | **0** |
| H/V/45° 合规率 | **100.0%** |
| 使用层分布（plan Layer 0..5） | 0:1331, 1:1238, 2:520, 3:530, 4:374, 5:380 |

## 4. 失败网清单（全部标记「留待用户处理」）

失败原因均为离线 6 层 A* 在 1,500,000 states 预算内回报 `unreachable`——目标焊盘周围被已布信号铜/焊盘间距完全围死；局部 rip-up 后邻网无法复布，按铁律 13 不死磕、不制造混乱走线，故跳过并留待用户在 EDA 中手动处理。

1. `/B09_S09_FC2/FC_BM11`
2. `/B09_S09_FC2/FC_OUT_DATA4`
3. `/B09_S09_FC2/FC_PSUM11`
4. `/B09_S09_FC2/FC_SUM11`
5. `/B09_S09_FC2/FC_SUM20`
6. `/B09_S09_FC2/FC_SUM23`
7. `/B09_S17_FC2/FC_RQ_B01_3`
8. `/B09_S17_FC2/FC_RQ_B23_1`
9. `/B09_S17_FC2/FC_RQ_B23_4`
10. `/B09_S17_FC2/FC_RQ_B23_7`
11. `/B09_S17_FC2/FC_RQ_BYTE1`
12. `/B09_S17_FC2/FC_RQ_HIGH_L0_0`
13. `/B09_S17_FC2/FC_RQ_HIGH_L1_2`
14. `FC2_ACC20`
15. `FC2_ACC23`
16. `FC2_REQ_Q1`
17. `FC2_REQ_Q2`
18. `FC2_REQ_Q5`

## 5. 电源网处理

- 未生成 `power_plan.json`。GND / +5V / +VLED 未布任何铜、未铺铜、未打 via-stitch、未建 plane，全部留待用户在 EDA 中手动处理（铁律 3 / PCB_BATCH_PROCESS 铁律 11）。
- `LEDPWR_A` 虽被 board_index 列入 signal_nets 并已布通，但未对其做任何电源铺铜，仅为普通信号线连接。

## 6. 自检与异常

- `plan.json` 自检通过：顶层为 JSON 数组；每项含 `net`/`width=10`/`lines`/`vias`/`failed=false`；Layer 均在 0..5；所有线段端点与过孔坐标均落在本板 `outline.bbox`（minX=-5, minY=-3233.3465, maxX=3942.0079, maxY=5）内；无 GND/+5V/+VLED；无 needs.json 之外的网；无重复网；0 段非标准角度。
- 固定对象零变动：本规划只产出走线坐标，未修改任何排针 J、板框（layer 11）、LED/Q/R/RP 的几何或层。
- 板框为 AABB 近似（dump 的 `partial` 字段注明），边缘距离校验为近似值；所有走线离边界仍留有余量。
- 异常记录：基线 dump 中没有任何已布铜（copper lines/vias=0），与"route_targeted 把已布通网设为保护障碍"的常规情形不同，本次实际为从零起布；补布阶段大量邻网拆后无法复布而回滚，故仅新增 2 网，已按单网预算停止，未继续死磕。

## 7. 产物

- `tools/routing_batch/plans/B09-1_FC2/plan.json`（232 网，必需产物）
- `tools/routing_batch/plans/B09-1_FC2/report.md`（本文件）
- `tools/routing_batch/plans/B09-1_FC2/needs.json`（250 目标网）
- 过程证据：`_route_full.log`（主命令完整输出）、`_retry.log`（补布输出）、`_retry_failed.py`（离线补布脚本）、`_plan_pass1.json`（主命令 230 网备份）、`_plan_retry.json`（补布后 232 网）、`_failed_final.json`（18 失败网）、`_failed_needs.json`（主命令遗留 20 网）
