# B04-1_CONV1 信号网离线布线规划报告

- 日期：2026-11-24
- 板名：B04-1_CONV1
- 模式：纯离线规划（未访问 localhost / 未运行任何连接 EDA 的 easyeda 子命令 / 未运行 autoroute、route-short / 未 kill 或启动 lceda-pro）
- 输入快照：`tools/routing_batch/data/B04-1_CONV1.json`
- 目标网来源：`tools/routing_batch/data/board_index.json` → 本板 `signal_nets`（9 个，`signal_unconnected=26`）
- 主规划命令：`python -I tools/routing_batch/route_targeted.py --board ... --needs ... --out ... --rounds 3 --max-states 1500000`

## 一、目标网清单与结果

| # | 目标网 | 结果 | 布线来源 | 走线数 | 过孔数 | 长度(mil) |
|---|---|---|---|---|---|---|
| 1 | C1_ACC21 | **失败（留待用户处理）** | route_targeted（无输出） | — | — | — |
| 2 | C1_REQ_QSTB | 成功 | route_targeted | 39 | 3 | 4636.4 |
| 3 | C1_REQ_START | 成功 | route_targeted | 37 | 1 | 4295.1 |
| 4 | DATA1 | **失败（留待用户处理）** | route_targeted（无输出） | — | — | — |
| 5 | DATA3 | 成功 | route_targeted | 38 | 1 | 4409.7 |
| 6 | DATA4 | 成功 | route_targeted | 13 | 1 | 3357.5 |
| 7 | DATA5 | 成功 | route_targeted | 20 | 0 | 3699.5 |
| 8 | DATA6 | 成功 | route_targeted | 12 | 0 | 3332.7 |
| 9 | DATA7 | 成功 | route_targeted | 8 | 0 | 3395.4 |

汇总：目标网 **9**，成功 **7**，失败 **2**。成功网合计 **167 条走线 / 6 个过孔 / 27126.3 mil**。

## 二、失败网及原因（留待用户处理）

1. **C1_ACC21** — pass1 为 `budget`（1.5M 状态耗尽）；提升到 3M 状态后为 `unreachable`（A* 开放集穷尽）。
2. **DATA1** — 三次尝试均为 `unreachable`。

离线诊断（读快照几何，未碰 EDA）：两网各有一个被既有铜箔围死的底层贴片焊盘：
- C1_ACC21 的 `R31034.2`（x=3467, y=-1281, layer 2），距既有保护铜 `C1_ACC23` 约 7.0 mil、`/B04_S07_CONV1/C1_OUT_DATA6` 约 7.8 mil；
- DATA1 的 `R4004.2`（x=3467, y=-671, layer 2），距 `/B04_S07_CONV1/C1_OUT_DATA6` 约 7.8 mil。

该间距小于 10 mil 线宽 + 6 mil 清障所需通道，A* 无法从焊盘引出，属既有铜箔造成的物理拥塞，非状态预算或网序问题。按铁律 13 标记「留待用户处理」并跳过，不制造违规走线。

已尝试的补救（均失败，日志留档）：
- 主规划 1.5M 状态：7/9；
- 仅 2 个失败网、3M 状态，且把 7 条已规划网作为保护障碍重跑（`route_retry.log`）：0/2；
- 全部 9 网、3M 状态、失败网优先重跑（`route_ordered.log`）：7/9，失败网不变。

## 三、合规与自检

- plan.json 为 JSON 数组，7 项；每项字段严格为 `net/width/lines/vias/failed`，`width=10`，`failed=false`。
- 仅含 needs.json 中的信号网；不含 GND / +5V / +VLED；无重复网。
- 全部坐标（含过孔）落在板框 `outline.bbox` 内：`minX=-5, minY=-3233.3465, maxX=3942.0079, maxY=5`。
- 走线角度：水平 72 / 竖直 12 / 45° 83 / 其它 0 → **H/V/45° 合规率 100%**，无需说明的非标准角度。
- 使用层：Layer 索引 0（PCB 层 1）与 1（PCB 层 2），跨层处用过孔；未使用内层 15/16/17/18。
- 已完全布通的 243 个网络（2151 个既有铜对象）在主规划中作为保护障碍，未重布、未改动。
- 固定对象零变动：plan 只含目标网的走线/过孔坐标，不含排针 J、板框(layer 11)、LED/Q/R/RP 的任何坐标或层信息。

## 四、电源网处理

未生成 `power_plan.json`。GND / +5V / +VLED 按铁律 3/11 全部留给用户手动处理；本规划未铺铜、未建 plane、未做过孔阵列，也未给电源网造任何铜。

## 五、异常

- 无 EDA 操作、无 autoroute / route-short，无异常中断。
- 板基线 DRC `clearance=0`、`Connection Error=199`；本规划只产出离线坐标，实际 DRC 须在阶段 3 应用后由主控独立复核。
- 过程产物（保留作证据）：`needs.json`、`needs_retry.json`、`needs_ordered.json`、`route.log`、`route_retry.log`、`route_ordered.log`；`plan.json` 为最终交付。
