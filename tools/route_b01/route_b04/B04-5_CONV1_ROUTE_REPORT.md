# B04-5_CONV1 六层信号布线报告（2026-11-23）

- 工程：`74CNN-BRD`，PCB doc `4f27caeb9456f979`（板内名 `PCB21`）
- 初始窗口：`fed73049-ffb2-4ff4-bd7a-313d6aede151`；EDA 卡死恢复后窗口：`9a5a7802-366e-4ad9-bad4-e51182e5ff07`
- 全部命令显式 `--window` + `--doc`；网名含 `/`，全程 `MSYS_NO_PATHCONV=1`
- 基线快照：`B04-5_CONV1_before.json`（fresh dump，含 copper）
- 最终快照：`B04-5_CONV1_final.json`（save → doc reload → fresh dump）
- 原生 DRC 留档：`B04-5_CONV1_final_drc.json`；独立复核：`B04-5_CONV1_final_drc_window2.json`

## 1. 基线（fresh dump + 原生 DRC）

- 铜层数：**2**
- 元件：**106/106 全部在板内**，无越界（无 B02 类异常）
- 走线/过孔/铺铜：**lines=0 / vias=0 / pours=0 / poured=0 / regions=0 / fills=0**（零走线）
- 板框 bbox：`{"minX": -5, "minY": -3233.3465, "maxX": 3942.0078999999996, "maxY": 5}`
- 丝印：319 条
- 原生 DRC：`counts={"Connection Error": 587, "Netlist Error": 1}`；信号网未连接 **162 网 / 413 点**；电源未连接 174 点；**Clearance=0**

## 2. 升 6 层

- `pcb stackup set --layers 6`（内层默认 SIGNAL，未指定 `--plane`，未铺电源平面）
- save → doc reload 后 `pcb layers` 回读 `copperLayerCount=6`，信号铜层 id = **1, 2, 15, 16, 17, 18**（全部 layerStatus=1 激活），其余内层未启用

## 3. 信号布线执行

- 方法：`pcb autoroute --optimize completion --layers 1,2,15,16,17,18`，显式 `--ignore-net GND --ignore-net +5V --ignore-net +VLED`；**未动任何元件/板框/排针/丝印**。
- 分批：**162 个信号网按 6 网/批共 27 批**；每批 `autoroute → save → doc reload → pcb drc --json` 并门禁 Clearance=0。
  - 门禁失败批次：**0**；27 批 Clearance 全部为 0，无超时、无 fix 重布。
  - 路由净耗时约 1762s（29.4 分钟）。
- 异常：第 7 批后 EDA 卡死（`windows=[]`），按铁律用 `tools/eda_recover.py --recover --doc 4f27caeb9456f979` 恢复；恢复后重新确认窗口为新 id，并验证 dump/save/reload/DRC 均可用后，从批次 7 续跑至 26。卡死未对已完成的走线与 Clearance 造成影响。
- retry：12 网 / 35 点按单网预算 100s 补布，**12 网全部布通**（RESET_N、MEM_DONE、C1_RQ_BUSY1、C1_BUSY、MEM_NCE、C1_WAIT_B_N、C1_ACC12、C1_ACC16、C1_BUSY_N、MEM_BUSY、MEM_NOE、MEM_NWE），耗时 810.8s；全程 Clearance=0。
- 全程约 50 分钟，满足 **1–1.5 小时时间上限**；未使用 route-short、未铺铜、未做 via-stitch/pour-rebuild。

## 4. 信号前后对比

| 指标 | 基线 | 最终 | 结论 |
|---|---|---|---|
| 铜层数 | 2 | **6** | ✓ |
| Connection Error（总） | 587 | **174** | ↓413（仅剩电源网，按规则不计入验收） |
| 信号网未连接点 | 413 | **0** | ↓413 |
| 未布通信号网数 | 162 | **0** | 全部布通 |
| **Clearance Error** | 0 | **0** | ✓ |
| 走线 / 过孔 | 0 / 0 | **1782 / 84** | — |
| 使用铜层 | — | **1,2,15,16,17,18** | 6 层全用 |
| 走线角度 | — | **H 588 / 45° 910 / V 284** | 全为 H/V/45°，无其它角度 |
| 线宽 | — | 10 mil（1782 段） | 一致 |
| pours / poured / regions / fills | 0/0/0/0 | **0/0/0/0** | ✓ |
| 元件（106 件全字段） | 基线 | **0 处差异** | ✓ |
| 板框 bbox | 基线 | **完全一致** | ✓ |
| 丝印（内容哈希） | 319 | **319，哈希一致** | ✓ |
| 规则 rules | 基线 | **哈希一致** | ✓ |
| saved（save → doc reload → fresh readback） | — | **true** | ✓ |

最终 `pcb check`：`clearance=0`、`acuteAngles=0`、`nonOrthogonal=0`、`danglingEnds=0`、`trackOverPad=0`、`errors=0`；`passed=false` 由预存的 174 处电源未连接与 1 处 Netlist Error 引起，二者均不计入本任务硬指标。

## 5. 未布通清单

**无**。信号网全部布通；`B04-5_CONV1_leave_to_user.json` 为 `{}`，无需留待用户处理的信号网。

## 6. Clearance=0 现场证据

- 27 个批次 DRC 留档 `B04-5_CONV1_batch_NN_drc.json` 均无 Clearance Error（0 门禁失败）。
- 最终原生 DRC `B04-5_CONV1_final_drc.json`：`counts={"Connection Error": 174, "Netlist Error": 1}`，无 Clearance Error 键，`clearance_violation_rows=0`。
- 独立复核 `B04-5_CONV1_final_drc_window2.json`：同上，Clearance=0。

## 7. 结论

六层信号布线完成，硬指标全绿：Clearance=0 + 原始 final_drc.json 留档 + pours=0 + 元件/板框/丝印零变动 + saved=true；信号网 162→0 未布通。电源网（GND/+5V/+VLED）未布通不计入验收，未铺铜。
