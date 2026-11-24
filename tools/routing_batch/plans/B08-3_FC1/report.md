# B08-3_FC1 单板离线信号布线报告

日期：2026-11-24
板名：B08-3_FC1（uuid 02934d45a8fe13ce）
模式：第 3 步纯离线规划；**未运行任何 EDA 命令**（未访问 localhost:49620 / 60832，未运行任何连接编辑器的 easyeda 子命令，未运行 autoroute / route-short，未 kill/启动 lceda-pro）。

## 1. 输入与约束

- 板快照：`tools/routing_batch/data/B08-3_FC1.json`（107 个元件，0 条既有铜线，0 个过孔——整板信号网全部未布）。
- 目标网来源：`tools/routing_batch/data/board_index.json` → `B08-3_FC1.signal_nets`（`signal_unconnected=570`，`signal_nets` 共 218 网；DRC 基线 Connection Error=700，全部为电源网+信号网未连接点，Clearance=0）。
- 板框 bbox：minX=-5, minY=-3233.3465, maxX=3942.0079, maxY=5（layer 11 板框零变动）。
- 固定对象（排针 J、板框 layer 11、LED/Q/R/RP）：零变动；plan 仅含目标网的 lines/vias，不含任何元件或板框坐标。
- 电源网 GND / +5V / +VLED：未规划、未铺铜、未造过孔（交用户手动处理）。
- 218 个目标网全部存在于板快照 pad_nets 中（无虚网）；pad 数分布：2 焊盘 164 网、3 焊盘 14 网、4 焊盘 6 网、>4 焊盘 34 网（最多 10 焊盘：`/B08_S09_FC1/FC_SHIFT_EN`）。

## 2. 目标网与结果

目标网数 **218**，成功布线 **140**，失败/留待用户处理 **78**。
所有成功网的布线来源均为 **route_targeted**（`python -I tools/routing_batch/route_targeted.py`，seed 0 个已有铜对象、0 个保护网；5 mil 网格 A*，6 层，H/V/45° + 过孔）。未使用 `route solve` / `route check` 端点对补证（该板为整板未布、多焊盘密集网，非单端点对场景）。

| 指标 | 数值 |
|---|---|
| 成功网数 / 计划项数 | 140 / 140（无重复网） |
| 走线总段数 | 2889 |
| 过孔总数 | 386 |
| 走线总长 | 409647.3 mil |
| H/V/45° 合规率 | 2889/2889 = **100%** |

成功网中代表性大网（按走线数）：`/B08_S09_FC1/FC_S12_C2`（约 50 段）、`/B08_S09_FC1/FC_A1_D5`、`/B08_S09_FC1/FC_P2_4` 等密集 FC 网均有成功布线；`$2N2356`、`$2N2358`、`$2N2359` 等 LED 指示网为短距离 H/V 直连。完整坐标见 `plan.json`。

## 3. 角度合规

- 2889/2889 段为 H/V/45°，合规率 100%；无非标准角度段，无需理由说明。
- 网格 5 mil，层索引 0..5 对应实物层 [1,2,15,16,17,18]。

## 4. 失败网及原因（全部标记「留待用户处理」）

失败网 78 个，分两类原因：

1. **`budget`（9 网）**：A* 在 `--max-states 1500000` 内未找到通路（主要是 LED↔R 指示网的密集区，LED 焊盘位于板最右侧 x≈3895.5，被其它网铜/焊盘包围，搜索预算耗尽）。
2. **`unreachable`（69 网）**：A* 穷尽全部可达节点仍无法抵达目标焊盘——绝大多数是 FC 全连接层密集网（FC_P1_*/FC_P2_*/FC_S12_*/FC_B_LAT* 等）。随着前面网络布线占满 6 层通道，后续多焊盘网的目标焊盘已被其它已布网的铜/焊盘围死，无 Clearance 合法出线通道。这与历史教训一致（B04-2 的 151 个卷积密集网同样不可达，官方 autoroute 需 6–12h 且超时；route-short 会引入 Clearance 违规，已禁用）。

按手册铁律 5 与铁律 13，这些网**标记「留待用户处理」并跳过**，不死磕、不制造混乱走线、不引入 Clearance 违规。失败网清单：

| 失败网 | 原因 | 处理 |
|---|---|---|
| `$2N2390` | budget | 留待用户处理 |
| `$2N2404` | budget | 留待用户处理 |
| `$2N2425` | budget | 留待用户处理 |
| `$2N2432` | budget | 留待用户处理 |
| `$2N2439` | budget | 留待用户处理 |
| `$2N2453` | budget | 留待用户处理 |
| `$2N2474` | budget | 留待用户处理 |
| `$4N185` | budget | 留待用户处理 |
| `/B08_S09_FC1/FC_A0_D7` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_A1_D4` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_B0_1` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_B0_3` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_B0_D0` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_B0_D1` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_B0_D2` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_B1_4` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_B1_6` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_B1_7` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_B1_D3` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_B_LAT3` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_B_LAT4` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_B_LAT5` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_B_LAT6` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_B_LAT7` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_B_LOAD` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_MEM_STAT_NWE` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_P1_11` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_P1_12` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_P1_13` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_P1_14` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_P1_15` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_P1_3` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_P1_4` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_P1_5` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_P1_6` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_P1_7` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_P2_0` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_P2_1` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_P2_10` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_P2_11` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_P2_12` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_P2_13` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_P2_14` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_P2_15` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_P2_2` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_P2_3` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_P2_5` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_P2_6` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_P2_8` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_P2_9` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_PSUM0` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_PSUM1` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_PSUM3` | budget | 留待用户处理 |
| `/B08_S09_FC1/FC_PSUM_C0` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_S12_10` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_S12_11` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_S12_12` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_S12_13` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_S12_15` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_S12_16` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_S12_2` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_S12_4` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_S12_5` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_S12_6` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_S12_8` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_S12_9` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_S12_C1` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_S34_0` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_S34_1` | unreachable | 留待用户处理 |
| `/B08_S09_FC1/FC_SHIFT_EN` | unreachable | 留待用户处理 |
| `CLK` | unreachable | 留待用户处理 |
| `DATA0` | unreachable | 留待用户处理 |
| `DATA1` | unreachable | 留待用户处理 |
| `DATA2` | unreachable | 留待用户处理 |
| `DATA3` | unreachable | 留待用户处理 |
| `DATA5` | unreachable | 留待用户处理 |
| `DATA6` | unreachable | 留待用户处理 |
| `FC1_REQ_QSTB` | unreachable | 留待用户处理 |

## 5. 电源网说明

GND / +5V / +VLED 未做任何处理：无 pour、无 plane、无 via-stitch、无电源网走线；**不生成 `power_plan.json`**。按铁律 11，电源网 Connection Error 属用户手动铺设范围，不计入本次布线失败。

## 6. 自检

- `plan.json` 为 JSON 数组，140 项；每项含 `net` / `width`=10 / `lines` / `vias` / `failed`=false；Layer 索引全部在 0..5；坐标全部落在 outline.bbox 内；无 GND/+5V/+VLED；无 needs.json 之外的网；无重复网。
- 跨网最小同层线间距 20.00 mil；跨网 Clearance 违规（线-线<16 / 过孔-线<23 / 过孔-过孔<30 mil）：线-线 0、过孔-线 0、过孔-过孔 0，合计 **0**。最小过孔-线 26.93 mil、过孔-过孔 33.54 mil。
- 执行纯离线：`python -I tools/routing_batch/route_targeted.py`（seeded 0 铜对象、0 保护网，218 个目标网），未调用任何 EDA 接口。

## 7. 异常

1. **首轮完整命令（`--rounds 3`）的 rip-up 重试阶段超时**：首轮 pass1 在 1932s 完成（140 通 / 78 败），随后 3 轮 rip-up 重试对 78 个失败网反复拆布已通网，单轮耗时 >24 分钟仍未收敛（每个失败网反复以 1.5M 状态重跑），被后台任务总时限强制终止（exit 137），未写出 plan.json。按铁律 5/13 的单网 10–15 分钟预算，该重试不划算，已放弃。
2. **以 `--rounds 0` 确定性重跑 pass1** 写出最终 `plan.json`：结果完全一致（140 通 / 78 败，1934.7s），首轮完整日志留档为 `route_pass1_full.log`，最终运行日志为 `route.log`。`plan.json` 仅含 pass1 的 140 个成功网。
3. 未对该板做更大 `--max-states` 的逐网重跑：本板为整板未布的密集 FC 全连接层，69 个 `unreachable` 网属焊盘被围死的几何不可达，加预算无益；9 个 `budget` 网若单独重跑收益有限且成本过高，按手册「不死磕」处理。
4. 无其它异常。
