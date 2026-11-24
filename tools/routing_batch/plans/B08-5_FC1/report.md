# B08-5_FC1 信号网离线布线规划报告

- 板名：B08-5_FC1（uuid `ddfb9317af5b3188`）
- 工程目录：`D:\Document\tempPrj\74Series-CNN`
- 阶段：第 3 步**纯离线规划**——未访问 localhost / 未运行任何连接编辑器的 easyeda 子命令、未 kill/启动 lceda-pro、未运行 `autoroute` / `route-short` / 任何 EDA 命令。
- 输入快照：`tools/routing_batch/data/B08-5_FC1.json`（`pcb dump --include-copper` 完整快照；现有铜 0 line / 0 via，全部信号网从零起布）
- 目标网来源：`tools/routing_batch/data/board_index.json` → `boards[B08-5_FC1].signal_nets`（基线信号未连接 463 点 / 183 网，DRC Clearance=0）
- 板框 bbox（mil）：minX=-5, minY=-3233.3465, maxX=3942.0079, maxY=5
- 单网预算：每焊盘对 1,500,000 states；超时（budget）/ 不可达（unreachable）即标记「留待用户处理」并跳过，不死磕。

## 1. 目标网清单

目标网 **183** 个，全部写入 `needs.json`（从 board_index 原样提取，183 个网名均为本板焊盘上实际存在的网）。按网名前缀分布：`$2N*` / `$4N*` 自动命名网 62 个，`/B08_S09_FC1/FC_*` 网 90 余个，`CLK` / `DATA2` / `FC1_*` / `MEM_*` / `RESET_N` / `LEDPWR_A` 等顶层网约 30 个。

## 2. 规划命令与布线来源

全部由纯离线脚本 `tools/routing_batch/route_targeted.py`（基于 `manual_router2.py` 的 5 mil 网格 A*，6 层 `[1,2,15,16,17,18]`，H/V/45° + 过孔）求解。

- **未使用 `route solve` 补证**（本板多为跨层 / 多焊盘网，超出 route solve 的单层零过孔能力）。
- **未运行 `autoroute` / `route-short` / 任何 EDA 命令。**

主规划命令（难网优先顺序）：
```
python -I tools/routing_batch/route_targeted.py \
  --board tools/routing_batch/data/B08-5_FC1.json \
  --needs tools/routing_batch/plans/B08-5_FC1/needs.json \
  --out  tools/routing_batch/plans/B08-5_FC1/plan.json \
  --rounds 0 --max-states 1500000
```
快照中无既有铜箔，保护障碍为空。`needs.json` 采用「首遍失败网优先」顺序：先布 42 个首遍难网，再布其余 141 网，以避开长网先行抢通道导致短网被封堵的问题。原始日志：`route.log`。

## 3. 布通率与几何指标

| 指标 | 数值 |
|---|---|
| 目标网数 | 183 |
| 成功规划网数 | **149** |
| 未布通（留待用户处理） | **34** |
| 成功率 | **81.4%** |
| 走线段数 | 2471 |
| 过孔数 | 304 |
| 走线总长 | 279714.3 mil |
| H/V/45° 合规率 | **100%**（H 637 / V 624 / 45° 1210；非标准角 0） |
| 层分布（Layer 索引） | L0 833 / L1 777 / L2 251 / L3 144 / L4 253 / L5 213（对应物理层 1/2/15/16/17/18） |

plan.json 自检：JSON 数组，149 项，每项 `{"net","width":10,"lines":[{Layer,X1,Y1,X2,Y2}],"vias":[[x,y]],"failed":false}`；无重复网；不含 `GND`/`+5V`/`+VLED`；不含 needs.json 之外的网；所有走线端点落在 outline.bbox 内（越界 0）。

## 4. 失败网清单（34 网，留待用户处理）

失败原因分两类：`unreachable`=A* 穷尽可达节点仍无法连通（目标焊盘被其它焊盘/已布铜的 Clearance 包密封堵）；`budget`=单网 1,500,000 states 预算耗尽。已对全部失败网做过「保护障碍 + 更大预算」恢复遍（`recovery.log`，149 个已通网设为保护障碍），34 网仍全部失败，按手册铁律标记「留待用户处理」并跳过，不死磕、不制造混乱走线。

| 网名 | 原因 |
|---|---|
| /B08_S09_FC1/FC_NEURON_PE_N | unreachable |
| /B08_S09_FC1/FC_OUT_BUF_N | unreachable |
| /B08_S09_FC1/FC_S34_16 | unreachable |
| /B08_S09_FC1/FC_SHIFT_EN | unreachable |
| FC1_ACC22 | unreachable |
| $2N2394 | unreachable |
| $2N2399 | budget |
| $2N2406 | budget |
| $2N2413 | unreachable |
| $2N2415 | unreachable |
| $2N2427 | unreachable |
| $2N2429 | unreachable |
| $2N2434 | unreachable |
| $2N2436 | unreachable |
| $2N2443 | unreachable |
| $2N2462 | budget |
| $2N2469 | budget |
| /B08_S09_FC1/FC_ACC_EN | unreachable |
| /B08_S09_FC1/FC_ACC_LD | unreachable |
| /B08_S09_FC1/FC_BM17 | unreachable |
| /B08_S09_FC1/FC_BYTE1 | unreachable |
| /B08_S09_FC1/FC_BYTE_LAST | unreachable |
| /B08_S09_FC1/FC_B_LOAD | unreachable |
| /B08_S09_FC1/FC_CNT_RESET_N | unreachable |
| /B08_S09_FC1/FC_DONE_I | budget |
| /B08_S09_FC1/FC_INDEX_LAST | unreachable |
| /B08_S09_FC1/FC_INDEX_PE_N | unreachable |
| /B08_S09_FC1/FC_LANE0 | unreachable |
| /B08_S09_FC1/FC_MC2_2 | unreachable |
| /B08_S09_FC1/FC_PSUM_C3 | unreachable |
| /B08_S09_FC1/FC_REQ_START_N | unreachable |
| /B08_S09_FC1/FC_ST2 | unreachable |
| FC1_ACC19 | unreachable |
| FC1_ACC23 | budget |

统计：unreachable 28 网、budget 6 网。

## 5. 电源网处理

按铁律 3/11，`GND` / `+5V` / `+VLED` 一律不碰：未生成 `power_plan.json`，未铺铜、未 power-plane、未 via-stitch、未给电源网造任何铜/过孔。电源网由用户在 EDA GUI 手动处理，其 Connection Error 不判本规划 FAIL。

## 6. 异常与处置记录

1. **首遍（board_index 原顺序）**：141/183 通、42 失败，其中多数为 `unreachable`。诊断发现：把这 42 网单独放到**无铜 pristine 板**上求解，37 个可在 0.1–0.4s 内布通——失败并非几何不可达，而是长网先布抢占了通道。仅 5 网（`/B08_S09_FC1/FC_NEURON_PE_N`、`FC_OUT_BUF_N`、`FC_S34_16`、`FC_SHIFT_EN`、`FC1_ACC22`）在 pristine 板上仍不可达，属真实几何封堵。
2. **`--rounds 3` 的 rip-up 轮代价失控**：手册主命令的 3 轮 rip-up（每个失败网拆最多 6 个已布网再重布，均按 1.5M states）在首遍后 7 分钟仍未完成 1 轮，违反「单网超时即跳过、不死磕」铁律，已主动中止该次运行，改用 `/rounds 0` + 难网优先顺序的单遍方案。
3. **恢复遍无效**：以 149 个已通网铜箔作保护障碍，对 34 个失败网再跑 1.5M states 恢复遍（`recovery.log`），34 网仍全部失败；按标记跳过结案。
4. 固定对象（排针 J、板框 layer 11、LED/Q/R/RP）零变动——本规划只输出目标信号网走线坐标，不含任何器件/板框改动。
5. 本板信号网未连接基线 463 点，规划后预计剩余 34 网对应的未连接点由用户在 EDA 侧手动补布；本报告为离线坐标规划，尚未经 plan-apply / 重新导出 DRC 复核（该步骤属阶段 3 应用代理，本代理严禁碰 EDA）。

## 7. 产物

- `tools/routing_batch/plans/B08-5_FC1/plan.json`（必需，149 网手动走线坐标，**格式自检通过**）
- `tools/routing_batch/plans/B08-5_FC1/report.md`（本报告）
- `tools/routing_batch/plans/B08-5_FC1/needs.json`（183 目标网，难网优先顺序）
- `tools/routing_batch/plans/B08-5_FC1/needs_original_order.json`（board_index 原始顺序留档）
- `tools/routing_batch/plans/B08-5_FC1/_failed_nets.json`（34 失败网）
- `tools/routing_batch/plans/B08-5_FC1/route.log`、`recovery.log`（离线求解原始日志）
- `tools/routing_batch/plans/B08-5_FC1/_aug_board.json`、`_recovery_plan.json`（恢复遍中间产物，未合入 plan.json）
