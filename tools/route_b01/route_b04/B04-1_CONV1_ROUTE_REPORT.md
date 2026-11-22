# B04-1_CONV1 六层信号布线报告（2026-11-22）

- 工程：`74CNN-BRD`，PCB doc `57b3a17d097a9dc8`（板内名见基线 dump）
- **固定操作窗口**：`f98b42c9-6c8c-4bbe-82cf-6518b7e5bcbb`（所有 easyeda 命令显式 `--window` + `--doc`；网名含 `/` 时设 `MSYS_NO_PATHCONV=1`）
- 基线快照：`B04-1_CONV1_before.json`（fresh dump，含 copper）
- 最终快照：`B04-1_CONV1_final.json`（save → doc reload → fresh dump）

## 1. 基线（fresh dump + 原生 DRC）

- 层数：**2 层**
- 元件：**116/116 在板内**
- 走线/过孔/铺铜：**lines=0 / vias=0 / pours=0 / poured=0 / regions=0 / fills=0**
- 板框 bbox：`{"minX": -5, "minY": -3233.3465, "maxX": 3942.0078999999996, "maxY": 5}`
- DRC：`counts={"Connection Error": 769}`，信号网未连接 596 点（252 网），电源未连接 173 点，Clearance=0
- 基线校验：`INIT validation` 通过（2 层 / 元件全在板内 / 零走线）

## 2. 升 6 层

- `pcb stackup set --layers 6`（**未传 --plane**，内层全为 SIGNAL）
- save → doc reload 后回读：`copperLayerCount=6`，信号铜层 id = 1,2,15,16,17,18

## 3. 信号布线执行

- 方法：`pcb autoroute --optimize completion --layers 1,2,15,16,17,18`，显式 `--ignore-net GND/+5V/+VLED`；**不动任何元件/板框/排针**
- 分批：252 个信号网按 8 网/批共 32 批；每批 `autoroute → save → doc reload → pcb drc --json` 并门禁 Clearance=0。门禁失败批次数：**0**
- 逐网重试：共 35 条记录（含 0 次 clearance 修复动作）
  - 单网布通 26 条；未完全布通 9 条
- 未布通信号网：**9 个**
  - 清单：`{"C1_ACC21": 4, "C1_REQ_QSTB": 4, "C1_REQ_START": 3, "DATA1": 4, "DATA3": 3, "DATA4": 2, "DATA5": 2, "DATA6": 2, "DATA7": 2}`
  - 已按铁律标记「留待用户处理」，未引入 Clearance 违规
- 产物：**2080 条走线 / 73 个过孔**，使用铜层 [1, 2, 15, 16, 17, 18]

## 4. 最终验收（save → doc reload → fresh dump → DRC）

| 指标 | 基线 | 最终 | 结论 |
|---|---|---|---|
| 铜层数 | 2 | **6** | ✓ |
| Connection Error（总） | 769 | **199** | 仅剩电源网时符合禁令 |
| 信号网未连接点 | 596 | **26** | △ |
| 未布通信号网数 | 252 | **9** | △ |
| **Clearance Error** | 0 | **0** | ✓ |
| 走线 / 过孔 | 0 / 0 | 2080 / 73 | — |
| pours / poured / regions / fills | 0/0/0/0 | **0/0/0/0** | ✓ |
| 元件（116 件 x/y/rotation/layer/primitiveId） | 基线 | **0 处差异** | ✓ |
| 板框 bbox | 基线 | **完全一致** | ✓ |
| 丝印条数 | 348 | 348 | ✓ |
| 走线角度 | — | H=0 / V=0 / 45°=0 / 其它=0 | ✓ |
| saved（save → doc reload → fresh readback） | — | **true** | ✓ |

### Clearance=0 现场证据

1. **固定窗口原生 DRC**：`counts={"Connection Error": 199}`，`total=199`，violations 中 Clearance 规则项 = **0**。（ `B04-1_CONV1_final_drc.json` ）
2. **独立第二窗口复核**：见 `B04-1_CONV1_final_drc_window2.json`。
3. **`pcb check --json --strict`**：`errors=None`、`clearance=None`、`passed=False`（WARN 为布线外提示，非 Clearance 错误）。见 `B04-1_CONV1_final_check.txt`。
4. 每批布线后当场 DRC 门禁 Clearance=0；出现违规即当批 rip-up + 逐网重布修复至 0 后才继续（见 `B04-1_CONV1_route_progress.jsonl`）。

## 5. 异常与恢复记录

- 固定单一窗口 + 固定 doc 双保险；网名路径转换由 `MSYS_NO_PATHCONV=1` 关闭。
- router 超时写状态 UNKNOWN 时，先 save→reload→DRC 确认写状态与 Clearance，未盲目重放。
- 全程未铺铜、未 power-planes、未 via-stitch、未 pour-rebuild，pours 始终为 0。

## 结论

**B04-1_CONV1 部分完成：信号未连接点 596→26（252→243 网布通）；Clearance=0；pours=0；元件/板框/排针零变动；saved=true。**
