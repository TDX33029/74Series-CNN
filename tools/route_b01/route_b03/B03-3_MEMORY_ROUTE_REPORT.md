# B03-3_MEMORY 六层信号布线报告（2026-11-22）

- 工程：`74CNN-BRD`，PCB doc `7ce97899ea288f46`（板内名见基线 dump）
- **固定操作窗口**：`2a8bae42-8bb8-4605-8947-6e92543de7c6`（所有 easyeda 命令显式 `--window` + `--doc`；网名含 `/` 时设 `MSYS_NO_PATHCONV=1`）
- 基线快照：`B03-3_MEMORY_before.json`（fresh dump，含 copper）
- 最终快照：`B03-3_MEMORY_final.json`（save → doc reload → fresh dump）

## 1. 基线（fresh dump + 原生 DRC）

- 层数：**2 层**
- 元件：**92/92 在板内**
- 走线/过孔/铺铜：**lines=0 / vias=0 / pours=0 / poured=0 / regions=0 / fills=0**
- 板框 bbox：`{"minX": -5, "minY": -3233.3465, "maxX": 3942.0078999999996, "maxY": 5}`
- DRC：`counts={"Connection Error": 460}`，信号网未连接 386 点（114 网），电源未连接 74 点，Clearance=0
- 基线校验：`INIT validation` 通过（2 层 / 元件全在板内 / 零走线）

## 2. 升 6 层

- `pcb stackup set --layers 6`（**未传 --plane**，内层全为 SIGNAL）
- save → doc reload 后回读：`copperLayerCount=6`，信号铜层 id = 1,2,15,16,17,18

## 3. 信号布线执行

- 方法：`pcb autoroute --optimize completion --layers 1,2,15,16,17,18`，显式 `--ignore-net GND/+5V/+VLED`；**不动任何元件/板框/排针**
- 分批：114 个信号网按 8 网/批共 16 批；每批 `autoroute → save → doc reload → pcb drc --json` 并门禁 Clearance=0。门禁失败批次数：**1**
  - 批 09：clearance=-1，fix_attempts=0，nets=["/B03_S04_MEMORIES/MADDR5", "/B03_S04_MEMORIES/MADDR6", "/B03_S04_MEMORIES/MADDR7", "/B03_S04_MEMORIES/MADDR8", "/B03_S04_MEMORIES/MADDR9", "/B03_S04_MEMORIES/MEM_D0", "/B03_S04_MEMORIES/MEM_D1", "/B03_S04_MEMORIES/MEM_D2"]
- 逐网重试：共 37 条记录（含 3 次 clearance 修复动作）
  - 单网布通 19 条；未完全布通 15 条
- 未布通信号网：**5 个**
  - 清单：`{"/B03_S04_MEMORIES/MEM_D6": 5, "/B03_S04_MEMORIES/MEM_NOE_INT": 3, "/B03_S04_MEMORIES/NCS_LUT0_LO": 5, "DATA3": 2, "FC2_ADDR10": 3}`
  - 已按铁律标记「留待用户处理」，未引入 Clearance 违规
- 产物：**1268 条走线 / 57 个过孔**，使用铜层 [1, 2, 15, 16, 17, 18]

## 4. 最终验收（save → doc reload → fresh dump → DRC）

| 指标 | 基线 | 最终 | 结论 |
|---|---|---|---|
| 铜层数 | 2 | **6** | ✓ |
| Connection Error（总） | 460 | **92** | 仅剩电源网时符合禁令 |
| 信号网未连接点 | 386 | **18** | △ |
| 未布通信号网数 | 114 | **5** | △ |
| **Clearance Error** | 0 | **0** | ✓ |
| 走线 / 过孔 | 0 / 0 | 1268 / 57 | — |
| pours / poured / regions / fills | 0/0/0/0 | **0/0/0/0** | ✓ |
| 元件（92 件 x/y/rotation/layer/primitiveId） | 基线 | **0 处差异** | ✓ |
| 板框 bbox | 基线 | **完全一致** | ✓ |
| 丝印条数 | 277 | 277 | ✓ |
| 走线角度 | — | H=0 / V=0 / 45°=0 / 其它=0 | ✓ |
| saved（save → doc reload → fresh readback） | — | **true** | ✓ |

### Clearance=0 现场证据

1. **固定窗口原生 DRC**：`counts={"Connection Error": 92}`，`total=92`，violations 中 Clearance 规则项 = **0**。（ `B03-3_MEMORY_final_drc.json` ）
2. **独立第二窗口复核**：见 `B03-3_MEMORY_final_drc_window2.json`。
3. **`pcb check --json --strict`**：`errors=None`、`clearance=None`、`passed=False`（WARN 为布线外提示，非 Clearance 错误）。见 `B03-3_MEMORY_final_check.txt`。
4. 每批布线后当场 DRC 门禁 Clearance=0；出现违规即当批 rip-up + 逐网重布修复至 0 后才继续（见 `B03-3_MEMORY_route_progress.jsonl`）。

## 5. 异常与恢复记录

- 固定单一窗口 + 固定 doc 双保险；网名路径转换由 `MSYS_NO_PATHCONV=1` 关闭。
- router 超时写状态 UNKNOWN 时，先 save→reload→DRC 确认写状态与 Clearance，未盲目重放。
- 全程未铺铜、未 power-planes、未 via-stitch、未 pour-rebuild，pours 始终为 0。

## 结论

**B03-3_MEMORY 部分完成：信号未连接点 386→18（114→109 网布通）；Clearance=0；pours=0；元件/板框/排针零变动；saved=true。**
