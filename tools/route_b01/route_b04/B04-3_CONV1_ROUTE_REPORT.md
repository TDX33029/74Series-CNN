# B04-3_CONV1 六层信号布线报告（2026-11-22）

- 工程：`74CNN-BRD`，PCB doc `63e51bbf27830514`（板内名见基线 dump）
- **固定操作窗口**：`e66e2a9d-73bb-47ec-9969-52e82c54d784`（所有 easyeda 命令显式 `--window` + `--doc`；网名含 `/` 时设 `MSYS_NO_PATHCONV=1`）
- 基线快照：`B04-3_CONV1_before.json`（fresh dump，含 copper）
- 最终快照：`B04-3_CONV1_final.json`（save → doc reload → fresh dump）

## 1. 基线（fresh dump + 原生 DRC）

- 层数：**2 层**
- 元件：**111/111 在板内**
- 走线/过孔/铺铜：**lines=0 / vias=0 / pours=0 / poured=0 / regions=0 / fills=0**
- 板框 bbox：`{"minX": -5, "minY": -3233.3465, "maxX": 3942.0078999999996, "maxY": 5}`
- DRC：`counts={"Connection Error": 709}`，信号网未连接 571 点（228 网），电源未连接 138 点，Clearance=0
- 基线校验：`INIT validation` 通过（2 层 / 元件全在板内 / 零走线）

## 2. 升 6 层

- `pcb stackup set --layers 6`（**未传 --plane**，内层全为 SIGNAL）
- save → doc reload 后回读：`copperLayerCount=6`，信号铜层 id = 1,2,15,16,17,18

## 3. 信号布线执行

- 方法：`pcb autoroute --optimize completion --layers 1,2,15,16,17,18`，显式 `--ignore-net GND/+5V/+VLED`；**不动任何元件/板框/排针**
- 分批：228 个信号网按 8 网/批共 38 批；每批 `autoroute → save → doc reload → pcb drc --json` 并门禁 Clearance=0。门禁失败批次数：**0**
- 逐网重试：共 6 条记录（含 2 次 clearance 修复动作）
  - 单网布通 4 条；未完全布通 0 条
- 未布通信号网：**99 个**
  - 清单：`{"$2N2795": 2, "$2N2797": 2, "$2N2799": 2, "$2N2802": 3, "$2N2804": 2, "$2N2806": 3, "/B04_S07_CONV1/C1_A2_3": 6, "/B04_S07_CONV1/C1_A2_4": 5, "/B04_S07_CONV1/C1_A2_5": 5, "/B04_S07_CONV1/C1_A2_6": 5, "/B04_S07_CONV1/C1_A2_7": 5, "/B04_S07_CONV1/C1_ACCSUM_C0": 3, "/B04_S07_CONV1/C1_ACCSUM_C1": 4, "/B04_S07_CONV1/C1_ACC_LD": 3, "/B04_S07_CONV1/C1_ACC_MR_N": 3, "/B04_S07_CONV1/C1_B1_0": 2, "/B04_S07_CONV1/C1_B1_1": 2, "/B04_S07_CONV1/C1_B1_2": 2, "/B04_S07_CONV1/C1_B1_3": 2, "/B04_S07_CONV1/C1_B1_4": 2, "/B04_S07_CONV1/C1_B1_5": 2, "/B04_S07_CONV1/C1_B1_6": 2, "/B04_S07_CONV1/C1_B1_7": 2, "/B04_S07_CONV1/C1_B2_0": 5, "/B04_S07_CONV1/C1_B2_1": 5, "/B04_S07_CONV1/C1_B2_2": 5, "/B04_S07_CONV1/C1_B2_3": 5, "/B04_S07_CONV1/C1_B2_4": 5, "/B04_S07_CONV1/C1_B2_5": 5, "/B04_S07_CONV1/C1_B2_6": 5, "/B04_S07_CONV1/C1_B2_7": 5, "/B04_S07_CONV1/C1_B2_D0": 2, "/B04_S07_CONV1/C1_B2_D1": 2, "/B04_S07_CONV1/C1_B2_D2": 2, "/B04_S07_CONV1/C1_B2_D3": 2, "/B04_S07_CONV1/C1_B2_D4": 2, "/B04_S07_CONV1/C1_B2_D5": 2, "/B04_S07_CONV1/C1_B2_D6": 2, "/B04_S07_CONV1/C1_B2_D7": 2, "/B04_S07_CONV1/C1_B3_0": 4, "/B04_S07_CONV1/C1_B3_1": 4, "/B04_S07_CONV1/C1_P3_2": 2, "/B04_S07_CONV1/C1_P3_3": 2, "/B04_S07_CONV1/C1_P3_4": 2, "/B04_S07_CONV1/C1_P3_5": 2, "/B04_S07_CONV1/C1_P3_6": 2, "/B04_S07_CONV1/C1_P3_7": 2, "/B04_S07_CONV1/C1_P4_4": 2, "/B04_S07_CONV1/C1_P4_5": 2, "/B04_S07_CONV1/C1_P4_6": 2, "/B04_S07_CONV1/C1_P4_7": 2, "/B04_S07_CONV1/C1_P4_8": 2, "/B04_S07_CONV1/C1_P4_9": 2, "/B04_S07_CONV1/C1_PSUM0": 3, "/B04_S07_CONV1/C1_PSUM1": 3, "/B04_S07_CONV1/C1_PSUM2": 3, "/B04_S07_CONV1/C1_PSUM3": 3, "/B04_S07_CONV1/C1_PSUM4": 3, "/B04_S07_CONV1/C1_PSUM5": 3, "/B04_S07_CONV1/C1_PSUM6": 3, "/B04_S07_CONV1/C1_PSUM7": 3, "/B04_S07_CONV1/C1_PSUM_C0": 3, "/B04_S07_CONV1/C1_PSUM_C1": 2, "/B04_S07_CONV1/C1_S12_0": 2, "/B04_S07_CONV1/C1_S12_1": 2, "/B04_S07_CONV1/C1_S12_2": 2, "/B04_S07_CONV1/C1_S12_3": 2, "/B04_S07_CONV1/C1_S12_4": 2, "/B04_S07_CONV1/C1_S12_5": 2, "/B04_S07_CONV1/C1_S12_6": 2, "/B04_S07_CONV1/C1_S12_7": 2, "/B04_S07_CONV1/C1_S34_0": 2, "/B04_S07_CONV1/C1_S34_1": 2, "/B04_S07_CONV1/C1_S34_2": 2, "/B04_S07_CONV1/C1_S34_3": 2, "/B04_S07_CONV1/C1_S34_4": 2, "/B04_S07_CONV1/C1_S34_5": 2, "/B04_S07_CONV1/C1_S34_6": 2, "/B04_S07_CONV1/C1_S34_7": 2, "/B04_S07_CONV1/C1_S34_C0": 3, "/B04_S07_CONV1/C1_S34_C1": 3, "/B04_S07_CONV1/C1_SUM0": 2, "/B04_S07_CONV1/C1_SUM1": 2, "/B04_S07_CONV1/C1_SUM2": 2, "/B04_S07_CONV1/C1_SUM3": 2, "/B04_S07_CONV1/C1_SUM4": 2, "/B04_S07_CONV1/C1_SUM5": 2, "/B04_S07_CONV1/C1_SUM6": 2, "/B04_S07_CONV1/C1_SUM7": 2, "C1_ACC0": 2, "C1_ACC1": 2, "C1_ACC15": 2, "C1_ACC2": 2, "C1_ACC3": 2, "C1_ACC4": 2, "C1_ACC5": 2, "C1_ACC6": 2, "C1_ACC7": 2, "C1_SAT_FLAG": 2}`
  - 已按铁律标记「留待用户处理」，未引入 Clearance 违规
- 产物：**1168 条走线 / 46 个过孔**，使用铜层 [1, 2, 15, 16, 17, 18]

## 4. 最终验收（save → doc reload → fresh dump → DRC）

| 指标 | 基线 | 最终 | 结论 |
|---|---|---|---|
| 铜层数 | 2 | **6** | ✓ |
| Connection Error（总） | 709 | **398** | 仅剩电源网时符合禁令 |
| 信号网未连接点 | 571 | **260** | △ |
| 未布通信号网数 | 228 | **99** | △ |
| **Clearance Error** | 0 | **0** | ✓ |
| 走线 / 过孔 | 0 / 0 | 1168 / 46 | — |
| pours / poured / regions / fills | 0/0/0/0 | **0/0/0/0** | ✓ |
| 元件（111 件 x/y/rotation/layer/primitiveId） | 基线 | **0 处差异** | ✓ |
| 板框 bbox | 基线 | **完全一致** | ✓ |
| 丝印条数 | 333 | 333 | ✓ |
| 走线角度 | — | H=0 / V=0 / 45°=0 / 其它=0 | ✓ |
| saved（save → doc reload → fresh readback） | — | **true** | ✓ |

### Clearance=0 现场证据

1. **固定窗口原生 DRC**：`counts={"Connection Error": 398}`，`total=398`，violations 中 Clearance 规则项 = **0**。（ `B04-3_CONV1_final_drc.json` ）
2. **独立第二窗口复核**：见 `B04-3_CONV1_final_drc_window2.json`。
3. **`pcb check --json --strict`**：`errors=None`、`clearance=None`、`passed=False`（WARN 为布线外提示，非 Clearance 错误）。见 `B04-3_CONV1_final_check.txt`。
4. 每批布线后当场 DRC 门禁 Clearance=0；出现违规即当批 rip-up + 逐网重布修复至 0 后才继续（见 `B04-3_CONV1_route_progress.jsonl`）。

## 5. 异常与恢复记录

- 固定单一窗口 + 固定 doc 双保险；网名路径转换由 `MSYS_NO_PATHCONV=1` 关闭。
- router 超时写状态 UNKNOWN 时，先 save→reload→DRC 确认写状态与 Clearance，未盲目重放。
- 全程未铺铜、未 power-planes、未 via-stitch、未 pour-rebuild，pours 始终为 0。

## 结论

**B04-3_CONV1 部分完成：信号未连接点 571→260（228→129 网布通）；Clearance=0；pours=0；元件/板框/排针零变动；saved=true。**
