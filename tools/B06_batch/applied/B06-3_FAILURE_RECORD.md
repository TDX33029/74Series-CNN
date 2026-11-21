# B06-3_CONV2 应用失败记录（待后续统一特殊处理）

> 记录日期 2026-11-21。阶段2三次重做后阶段3应用真 DRC Clearance=12 FAIL，已回滚，留待后续专门处理。

## 当前状态
- EDA 中 B06-3 已回滚到应用前基线（`B06-3_CONV2_before.json`，与 `_rolledback` 0 偏差），真 DRC Clearance=0（仅 Connection 739）。
- `plans/B06-3_CONV2/layout.json`（第三版）已证实失败，勿直接再应用。备份 `layout_v1_failed.json`、`layout_v2_failed.json` 均在。

## 三次阶段2失败史
| 版本 | 方案 | 问题 |
|---|---|---|
| v1 | 9列，最右列x=3387 | 焊盘伸入背面SMD带，异层TH-SMD真实重叠-45.5mil(37对) |
| v2 | 31片x≤3200 | 异层清零(25.87mil)，但残留2对本体重叠 |
| v3 | x≤3320，3片rot=0横置 | strict_check_all离线PASS，但**规划坐标自带同层U-U TH Pad重叠**导致真DRC=12 |

## v3 失败根因（重要工具链教训）
- 应用后真 DRC：12 条 `TH Pad to TH Pad` Clearance。根因是 **U8102(pin2,GND) ↔ U15002(pin14,+5V) 同层焊盘真实重叠 gap=-10.26mil**，两者都在 layout 清单内。
- **独立复核发现**：规划 `sim_dump.json` 中该对 gap 已是 -10.19mil（应用后 -10.26mil，一致）——即**重叠是规划坐标本身携带的**，不是 apply 引入。
- **深层原因**：v3 用了 3 片 `rot=0` 横置芯片（U15002/U8111/U15013）。`make_layout_dump.py` 合成 sim_dump 时，rot=0 芯片的焊盘坐标可能未正确按新 rot 旋转（仍是原 rot=90 的焊盘相对位置），导致 `strict_check_all.py` 在离线 dump 上漏检了这个同层重叠；但 apply_xy.py 在 EDA 中真实旋转后焊盘位置改变，暴露重叠。**结论：含 rot 变更的方案，离线 dump 仿真不可靠，必须以真 DRC 为准。**

## 建议后续处理
- 若重做，避免 rot 变更（保持所有 U 的 rot=90 原值），用纯 x/y 平移；或对 rot=0 芯片在离线验证前用能正确重算焊盘的工具（如直接从 EDA 导出验证）。
- 板面极满（31片含多颗 PDIP-20 L25.4~25.9），本体+同层+异层三重约束下，纯 rot=90 是否可解存疑，可能需要放宽铁律或用户裁决。

## 现场文件
- `B06-3_CONV2_before.json` / `_after.json`（失败现场）/ `_apply_result.json` / `_rollback_layout.json` / `_rollback_result.json`
- `plans/B06-3_CONV2/layout.json`（v3 失败方案）+ `layout_v1_failed.json` + `layout_v2_failed.json` + `report.md`
