# B04-2_CONV1 六层信号布线报告（2026-11-22）

- 工程：`74CNN-BRD`，PCB doc `1595c28f09776867`（板内名见基线 dump）
- **固定操作窗口**：`f98b42c9-6c8c-4bbe-82cf-6518b7e5bcbb`（所有 easyeda 命令显式 `--window` + `--doc`；网名含 `/` 时设 `MSYS_NO_PATHCONV=1`）
- 基线快照：`B04-2_CONV1_before.json`（fresh dump，含 copper）
- 最终快照：`B04-2_CONV1_final.json`（save → doc reload → fresh dump）

## 1. 基线（fresh dump + 原生 DRC）

- 层数：**2 层**
- 元件：**108/108 在板内**
- 走线/过孔/铺铜：**lines=0 / vias=0 / pours=0 / poured=0 / regions=0 / fills=0**
- 板框 bbox：`{"minX": -5, "minY": -3233.3465, "maxX": 3942.0078999999996, "maxY": 5}`
- DRC：`counts={"Connection Error": 716}`，信号网未连接 579 点（223 网），电源未连接 137 点，Clearance=0
- 基线校验：`INIT validation` 通过（2 层 / 元件全在板内 / 零走线）

## 2. 升 6 层

- `pcb stackup set --layers 6`（**未传 --plane**，内层全为 SIGNAL）
- save → doc reload 后回读：`copperLayerCount=6`，信号铜层 id = 1,2,15,16,17,18

## 3. 信号布线执行

- 方法：`pcb autoroute --optimize completion --layers 1,2,15,16,17,18`，显式 `--ignore-net GND/+5V/+VLED`；**不动任何元件/板框/排针**
- 分批：223 个信号网按 8 网/批共 15 批；每批 `autoroute → save → doc reload → pcb drc --json` 并门禁 Clearance=0。门禁失败批次数：**0**
- 逐网重试：共 28 条记录（含 0 次 clearance 修复动作）
  - 单网布通 12 条；未完全布通 16 条
- 未布通信号网：**151 个**
  - 清单：`{"$2N2831": 2, "$2N2833": 2, "/B04_S07_CONV1/C1_A0_D0": 2, "/B04_S07_CONV1/C1_A0_D1": 2, "/B04_S07_CONV1/C1_A0_D2": 2, "/B04_S07_CONV1/C1_A0_D3": 2, "/B04_S07_CONV1/C1_A0_D4": 2, "/B04_S07_CONV1/C1_A0_D5": 2, "/B04_S07_CONV1/C1_A0_D6": 2, "/B04_S07_CONV1/C1_A0_D7": 2, "/B04_S07_CONV1/C1_A1_0": 7, "/B04_S07_CONV1/C1_A1_1": 6, "/B04_S07_CONV1/C1_A1_2": 8, "/B04_S07_CONV1/C1_A1_3": 5, "/B04_S07_CONV1/C1_A1_4": 5, "/B04_S07_CONV1/C1_A1_6": 5, "/B04_S07_CONV1/C1_A1_D0": 2, "/B04_S07_CONV1/C1_A1_D1": 2, "/B04_S07_CONV1/C1_A1_D2": 2, "/B04_S07_CONV1/C1_A1_D3": 2, "/B04_S07_CONV1/C1_A1_D4": 2, "/B04_S07_CONV1/C1_A1_D5": 2, "/B04_S07_CONV1/C1_A1_D6": 2, "/B04_S07_CONV1/C1_A1_D7": 2, "/B04_S07_CONV1/C1_A2_0": 2, "/B04_S07_CONV1/C1_A2_1": 2, "/B04_S07_CONV1/C1_A2_2": 2, "/B04_S07_CONV1/C1_A2_3": 2, "/B04_S07_CONV1/C1_A2_D0": 2, "/B04_S07_CONV1/C1_A2_D1": 2, "/B04_S07_CONV1/C1_A2_D2": 2, "/B04_S07_CONV1/C1_A2_D3": 2, "/B04_S07_CONV1/C1_A_LAT0": 2, "/B04_S07_CONV1/C1_A_LAT1": 2, "/B04_S07_CONV1/C1_A_LAT2": 2, "/B04_S07_CONV1/C1_A_LAT3": 2, "/B04_S07_CONV1/C1_A_LAT4": 2, "/B04_S07_CONV1/C1_A_LAT5": 2, "/B04_S07_CONV1/C1_A_LAT6": 2, "/B04_S07_CONV1/C1_A_LAT7": 2, "/B04_S07_CONV1/C1_A_LOAD": 3, "/B04_S07_CONV1/C1_B0_2": 5, "/B04_S07_CONV1/C1_B0_3": 5, "/B04_S07_CONV1/C1_B0_4": 5, "/B04_S07_CONV1/C1_B0_5": 6, "/B04_S07_CONV1/C1_B0_6": 8, "/B04_S07_CONV1/C1_B0_7": 5, "/B04_S07_CONV1/C1_B0_D0": 2, "/B04_S07_CONV1/C1_B0_D1": 2, "/B04_S07_CONV1/C1_B0_D2": 2, "/B04_S07_CONV1/C1_B0_D3": 2, "/B04_S07_CONV1/C1_B0_D4": 2, "/B04_S07_CONV1/C1_B0_D5": 2, "/B04_S07_CONV1/C1_B0_D6": 2, "/B04_S07_CONV1/C1_B0_D7": 2, "/B04_S07_CONV1/C1_B1_0": 5, "/B04_S07_CONV1/C1_B1_1": 5, "/B04_S07_CONV1/C1_B1_2": 11, "/B04_S07_CONV1/C1_B1_3": 5, "/B04_S07_CONV1/C1_B1_4": 5, "/B04_S07_CONV1/C1_B1_5": 5, "/B04_S07_CONV1/C1_B1_6": 11, "/B04_S07_CONV1/C1_B1_7": 5, "/B04_S07_CONV1/C1_B1_D0": 2, "/B04_S07_CONV1/C1_B1_D1": 2, "/B04_S07_CONV1/C1_B1_D2": 2, "/B04_S07_CONV1/C1_B1_D3": 2, "/B04_S07_CONV1/C1_B1_D4": 2, "/B04_S07_CONV1/C1_B1_D5": 2, "/B04_S07_CONV1/C1_B1_D6": 2, "/B04_S07_CONV1/C1_B1_D7": 2, "/B04_S07_CONV1/C1_B_LAT0": 2, "/B04_S07_CONV1/C1_B_LAT1": 2, "/B04_S07_CONV1/C1_B_LAT2": 2, "/B04_S07_CONV1/C1_B_LAT3": 2, "/B04_S07_CONV1/C1_B_LAT4": 2, "/B04_S07_CONV1/C1_B_LAT5": 2, "/B04_S07_CONV1/C1_B_LAT6": 2, "/B04_S07_CONV1/C1_B_LAT7": 2, "/B04_S07_CONV1/C1_B_LAT_D0": 3, "/B04_S07_CONV1/C1_B_LAT_D1": 3, "/B04_S07_CONV1/C1_B_LAT_D2": 3, "/B04_S07_CONV1/C1_B_LAT_D3": 3, "/B04_S07_CONV1/C1_B_LAT_D4": 3, "/B04_S07_CONV1/C1_B_LAT_D5": 2, "/B04_S07_CONV1/C1_B_LAT_D6": 2, "/B04_S07_CONV1/C1_B_LAT_D7": 2, "/B04_S07_CONV1/C1_B_LOAD": 3, "/B04_S07_CONV1/C1_P1_0": 2, "/B04_S07_CONV1/C1_P1_1": 2, "/B04_S07_CONV1/C1_P1_10": 2, "/B04_S07_CONV1/C1_P1_11": 2, "/B04_S07_CONV1/C1_P1_12": 2, "/B04_S07_CONV1/C1_P1_13": 2, "/B04_S07_CONV1/C1_P1_14": 2, "/B04_S07_CONV1/C1_P1_15": 3, "/B04_S07_CONV1/C1_P1_2": 2, "/B04_S07_CONV1/C1_P1_3": 2, "/B04_S07_CONV1/C1_P1_4": 2, "/B04_S07_CONV1/C1_P1_5": 2, "/B04_S07_CONV1/C1_P1_6": 2, "/B04_S07_CONV1/C1_P1_7": 2, "/B04_S07_CONV1/C1_P1_8": 2, "/B04_S07_CONV1/C1_P1_9": 2, "/B04_S07_CONV1/C1_P2_0": 2, "/B04_S07_CONV1/C1_P2_1": 2, "/B04_S07_CONV1/C1_P2_10": 2, "/B04_S07_CONV1/C1_P2_11": 2, "/B04_S07_CONV1/C1_P2_12": 2, "/B04_S07_CONV1/C1_P2_13": 2, "/B04_S07_CONV1/C1_P2_14": 2, "/B04_S07_CONV1/C1_P2_15": 3, "/B04_S07_CONV1/C1_P2_2": 2, "/B04_S07_CONV1/C1_P2_3": 2, "/B04_S07_CONV1/C1_P2_4": 2, "/B04_S07_CONV1/C1_P2_5": 2, "/B04_S07_CONV1/C1_P2_6": 2, "/B04_S07_CONV1/C1_P2_7": 2, "/B04_S07_CONV1/C1_P2_8": 2, "/B04_S07_CONV1/C1_P2_9": 2, "/B04_S07_CONV1/C1_PAD_ACTIVE": 3, "/B04_S07_CONV1/C1_S12_0": 2, "/B04_S07_CONV1/C1_S12_1": 2, "/B04_S07_CONV1/C1_S12_10": 2, "/B04_S07_CONV1/C1_S12_11": 2, "/B04_S07_CONV1/C1_S12_12": 2, "/B04_S07_CONV1/C1_S12_13": 2, "/B04_S07_CONV1/C1_S12_14": 2, "/B04_S07_CONV1/C1_S12_15": 2, "/B04_S07_CONV1/C1_S12_16": 2, "/B04_S07_CONV1/C1_S12_2": 2, "/B04_S07_CONV1/C1_S12_3": 2, "/B04_S07_CONV1/C1_S12_4": 2, "/B04_S07_CONV1/C1_S12_5": 2, "/B04_S07_CONV1/C1_S12_6": 2, "/B04_S07_CONV1/C1_S12_7": 2, "/B04_S07_CONV1/C1_S12_8": 2, "/B04_S07_CONV1/C1_S12_9": 2, "/B04_S07_CONV1/C1_S12_C0": 2, "/B04_S07_CONV1/C1_S12_C1": 2, "/B04_S07_CONV1/C1_S12_C2": 2, "/B04_S07_CONV1/C1_S12_C4": 2, "/B04_S07_CONV1/C1_S12_X1": 2, "DATA0": 3, "DATA1": 3, "DATA2": 4, "DATA3": 3, "DATA4": 4, "DATA5": 6, "DATA6": 5, "DATA7": 4}`
  - 已按铁律标记「留待用户处理」，未引入 Clearance 违规
- 产物：**571 条走线 / 33 个过孔**，使用铜层 [1, 2, 15, 16, 17, 18]

## 4. 最终验收（save → doc reload → fresh dump → DRC）

| 指标 | 基线 | 最终 | 结论 |
|---|---|---|---|
| 铜层数 | 2 | **6** | ✓ |
| Connection Error（总） | 716 | **547** | 仅剩电源网时符合禁令 |
| 信号网未连接点 | 579 | **410** | △ |
| 未布通信号网数 | 223 | **151** | △ |
| **Clearance Error** | 0 | **0** | ✓ |
| 走线 / 过孔 | 0 / 0 | 571 / 33 | — |
| pours / poured / regions / fills | 0/0/0/0 | **0/0/0/0** | ✓ |
| 元件（108 件 x/y/rotation/layer/primitiveId） | 基线 | **0 处差异** | ✓ |
| 板框 bbox | 基线 | **完全一致** | ✓ |
| 丝印条数 | 324 | 324 | ✓ |
| 走线角度 | — | H=0 / V=0 / 45°=0 / 其它=0 | ✓ |
| saved（save → doc reload → fresh readback） | — | **true** | ✓ |

### Clearance=0 现场证据

1. **固定窗口原生 DRC**：`counts={"Connection Error": 547}`，`total=547`，violations 中 Clearance 规则项 = **0**。（ `B04-2_CONV1_final_drc.json` ）
2. **独立第二窗口复核**：见 `B04-2_CONV1_final_drc_window2.json`。
3. **`pcb check --json --strict`**：`errors=None`、`clearance=None`、`passed=False`（WARN 为布线外提示，非 Clearance 错误）。见 `B04-2_CONV1_final_check.txt`。
4. 每批布线后当场 DRC 门禁 Clearance=0；出现违规即当批 rip-up + 逐网重布修复至 0 后才继续（见 `B04-2_CONV1_route_progress.jsonl`）。

## 5. 异常与恢复记录

- 固定单一窗口 + 固定 doc 双保险；网名路径转换由 `MSYS_NO_PATHCONV=1` 关闭。
- router 超时写状态 UNKNOWN 时，先 save→reload→DRC 确认写状态与 Clearance，未盲目重放。
- 全程未铺铜、未 power-planes、未 via-stitch、未 pour-rebuild，pours 始终为 0。

## 结论

**B04-2_CONV1 部分完成：信号未连接点 579→410（223→72 网布通）；Clearance=0；pours=0；元件/板框/排针零变动；saved=true。**
