# B03-4_MEMORY 离线信号网布线规划报告

日期：2026-11-24
阶段：第 3 步（单板离线规划），仅处理 B03-4_MEMORY 一块 PCB，完成后结束。
工程目录：`D:\Document\tempPrj\74Series-CNN`

## 1. 铁律遵守情况

- 全程**未访问 EDA**：未访问 localhost，未运行任何 easyeda 子命令，未 kill/启动 lceda-pro。
- 仅使用纯离线 Python 脚本：`tools/routing_batch/route_targeted.py`（基于 `tools/B06_batch/route_b062/manual_router2.py` 的 5 mil 网格 A*，6 层，H/V/45°，含过孔）。
- 未使用 `autoroute` / `route-short` / 任何 GUI 自动布线。
- 只处理信号网；未铺铜、未建 plane、未做 via-stitch；未触碰 GND / +5V / +VLED。
- 排针 J、板框(layer 11)、LED/Q/R/RP 均无任何坐标/层/连线变更。
- 已布通网络的铜全部作为保护障碍注入：共保护 **122 个网络 / 898 个铜对象**（845 lines + 53 vias）。
- 单网预算控制：1.5M 状态首轮 → 3M 状态重试；确认不可达后即标记跳过，未制造混乱走线、未引入 Clearance 违规。

## 2. 目标网清单（来自 board_index.json 的 signal_nets）

B03-4_MEMORY 基线：信号网未连接点 **10**，Clearance 0，Netlist Error 1（基线既有，非布线引入）。

| # | 网名 | 焊盘数 | 坐标（mil，y 向下为负） |
|---|---|---|---|
| 1 | `/B03_S04_MEMORIES/MADDR16` | 3 | U4024.2 (555.5,-2840)、U4033.18 (1510,-1920)、R4033.2 (3420,-1037) |
| 2 | `/B03_S04_MEMORIES/MADDR17` | 3 | U4024.4 (555.5,-2640)、U4033.17 (1510,-1820)、R4035.2 (3420,-915) |
| 3 | `POOL2_MEM_NCE_OUT` | 4 | J20204.58 (45,-370)、U4054.1 (970,-1697)、U4054.19 (670,-1597)、R4027.2 (3420,-793) |

板框 bbox：minX=-5, minY=-3233.3465, maxX=3942.0079, maxY=5。

## 3. 规划执行与结果

### 3.1 执行命令（全部纯离线）

```
python -I tools/routing_batch/route_targeted.py \
  --board tools/routing_batch/data/B03-4_MEMORY.json \
  --needs tools/routing_batch/plans/B03-4_MEMORY/needs.json \
  --out  tools/routing_batch/plans/B03-4_MEMORY/plan.json \
  --rounds 3 --max-states 1500000 --verbose

# 首轮全部失败后，按手册+重试指引放大预算复核：
python -I tools/routing_batch/route_targeted.py ... \
  --out tools/routing_batch/plans/B03-4_MEMORY/plan_retry.json \
  --rounds 1 --max-states 3000000 --verbose
```

### 3.2 结果汇总

| 指标 | 结果 |
|---|---|
| 目标网数 | **3** |
| 成功布通网数 | **0** |
| 失败网数 | **3**（全部标记「留待用户处理」） |
| 首轮（1.5M 状态） | 3/3 FAIL:budget（搜索空间耗尽，未穷尽） |
| 重试（3M 状态） | 3/3 FAIL:unreachable（搜索空间穷尽，确认无可行路径） |
| plan.json | JSON 数组 `[]`，格式合法（无 GND/+5V/+VLED、无 needs.json 之外的网） |
| power_plan.json | 未生成（电源网按铁律由用户手动处理） |

### 3.3 失败网清单

| 网名 | 首轮原因 | 重试原因 | 结论 |
|---|---|---|---|
| `/B03_S04_MEMORIES/MADDR16` | budget (1.5M) | unreachable (3M) | 留待用户处理 |
| `/B03_S04_MEMORIES/MADDR17` | budget (1.5M) | unreachable (3M) | 留待用户处理 |
| `POOL2_MEM_NCE_OUT` | budget (1.5M) | unreachable (3M) | 留待用户处理 |

## 4. 根因分析（纯离线几何诊断）

为区分「预算不足」与「真实不可达」，对每网做了正确施加过孔间隙约束的 BFS 连通域洪泛（使用同一 Router 的 pad/铜/过孔掩膜）：

- 各网左侧焊盘之间**互相可达**：
  - MADDR16 / MADDR17：U4024 ↔ U4033 可达（洪泛 35–41 万节点）。
  - POOL2_MEM_NCE_OUT：J20204 ↔ U4054.1 ↔ U4054.19 全部可达。
- 但右侧电阻焊盘与左侧网络**不在同一连通域**：
  - R4033（MADDR16）：所在连通域仅 **30 节点**，**可放过孔位置 0 个**；围困它的已布通铜来自 `$2N1436`（R4033.1→Q19.1，layer 2）与 `$2N1433`（LED_MADDR16.2→R4032.2，layer 2/16）。
  - R4035（MADDR17）：连通域仅 **10 节点**，过孔位置 0 个；围困铜 `$2N1442`。
  - R4027（POOL2_MEM_NCE_OUT）：连通域仅 **7 节点**，过孔位置 0 个；围困铜 `$2N1418`。
- 这些围困网络均为**已完全布通的固定 LED/Q/R 模块连线**，按铁律必须作为保护障碍，不可穿越、不可拆改；焊盘 pocket 内又无任何可放过孔的位置，无法换层逃逸。
- 因此在「固定对象零变动 + 已布通铜保护 + 5.98mil Clearance 不违规」的约束下，这 3 个网在几何上**不存在**从右侧电阻焊盘引出的 H/V/45° 通道，属于真实不可达，而非单纯搜索预算不足。

说明：诊断还发现左侧焊盘之间存在可达子路径，但只布子路径无法连通整网（右侧电阻仍悬空），且会新增悬空铜箔阻塞用户后续手动布线，故按手册未产出部分走线。

## 5. 走线角度合规率

plan.json 未包含任何走线段，故无角度统计。所用离线路由器仅使用 H/V/45° 八方向网格（步长 5 mil），无任意角度段；无需非标准角度说明。

## 6. 电源网处理

GND / +5V / +VLED 全部未触碰，未生成 power_plan.json，未造任何铜/过孔/铺铜，按铁律 3/11 交用户手动处理。

## 7. 异常

- `Netlist Error = 1` 为基线既有（PCB 与原理图原有差异），非本规划引入。
- 首轮 1.5M 状态预算不足（budget），重试 3M 后得到确定性 unreachable 结论；两轮产物均为空 plan，见 `route_run.log` / `route_retry.log`。
- 本次规划期间有其他板的离线路由进程并行运行，CPU 争用导致单轮耗时偏长，但不影响结论。
- 全程无 EDA 访问、无 Clearance 违规、无固定对象变动。

## 8. 建议（交用户/主控）

这 3 个网需要在 EDA 中人工处理：由于右侧 R4033/R4035/R4027 的焊盘已被相邻固定模块铜箔封死，建议在 GUI 中从这些电阻焊盘向外手动引出（必要时局部调整已布模块连线的引出角度），或确认是否接受其保持未连接。AI 在遵守固定对象与保护障碍铁律的前提下无法完成。

## 9. 产物路径

- `tools/routing_batch/plans/B03-4_MEMORY/needs.json`
- `tools/routing_batch/plans/B03-4_MEMORY/plan.json`（`[]`，合法 JSON 数组）
- `tools/routing_batch/plans/B03-4_MEMORY/report.md`（本文件）
- `tools/routing_batch/plans/B03-4_MEMORY/route_run.log`、`route_retry.log`（过程留档）
- `tools/routing_batch/plans/B03-4_MEMORY/plan_retry.json`（高预算复核产物，同为 `[]`）
