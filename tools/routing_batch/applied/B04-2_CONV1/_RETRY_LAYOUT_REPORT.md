# B04-2_CONV1 — 续接重布报告（layout fix + chunks 25–32）

- 板名：**B04-2_CONV1**，PCB doc uuid `1595c28f09776867`（PCB107）
- 工程：74CNN-BRD，project uuid `86c1d8c59be2462ebb49fab075a5c297`
- 范围：**仅本板**。未触碰任何其它板，未修改 `config.inf`。
- EDA 窗口：
  - 续接开工窗口 `34327c82-aff6-41c6-b858-696cf34a7925`（chunk_25–32 全部 apply/save/dump/DRC 均在此窗口）
  - 终验窗口 `a32539c4-fd54-4f10-9d45-2f70faa3c5bf`（`doc reload` 后编辑器无响应，按授权 `eda_recover.py --force-recover` 恢复后生成；最终 dump/DRC/save 在此窗口完成）
- 所有 EDA 写命令均带 `--doc 1595c28f09776867 --project 74CNN-BRD --window <W>`；`MSYS_NO_PATHCONV=1` 防网名斜杠转换。
- 未使用 autoroute / route-short / GUI 自动布线。布线全部由 `pcb plan-apply` 应用离线规划。

## 1. 布局修复摘要（已完成，引用上游报告）

布局修复由前一代理完成并通过验收，本代理未再移动任何器件。摘要（详见
`tools/routing_batch/applied/B04-2_CONV1/layout_fix/_LAYOUT_FIX_REPORT.md`）：

| 阶段 | Clearance Error | Connection Error | 铜 |
|---|---|---|---|
| 零铜基线（平移前） | 151（全部 TH Pad↔TH Pad） | 716 | 0 line / 0 via |
| 24 片 DIP 按列平移后 | 36（U7080↔U7186） | 716 | 0 / 0 |
| 追加移动 U7186 后 | **0** | 716 | 0 / 0 |

按列平移明细（24 片，dy 全为 0，rot/layer 不变，均为正面对插 DIP）：

| col | dx (mil) | 目标 x | 器件 |
|---|---|---|---|
| 1 | +8.789 | 380.000 | U7049, U7052, U7053 |
| 2 | +19.828 | 778.000 | U7054, U7059, U7060 |
| 3 | +196.717 | 1326.000 | U7051, U7055, U7056, U7057 |
| 4 | +373.456 | 1858.000 | U7058, U7061, U7062, U7063 |
| 5 | +388.044 | 2394.000 | U7077, U7078 |
| 6 | +74.483 | 2768.000 | U7079, U7080 |
| 7 | −78.028 | 3142.000 | U7064, U7067, U7085（+额外 U7186） |
| 8 | −45.489 | 3540.000 | U7086, U7087, U7088 |

`J20302`（排针）dx=0，未移动。`U7186`（DIP-14，位于列 7）在 `dip_shifts.json` 的 25 条中缺失，
按列 7 同一 dx 由 3220.028 → 3142.000 修正，与 B06-2 参考布局一致。

本代理最终核对（`B04-2_CONV1_final.json`）：25 片 U 的 x 列集合 = {380, 778, 1326, 1858, 2394, 2768, 3142, 3540}，
全部 `layer=1 / rotation=90`；`dip_shifts.json` 的 24 条 U 目标坐标逐片回读误差 < 0.5 mil（U7186 按列 7 目标
x=3142.000 单独核对通过）。`J20302` 仍为 x=95, y=-1620, rot=90, layer=1，与 `dip_shifts` 的 dx=0 记录一致。

## 2. 32 批完成情况

`chunk_01`–`chunk_24` 由前一代理完成（progress.jsonl 记录 ok=true / reconciled=true / saved=true）。
本代理续接完成 **chunk_25–chunk_32**，全部 8 批一次通过：

| chunk | 网数 | 新建 line/via | selfcheck | dry-run | apply ok/reconciled | save | DRC Clearance | Connection Error |
|---|---|---|---|---|---|---|---|---|
| chunk_25（重跑） | 6 | 115 / 18 | PASS | ok | true / true | saved | 0 | 443 |
| chunk_26 | 7 | 123 / 16 | PASS | ok | true / true | saved | 0 | 429 |
| chunk_27 | 8 | 123 / 17 | PASS | ok | true / true | saved | 0 | 413 |
| chunk_28 | 9 | 121 / 17 | PASS | ok | true / true | saved | 0 | 395 |
| chunk_29 | 12 | 131 / 18 | PASS | ok | true / true | saved | 0 | 371 |
| chunk_30 | 14 | 126 / 21 | PASS | ok | true / true | saved | 0 | 343 |
| chunk_31 | 19 | 123 / 22 | PASS | ok | true / true | saved | 0 | 305 |
| chunk_32 | 31 | 145 / 1 | PASS | ok | true / true | saved | 0 | 243 |

- 累计 32/32 批：selfcheck PASS、dry-run ok、`apply ok=true & reconciled=true`、`otherNetsIntact=true`、save ok。
- 每批后均执行 fresh dump + `pcb drc`，**每一批 Clearance 均为 0**，从未出现回退，故未触发任何 rip-up 回滚。
- 铜增量核对：chunk_25–32 规划 line/via = 1007 / 130，最终 dump 相对续接前基线增量正好 1007 / 130
  （2788→3795 line，368→498 via），零丢失、零多余。
- 附注（非本代理引入）：chunk_01–24 的规划 line 合计 2787，而续接前 dump 为 2788，差 1 段来自 5 个网的
  共线合并差异（`CLK 47→48、C1_A1_6 40→41、C1_B0_7 34→33、C1_A1_2 32→31、C1_P1_15 24→25`，净 +1），
  属 plan-apply 落铜时对共线段的分段方式差异；这 5 网在最终 DRC 中 Connection Error 均为 0。

### 2.1 chunk_25 失败与清理

- 上一代理 chunk_25 apply 返回 `exit=1, ok=false, reconciled=false`，38 项 mismatches（via-missing + per-layer length），
  创建 97 line / 0 via 后**未 save**；编辑器随后 SQLITE_BUSY / 窗口失效。
- 本代理开工时 `_resume_before.json`（fresh dump）核对 6 网铜：`C1_A0_D3 / C1_A2_0 / C1_B_LAT5 / C1_P1_4 / C1_P1_7 / C1_P2_5`
  全部 **0 line / 0 via**，即失败批次未落盘、无残留，**无需 rip-up**（未执行任何 rip-up）。
- 重跑 chunk_25：`created=[115, 18]`、`reconciled=true`，save 成功，Clearance 0，未连接 455→443。
- 结论：chunk_25 属工具侧 SQLITE_BUSY 导致的失败，非规划不可行；重跑一次即通过。

## 3. 最终 DRC（原始结果，未修饰）

`B04-2_CONV1_final_drc.json`（save 后独立复跑 `_post_save_drc.json` 结果相同）：

```
passed = false
total  = 243
counts = { "Connection Error": 243 }
```

- **Clearance Error = 0**（violations 数组中无任何 Clearance 条目，已逐条统计 `rule` 字段确认）。
- Connection Error 243 拆分：**电源网 137**（GND 81 / +5V 34 / +VLED 22，属用户负责范围，铁律 11）
  + **信号网 106**（40 个信号网，即规划阶段明确标记跳过的 40 网，见下节）。
- 与基线对比（`_after_moves_drc.json` 为「24 片平移完成、U7186 未修」的零铜快照：752 = Clearance 36 + Connection 716；
  U7186 修正后 Clearance → 0，见 `_LAYOUT_FIX_REPORT.md`。续接开工快照 `_resume_before_drc.json`
  已是 Clearance 0 / Connection 455，其中 24 批已完成铜 2788/368）：

| 指标 | 零铜基线（布局修复前） | 续接开工（chunk_24 完成） | 最终 |
|---|---|---|---|
| Clearance Error | 36 | 0 | **0** |
| Connection Error 合计 | 716 | 455 | **243** |
| └ 信号网 | 579 pad / 223 网 | 318 / 146 网 | **106 pad / 40 网** |
| └ 电源网 | 137 pad | 137 pad | 137 pad（未动） |
| 铜 line / via | 0 / 0 | 2788 / 368 | 3795 / 498 |

（布局修复后、布线前的零铜 Clearance 已为 0；上表「零铜基线」列取修复前的 36，以便显示修复效果。）

信号未连接 pad 从基线 **579 → 106**（−473，降幅 81.7%）；信号网从 **223 → 40**（−183）。

## 4. 留待用户处理的网（40 个，铜为 0，非 AI 引入）

`needs_s2.json` 的 40 网在离线规划阶段即全部 `unreachable`（`route_s2.log`：pass1 281.9s，routed=0 / failed=40，
rounds 1–2 亦为 0），按铁律 13 标记跳过；本代理**未对其写入任何铜**（最终 dump 逐网核对 line=0）。
这 40 网对应最终 DRC 中全部 106 条信号 Connection Error，DRC 按网计数与基线 `_after_moves_drc.json` **逐网完全一致**
（无任何网错误数上升），证明其未连接状态是规划期结论而非布线破坏。

网名清单（精确 40 个，源 `needs_s2.json`）：

- `/B04_S07_CONV1/` 命名网 22 个：`C1_A0_3, C1_A0_D5, C1_A0_D7, C1_A1_0, C1_A1_3, C1_A2_3, C1_A2_D0, C1_A2_D3,
  C1_B0_0, C1_B0_1, C1_B0_3, C1_B1_2, C1_B1_7, C1_B_LAT0, C1_P1_10, C1_P2_11, C1_P2_14, C1_P2_2, C1_S12_14,
  C1_S12_5, C1_S12_6, C1_S12_8`
- 顶层网 2 个：`DATA1, DATA2`
- `$2N` 自动网 16 个：`$2N2544, $2N2666, $2N2672, $2N2680, $2N2687, $2N2744, $2N2749, $2N2765, $2N2768,
  $2N2779, $2N2796, $2N2798, $2N2803, $2N2810, $2N2817, $2N2831`

（说明：布局后重算的 `needs_layout.json` 共 223 网 = `needs.json` 203 网 + 20 个新增 `$2N` 自动网；
这 20 网中 17 个已由 chunk_31/32 布通，另 `$2N2744 / $2N2765 / $2N2779` 属上述跳过清单。
223 网对账：183 已布通 + 40 跳过 = 223，无遗漏。）

> 注：`C1_P2_10`（规划报告标注的唯一 1 个失败网）实际被纳入 chunk_32 并布通 3 段，最终 DRC 中该网 0 错误。

## 5. 固定对象核对（与 `_before_moves.json` 逐字段比对）

- 器件总数 108 不变；designator 集合完全一致。
- 非 DIP 固定对象 **83 个**（LED ×20 + LEDP1、Q ×20、R ×40、RP1、J20302）的 `x / y / rotation / layer` **零变动**（0 处差异）。
- 板框：`outline.bbox` 前后完全相同 `minX=-5, minY=-3233.3465, maxX=3942.0079, maxY=5`；未移动/改层/重建。
- 全部 108 器件落在板框 bbox 内；所有元件 pad 的 net 分配零变动；`rules` 零变动。
- DIP（25 片 U）位置 = 布局方案目标值（见第 1 节），未再移动。
- 电源网 `GND / +5V / +VLED`：最终铜 **0 line / 0 via**（未铺铜、无 pour/region/fill：pours=0, regions=0, fills=0）。
- `copperLayers = 6`。

## 6. 铜的几何合规性（最终 dump 实测）

| 指标 | 数值 |
|---|---|
| line / via | 3795 / 498 |
| 角度 | 45° 1874 / H 1267 / V 654 / 非标准角 **0** |
| 线宽 | 全部 10 mil |
| 层分布（物理层） | L1 1123 / L2 1052 / L15 493 / L16 434 / L17 303 / L18 390 |
| 过孔尺寸 | 全部 24 mil 盘 / 12 mil 孔 |
| pours / regions / fills | 0 / 0 / 0 |

## 7. 保存与窗口

- chunk_25–32 每批 `pcb save` 均 `saved: true`。
- 最终显式 save（窗口 `a32539c4…`）：`ok=true, result.saved=true`，`_final_save.log`。
- save 后 fresh dump `_post_save_verify.json` 与归档 `B04-2_CONV1_final.json` 的 `semanticSha256`
  完全一致（`60c10e69…23f96`），铜 3795/498 稳定；save 后 DRC 复跑仍为 243 / Clearance 0。

## 8. 异常与处置

1. **doc reload 失败**：本代理按任务要求在全部批次后执行 `doc reload`，编辑器 close 成功但 reopen
   `context deadline exceeded`（标签页关闭、`document.current` = No active document，随后 `doc open` 与只读 dump 均超时）。
   数据已在 chunk_32 save 时落盘。按任务授权执行 `python tools/eda_recover.py --force-recover --doc 1595c28f09776867`，
   新窗口 `a32539c4-fd54-4f10-9d45-2f70faa3c5bf`，恢复后 fresh dump 即 3795 line / 498 via，铜与 DRC 完全一致（无丢失）。
2. 续接开工时旧窗口 `34327c82…` 已失效，驱动脚本窗口常量已更新（备份 `run_chunks_b04_2_layout.py.bak_20261126_win`），
   仅改窗口常量，逻辑未改。
3. 未执行任何 rip-up、未执行 autoroute / route-short、未做任何铺铜或通过孔缝合。

## 9. 结论

- 布局修复保持有效：Clearance Error **0**（未因新增走线引入任何 Clearance 违规）。
- 32/32 批全部 ok=true / reconciled=true / saved=true；终点 DRC 无 Clearance、无其它规则违规。
- 信号未连接 579 pad → **106 pad**（−473，81.7%），信号网 223 → 40；剩余 40 网为离线规划判定不可达、按铁律 13
  跳过的网，未布线、未制造混乱走线，**留待用户处理**。
- 电源网 137 条 Connection Error 属用户手动处理范围（铁律 11），AI 未碰 GND/+5V/+VLED。
- 固定对象（LED/Q/R/RP/J20302/板框）零变动；DIP 位置符合布局方案；copperLayers=6。
- 已 saved；本板信号线布线任务在本代理范围内完成。

## 10. 证据路径

- 续接前备份 dump / DRC：`tools/routing_batch/applied/B04-2_CONV1/layout_fix/apply/_resume_before.json`、`_resume_before_drc.json`
- 布局报告：`tools/routing_batch/applied/B04-2_CONV1/layout_fix/_LAYOUT_FIX_REPORT.md`
- 续接驱动脚本：`tools/routing_batch/applied/B04-2_CONV1/layout_fix/run_chunks_b04_2_layout.py`（备份 `.bak_20261126_win`）
- 批次进度（32 条记录）：`tools/routing_batch/applied/B04-2_CONV1/layout_fix/apply/progress.jsonl`
- 续接运行日志：`…/apply/_driver_chunk25_resume.log`、`…/apply/_driver_chunk26_32.log`
- 恢复日志：`…/apply/_force_recover_resume.log`、`…/apply/_final_reload.log`
- 最终 fresh dump：`tools/routing_batch/applied/B04-2_CONV1/B04-2_CONV1_final.json`
- 最终原始 DRC：`tools/routing_batch/applied/B04-2_CONV1/B04-2_CONV1_final_drc.json`
- save 后校验：`…/B04-2_CONV1/_post_save_verify.json`、`…/_post_save_drc.json`、`…/_final_save.log`
- 批次中间 dump/DRC：`…/layout_fix/apply/_post_reload_dump.json`、`…/apply/_final_layout_dump.json`、`…/apply/_final_layout_drc.json`
- 规划依据（跳网清单/日志）：`tools/routing_batch/plans/B04-2_CONV1/needs_s2.json`、`route_s1.log`、`route_s2.log`
