# B04-4_CONV1 六层信号布线报告（2026-11-23）

- 工程：`74CNN-BRD`，PCB doc `927fcbdb96452313`（板内名 `PCB109`）
- 路由批次开始窗口：`e66e2a9d-73bb-47ec-9969-52e82c54d784`（全程所有命令显式 `--window` + `--doc`，网名含 `/` 时设 `MSYS_NO_PATHCONV=1`）
- 恢复后窗口：`fed73049-ffb2-4ff4-bd7a-313d6aede151`（见第 5 节异常记录）
- 基线快照：`B04-4_CONV1_before.json`（fresh dump，含 copper）
- 最终快照：`B04-4_CONV1_final.json`（save → doc reload → fresh dump）
- 原生 DRC 留档：`B04-4_CONV1_final_drc.json`；独立复核：`B04-4_CONV1_final_drc_window2.json`

## 1. 基线（fresh dump + 原生 DRC）

- 铜层数：基线快照 2 层；升层后 `layers_after6.txt` 回读 `copperLayerCount=6`
- 元件：**116/116 在板内**，无越界
- 走线/过孔/铺铜：**lines=0 / vias=0 / pours=0 / poured=0 / regions=0 / fills=0**（零走线）
- 板框 bbox：`{"minX": -5, "minY": -3233.3465, "maxX": 3942.0078999999996, "maxY": 5}`
- 丝印：348 条
- DRC：`counts={"Connection Error": 743}`；信号网未连接 **190 网 / 468 点**；电源未连接 275 点；Clearance=0

## 2. 升 6 层

- 旧代理已完成 `pcb stackup set --layers 6`（内层全为 SIGNAL，未铺电源平面）。
- save → doc reload 后回读 `copperLayerCount=6`，信号铜层 id = 1,2,15,16,17,18；本次布线全程使用 6 层。

## 3. 信号布线执行

- 方法：`pcb autoroute --optimize completion --layers 1,2,15,16,17,18`，显式 `--ignore-net GND --ignore-net +5V --ignore-net +VLED`；**未动任何元件/板框/排针/丝印**。
- 分批：190 个信号网按 **6 网/批共 32 批**；每批 `autoroute → save → doc reload → pcb drc --json` 并门禁 Clearance=0。
  - 门禁失败批次数：**0**；32 批 Clearance 全部为 0。
  - 实际耗时约 43 分钟（满足每板 1–1.5 小时上限，未死磕难网）。
- retry：原计划补布，窗口卡死（windows=[]）中止，未对走线造成变更；已按铁律将未布通网标记「留待用户处理」。
- 产物：**1403 条走线 / 36 个过孔**，使用铜层 [1, 2, 15, 16, 17, 18]。

## 4. 信号前后对比

| 指标 | 基线 | 最终 | 结论 |
|---|---|---|---|
| 铜层数 | 2 | **6** | ✓ |
| Connection Error（总） | 743 | **355** | ↓388（仅剩电源网与 25 个难布信号网） |
| 信号网未连接点 | 468 | **80** | ↓388 |
| 未布通信号网数 | 190 | **25** | 165 网布通 |
| **Clearance Error** | 0 | **0** | ✓ |
| 走线 / 过孔 | 0 / 0 | **1403 / 36** | — |
| pours / poured / regions / fills | 0/0/0/0 | **0/0/0/0** | ✓ |
| 元件（116 件，x/y/rotation/layer/primitiveId） | 基线 | **0 处差异** | ✓ |
| 板框 bbox | 基线 | **完全一致** | ✓ |
| 丝印条数 | 348 | **348** | ✓ |
| saved（save → doc reload → fresh readback） | — | **true** | ✓ |

## 5. 未布通清单（「留待用户处理」，共 25 网 / 80 点）

```
/B04_S07_CONV1/C1_KX_LAST: 4
/B04_S07_CONV1/C1_KX_LAST_LO_N: 3
/B04_S07_CONV1/C1_KX_PE_N: 3
/B04_S07_CONV1/C1_KY0: 5
/B04_S07_CONV1/C1_KY1: 5
/B04_S07_CONV1/C1_KY2: 5
/B04_S07_CONV1/C1_OY2: 3
/B04_S07_CONV1/C1_OY3: 3
/B04_S07_CONV1/C1_OY4: 3
/B04_S07_CONV1/C1_OY_EN: 4
/B04_S07_CONV1/C1_OY_LAST: 3
/B04_S07_CONV1/C1_OY_LAST_LO_N: 3
/B04_S07_CONV1/C1_OY_PE_N: 4
/B04_S07_CONV1/C1_OY_TC0: 3
/B04_S07_CONV1/C1_PAD_ACTIVE: 3
/B04_S07_CONV1/C1_SP_LAST: 4
/B04_S07_CONV1/C1_SP_LAST_HI_N: 3
/B04_S07_CONV1/C1_SP_LAST_LO_N: 3
/B04_S07_CONV1/C1_SY28_9: 2
/B04_S07_CONV1/C1_SY28_C0: 2
/B04_S07_CONV1/C1_SY28_C1: 2
/B04_S07_CONV1/C1_SY3: 3
/B04_S07_CONV1/C1_SY4: 3
/B04_S07_CONV1/C1_SY_C0: 2
CLK: 2
```

清单另存 `B04-4_CONV1_leave_to_user.json`。以上均为卷积模块 C1 密集互联难网（加 CLK），按铁律不引入 Clearance 违规，留待用户处理。

## 6. Clearance=0 现场证据

1. **固定窗口原生 DRC**：`counts={"Connection Error": 355}`，`total=355`，violations 中 Clearance 规则项 = **0**。（`B04-4_CONV1_final_drc.json`）
2. **独立复核 DRC**：save → doc reload → 再次原生 `pcb drc --json`，`counts={"Connection Error": 355}`、Clearance 规则项 = **0**。（`B04-4_CONV1_final_drc_window2.json`）
3. **`pcb check --json --strict`**：`errors=0`、`clearance=0`（warnings=274，passed:false 为布线外提示，非 Clearance 错误）。见 `B04-4_CONV1_final_check.txt` / `final_summary.json`。
4. 每批布线后当场 DRC 门禁 Clearance=0；32/32 批通过，无一批需要 rip-up 修复。见 `B04-4_CONV1_route_progress.jsonl`。

## 7. 异常与恢复记录

- 32 批布线完成后进入 retry 阶段时 EDA 卡死（`windows=[]`）；按铁律使用 `tools/eda_recover.py --recover --doc 927fcbdb96452313` 恢复。
- 恢复后 EDA 重启，连接器产生新窗口 `fed73049-ffb2-4ff4-bd7a-313d6aede151`（原固定窗口 `e66e2a9d-...` 已不存在）；后续 save / reload / dump / 两次 DRC 均显式使用该新窗口并确认 doc 仍为 `927fcbdb96452313`。这与本工程此前 B03-2 的授权恢复路径一致。
- 因恢复后仅存在单一窗口，`final_drc_window2.json` 为**独立的二次 fresh DRC 复核**（reload 后重新运行），而非并行第二窗口；其 Clearance 结果同样为 0。
- router 超时写状态 UNKNOWN 时先 save→reload→DRC 确认写状态与 Clearance，未盲目重放。
- 全程未铺铜、未 power-planes、未 via-stitch、未 pour-rebuild，pours 始终为 0。

## 结论

**B04-4_CONV1 部分完成：信号未连接点 468→80（190→25 网，布通 165 网 / 388 点）；Clearance=0；pours=0；元件/板框/丝印零变动；saved=true。25 个卷积 C1 难网 + CLK 按铁律留待用户处理。**
