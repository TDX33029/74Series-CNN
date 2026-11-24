# B09-5_FC2 信号网纯离线布线规划报告

- 板名：B09-5_FC2（uuid `b94e38305e494377`）
- 工程目录：`D:\Document\tempPrj\74Series-CNN`
- 阶段：第 3 步**纯离线规划**。全程未访问 localhost / 未运行任何连接编辑器的 easyeda 子命令（含 `pcb dump` / `pcb drc` / `pcb save` / `plan-apply` / `autoroute` / `route-short` / `route solve` / `route check`）、未 kill/启动 lceda-pro、未运行任何 EDA 命令。
- 输入快照：`tools/routing_batch/data/B09-5_FC2.json`（`pcb dump --include-copper` 完整快照；现有铜 **0 line / 0 via**，全部目标网从零起布），111 个元件。
- 目标网来源：`tools/routing_batch/data/board_index.json` → `boards[B09-5_FC2].signal_nets`（基线信号未连接 **452 点 / 182 网**，DRC Clearance=0，无其它 DRC 类型）。
- 板框 bbox（mil）：minX=-5，minY=-3233.3465，maxX=3942.0079，maxY=5。
- 单网预算：每焊盘对 1,500,000 states（恢复遍 3,000,000）；`unreachable` / `budget` 即标记「留待用户处理」并跳过，不死磕。

## 1. 目标网清单

目标网 **182** 个，全部写入 `needs.json`（从 board_index 原样提取，182 个网名均为本板焊盘上实际存在的网）。按网名前缀分布：`$2N*` 自动命名网约 60 个，`/B09_S09_FC2/FC_*` 网约 100 个，`/B09_S17_FC2/FC_*` 网约 15 个，以及 `CLK` / `FC2_ACC*` / `FC2_ADDR*` / `FC2_BYTE*` / `FC2_REQ_*` 等顶层网。原始顺序留档于 `needs_original_order.json`。

## 2. 规划命令与布线来源

全部由纯离线脚本 `tools/routing_batch/route_targeted.py`（基于 `manual_router2.py` 的 5 mil 网格 A*，6 层 `[1,2,15,16,17,18]`，H/V/45° + 过孔；已布通网络的铜自动设为保护障碍）求解。

- **未使用 `route solve` / `route check`**（用户明确禁止任何 EDA 命令；且本板多为跨层/多焊盘网，超出其单层零过孔能力）。
- **未运行 `autoroute` / `route-short` / 任何 GUI 自动布线。**

主规划命令（难网优先顺序，快照中无既有铜箔，保护障碍为空）：
```
python -I tools/routing_batch/route_targeted.py \
  --board tools/routing_batch/data/B09-5_FC2.json \
  --needs tools/routing_batch/plans/B09-5_FC2/needs.json \
  --out  tools/routing_batch/plans/B09-5_FC2/plan.json \
  --rounds 0 --max-states 1500000
```
按大板经验采用 `--rounds 0`（禁用耗时且常净损失的 rip-up 轮）+ 难网优先两遍筛选：
1. 首遍（`route.log`，原顺序）：176/182 通，6 网失败（均 `unreachable`）。
2. 第二遍（`route_pass2.log`，把首遍 6 个失败网置于 `needs.json` 最前）：**180/182 通**，首遍 6 网全部布通，仅 2 网失败。**该遍结果作为最终 plan.json**。
3. 第三遍（`route_pass3.log`，把前两遍共 8 个失败网置于最前）：178/182 通，净损失 2 网，**已弃用**。
4. 恢复遍（`recovery.log`）：把最终 180 个已通网的铜（2710 对象）注入快照作保护障碍，对剩余 2 网以 3,000,000 states 补布；2 网仍在 0.6s 内 `unreachable`（焊盘被已布铜的 Clearance 包完全密封），无可行路径，按手册标记跳过，不制造混乱走线。

## 3. 布通率与几何指标（最终 plan.json）

| 指标 | 数值 |
|---|---|
| 目标网数 | 182 |
| 成功规划网数 | **180** |
| 未布通（留待用户处理） | **2** |
| 成功率 | **98.9%** |
| 走线段数 | 2449 |
| 过孔数 | 261 |
| 走线总长 | 303924.5 mil |
| H/V/45° 合规率 | **100%**（H 832 / V 427 / 45° 1190；非标准角 0） |
| 层分布（Layer 索引） | L0 809 / L1 854 / L2 293 / L3 266 / L4 130 / L5 97（对应物理层 1/2/15/16/17/18） |

plan.json 自检 **PASS**：JSON 数组、180 项，每项 `{"net","width":10,"lines":[{"Layer","X1","Y1","X2","Y2"}],"vias":[[x,y]],"failed":false}`；无重复网；不含 `GND`/`+5V`/`+VLED`；不含 needs.json 之外的网；所有端点落在 outline.bbox 内（越界 0）；Layer 索引全在 0..5。

## 4. 失败网清单（2 网，留待用户处理）

| 网名 | 原因 |
|---|---|
| /B09_S09_FC2/FC_NEURON_EN | unreachable（保护障碍恢复遍中以 3M states 复验仍不可达，焊盘被已布铜 Clearance 包密封） |
| /B09_S09_FC2/FC_NW7 | unreachable（同上） |

首遍另有 6 网失败（`/B09_S09_FC2/FC_INDEX6`、`/B09_S09_FC2/FC_MX1_5`、`/B09_S09_FC2/FC_N400_3`、`/B09_S09_FC2/FC_N400_C0`、`/B09_S09_FC2/FC_W_ADDR2`、`FC2_SAT_FLAG`），经难网优先第二遍**全部布通**，未列入最终失败清单。第三遍失败网（`/B09_S09_FC2/FC_NEURON3`、`/B09_S09_FC2/FC_NW0`、`/B09_S09_FC2/FC_W_ADDR6`、`FC2_ACC31`）随第三遍方案一并弃用。

## 5. 电源网处理

按铁律 3/11，`GND` / `+5V` / `+VLED` 一律不碰：未生成 `power_plan.json`，未铺铜、未 power-plane、未 via-stitch、未给电源网造任何铜/过孔。电源网由用户在 EDA GUI 手动处理，其 Connection Error 不判本规划 FAIL。

## 6. 异常与处置记录

1. 快照既有铜为 0，无保护障碍可继承，全部 182 目标网从零起布。
2. 首遍 6 个 `unreachable` 失败并非真实几何封堵——把它们前置后 6/6 布通（与 B08-5_FC1 的通道抢占现象一致）；据此采用难网优先作为最终方案。
3. 未使用手册允许的 `--rounds 3` rip-up：大板多轮 rip-up 常超时/净损失，违反「单网超时即跳过」铁律，故全程 `--rounds 0`。
4. 第三遍前置 8 网导致原已通的 `FC_NEURON3` 等 4 网失败（净损失），已弃用该方案，保留 180 网方案。
5. 恢复遍证实最终 2 个失败网在已布铜保护下无合法 5 mil 网格路径，属真实密封，按铁律 13 标记「留待用户处理」并跳过。
6. 固定对象（排针 J、板框 layer 11、LED/Q/R/RP）零变动——本规划只输出目标信号网走线坐标，不含任何器件/板框改动。
7. 本报告为离线坐标规划，尚未经 plan-apply / 重新导出 DRC 复核（该步骤属阶段 3 应用代理，本代理严禁碰 EDA）。

## 7. 产物

- `tools/routing_batch/plans/B09-5_FC2/plan.json`（必需，180 网手动走线坐标，格式自检通过）
- `tools/routing_batch/plans/B09-5_FC2/report.md`（本报告）
- `tools/routing_batch/plans/B09-5_FC2/needs.json`（182 目标网，最终难网优先顺序）
- `tools/routing_batch/plans/B09-5_FC2/needs_original_order.json`、`needs_pass3.json`、`needs_recovery.json`（订单留档/中间产物）
- `tools/routing_batch/plans/B09-5_FC2/_pass1_failed_nets.json`、`_pass2_failed_nets.json`（失败网留档）
- `tools/routing_batch/plans/B09-5_FC2/plan_pass1.json`、`plan_pass2_hardfirst.json`、`plan_pass3.json`、`_recovery_plan.json`（各遍中间产物；最终采用 pass2）
- `tools/routing_batch/plans/B09-5_FC2/route.log`、`route_pass2.log`、`route_pass3.log`、`recovery.log`（离线求解原始日志）
- `tools/routing_batch/plans/B09-5_FC2/_aug_board.json`（恢复遍注入已布铜的中间快照）
