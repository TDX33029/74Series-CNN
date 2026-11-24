# B06-1_CONV2 单板离线信号布线报告

日期：2026-11-24
板名：B06-1_CONV2（uuid 1065a48992fe514e）
模式：第 3 步纯离线规划；**未运行任何 EDA 命令**——未访问 localhost，未运行任何连接编辑器的 easyeda 子命令（含 route solve / route check），未运行 autoroute / route-short，未 kill/启动 lceda-pro。全部走线坐标由 `tools/routing_batch/route_targeted.py`（离线 5 mil 网格 A*）算出。

## 1. 输入与约束

- 板快照：`tools/routing_batch/data/B06-1_CONV2.json`（109 个元件，2588 条已有铜线，202 个过孔）。
- 目标网来源：`tools/routing_batch/data/board_index.json` → B06-1_CONV2.signal_nets（signal_unconnected=66，排除电源网后含未连接点的 28 个信号网）。
- 板框 bbox：minX=-5, minY=-3233.3465, maxX=3942.0079, maxY=5。
- 固定对象（排针 J、板框 layer 11、LED/Q/R/RP）：零变动；plan 仅含目标网的 lines/vias，不含任何元件或板框坐标。
- 电源网 GND / +5V / +VLED：未规划、未铺铜、未造过孔（按铁律 11 交用户手动处理）。
- route_targeted 已把「已完全布通网络的铜」设为保护障碍（seeded 2770 个铜对象、保护 203 个网），只对 28 个目标网重布。

## 2. 目标网与结果

目标网数 **28**，成功 **25**，失败 **3**（失败网标记「留待用户处理」）。

全部 25 个成功网的布线来源均为 `route_targeted`（离线 A*）。

| 目标网 | 焊盘数 | 结果 | 走线数 | 过孔数 | 长度(mil) | 来源 |
|---|---|---|---|---|---|---|
| C2_A3_3 | 4 | 成功 | 72 | 8 | 7980.6 | route_targeted |
| C2_B2_2 | 5 | 失败（留待用户处理） | 0 | 0 | 0 | route_targeted（1.5M / 3M 均 unreachable） |
| C2_B2_3 | 5 | 成功 | 65 | 5 | 6224.9 | route_targeted |
| C2_B2_4 | 5 | 成功 | 70 | 6 | 10141.8 | route_targeted（round 1 rip-up 后布通） |
| C2_B2_D3 | 2 | 成功 | 53 | 4 | 3185.5 | route_targeted |
| C2_B2_D4 | 2 | 成功 | 23 | 3 | 2308.2 | route_targeted（round 1 rip-up 后布通） |
| C2_B2_D5 | 2 | 成功 | 12 | 1 | 2731.3 | route_targeted |
| C2_P4_8 | 2 | 成功 | 23 | 4 | 2476.5 | route_targeted |
| C2_P4_9 | 2 | 成功 | 20 | 4 | 2261.4 | route_targeted |
| C2_P4_10 | 2 | 失败（留待用户处理） | 0 | 0 | 0 | route_targeted（1.5M / 3M 均 unreachable） |
| C2_S34_4 | 2 | 成功 | 40 | 2 | 5087.0 | route_targeted |
| C2_S34_5 | 2 | 成功 | 54 | 7 | 7235.5 | route_targeted |
| C2_S34_6 | 2 | 成功 | 45 | 4 | 5051.1 | route_targeted |
| C2_S34_7 | 2 | 成功 | 49 | 5 | 6995.2 | route_targeted |
| C2_S34_8 | 2 | 成功 | 32 | 4 | 2099.3 | route_targeted |
| C2_S34_9 | 2 | 成功 | 12 | 1 | 1662.5 | route_targeted |
| C2_S34_10 | 2 | 成功 | 14 | 2 | 1533.1 | route_targeted |
| C2_S34_11 | 2 | 成功 | 16 | 2 | 1351.5 | route_targeted |
| C2_S34_12 | 2 | 成功 | 36 | 4 | 3959.3 | route_targeted |
| C2_S34_13 | 2 | 成功 | 11 | 3 | 3929.1 | route_targeted |
| C2_S34_14 | 2 | 失败（留待用户处理） | 0 | 0 | 0 | route_targeted（1.5M / 3M 均 unreachable） |
| C2_S34_15 | 2 | 成功 | 51 | 6 | 4057.6 | route_targeted |
| C2_S34_16 | 3 | 成功 | 11 | 0 | 2483.4 | route_targeted |
| C2_S34_C0 | 2 | 成功 | 51 | 4 | 7172.3 | route_targeted |
| C2_S34_C1 | 2 | 成功 | 31 | 3 | 5178.1 | route_targeted |
| C2_S34_C2 | 2 | 成功 | 37 | 4 | 3522.9 | route_targeted |
| C2_S34_C4 | 2 | 成功 | 16 | 2 | 1274.3 | route_targeted |
| C2_S34_X1 | 2 | 成功 | 4 | 1 | 177.8 | route_targeted |

（表中网名省略前缀 `/B06_S08_CONV2/`；plan.json 中为完整网名。）

合计：成功 25 网，**848 条走线，89 个过孔，总长 100080.3 mil**。层分布：Layer0=386、Layer1=306、Layer2=48、Layer3=41、Layer4=56、Layer5=11（对应实物层 [1,2,15,16,17,18]）。

## 3. 角度合规

- 848/848 段为 H/V/45°，合规率 **100%**；无非标准角度段，无需理由说明。
- 网格 5 mil，走线宽 10 mil；Layer 索引 0..5 对应实物层 [1,2,15,16,17,18]。

## 4. 失败网与原因（留待用户处理）

1. **`/B06_S08_CONV2/C2_B2_2`**（5 焊盘：U8067.17 @ (1009.7,-2433.8)、U8070.11 @ (623.1,-1057.7)、U8076.10 @ (3039.1,-1768.7)、U8082.8 @ (2419.1,-650.5)、U8083.8 @ (2419.1,-2117.2)）
   - 主规划 `--max-states 1500000` → `unreachable`；重建等价状态后 `--max-states 3000000` → 仍 `unreachable`。
2. **`/B06_S08_CONV2/C2_P4_10`**（2 焊盘：U8085.13 @ (2951.1,-1617.2) ↔ U8092.15 @ (1414.0,-2690.2)）
   - 主规划 → `unreachable`；3M 状态复跑 → 仍 `unreachable`。
3. **`/B06_S08_CONV2/C2_S34_14`**（2 焊盘：U8093.13 @ (3410.0,-2021.6) ↔ U8097.15 @ (230.0,-3009.1)）
   - 主规划 → `unreachable`；3M 状态复跑 → 仍 `unreachable`。

诊断：三网均为贯穿全板的长距离总线（焊盘跨 x≈230..3410、y≈-650..-3009），需在已被「已布通网络保护铜 + 固定焊盘」占满的密集卷积走线区中穿越。`route_targeted` / `manual_router2` 在全部 6 层、8 方向及合法过孔条件下穷尽可达状态仍到不了目标焊盘，属 `unreachable`（非预算耗尽），加大 max-states 无效。3 轮 rip-up 重试亦未能收敛（见第 7 节）。

按手册铁律 5 与 13，这三网**标记「留待用户处理」并跳过**，不死磕、不制造混乱走线、不引入 Clearance 违规。三网在原始板快照中 copper lines=0、vias=0，未对既有铜作任何改动。

## 5. 电源网说明

GND / +5V / +VLED 未做任何处理：无 pour、无 plane、无 via-stitch、无电源网走线；**不生成 `power_plan.json`**。按铁律 11，电源网 Connection Error 属用户手动铺设范围，不计入本次布线失败。

## 6. 自检

- `plan.json` 为 JSON 数组，25 项；每项含 `net` / `width=10` / `lines` / `vias` / `failed=false`，Layer 均在 0..5，坐标全部落在 outline.bbox 内（越界点 0）。
- 不含 GND/+5V/+VLED；不含 needs.json 之外的网络。
- 角度合规 848/848 = 100% H/V/45°。
- 独立几何复验（`tools/B06_batch/route_b062/verify_plan.py`，纯离线）：
  `plan nets: 25 / tracks: 848 / vias: 89 / violations: {} / connectivity failures: 0 / RESULT PASS`（退出码 0）。
  即 track-pad、via-pad、track-track、track-via、via-via、板边距、角度、逐网连通性均无违规。
- 执行纯离线：`python -I tools/routing_batch/route_targeted.py`，未调用任何 EDA 接口。

## 7. 异常

- **失败网集合在 rip-up 轮次中发生漂移**：pass1 的 3 个失败网为 C2_B2_4 / C2_B2_D4 / C2_P4_10；经 3 轮 rip-up（拆掉最多 6 个已布目标网让路、再重布）后，C2_B2_4 与 C2_B2_D4 被救回，但 C2_B2_2 与 C2_S34_14 在重布阶段变为不可达，最终失败集合为 C2_B2_2 / C2_P4_10 / C2_S34_14。这是 `route_driver` 的 `remove_net()` 对已布通网络保护铜不可拆（保护集合不可逆）导致的正常现象；强行拆改会违反「已布通网络作保护障碍 / 固定对象零变动」铁律。
- 对 3 个最终失败网做了等价条件的定向复跑（保护集与种子与主规划一致，并先把 25 个成功网的铜提交为障碍，`--max-states 3000000`）：三网仍全部 `unreachable`，故 `plan_retry.json` 与 `plan.json` 内容相同（25 网），未新增可并网的路径。按手册「单网预算 10–15 分钟，超时即跳过」放弃继续尝试。
- 未使用 `easyeda pcb route solve / check`：这三网为跨全板长距离总线，而 route solve 仅支持 TOP/BOTTOM 单层零过孔，覆盖不到；且本任务要求不运行任何 EDA 命令，故一律未调用。
- 无其它异常。

## 8. 交付物

- `tools/routing_batch/plans/B06-1_CONV2/plan.json`（必需，已生成并通过自检与独立复验）
- `tools/routing_batch/plans/B06-1_CONV2/report.md`（本文件）
- `tools/routing_batch/plans/B06-1_CONV2/needs.json`
- 留档：`route_run.log`、`retry.log`、`plan_retry.json`、`verify.log`、`verify_report.json`
