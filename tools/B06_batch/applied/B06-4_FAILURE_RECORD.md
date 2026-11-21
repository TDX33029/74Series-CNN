# B06-4_CONV2 应用失败记录（待后续统一特殊处理）

> 记录日期 2026-11-21。阶段2两次方案（v1/v2）在阶段3应用真DRC均未通过，已回滚，留待后续专门处理。

## 当前状态
- EDA 中 B06-4 已回滚到应用前基线，`rollback_check.json` 与 before 全字段一致，真DRC Clearance=0（PASS）。
- `plans/B06-4_CONV2/layout.json`（v2）已证实失败，勿直接应用。备份 `layout_v1_failed.json` 在。

## 两次失败
| 版本 | 方案 | 应用后真DRC | 根因 |
|---|---|---|---|
| v1 | 自由坐标 | Clearance Error（异层） | U焊盘伸入背面SMD带(x3540~3845,layer2)，TH-SMD真实重叠-43.6mil(43对) |
| v2 | x≤3350重做 | Clearance Error=10 | **13处rot变更(90↔0)**，离线仿真漏检旋转后焊盘重叠，应用后2对同层TH Pad真重叠(U8009↔U8133 -36.27mil、U8010↔U8135 -25.28mil)+Hole冲突 |

## 失败根因（与B06-3同款）
- v2 的 `layout.json` 实际含 **13处 rot 变更**（重做代理报告声称"无rot变更"与事实不符）。
- 离线 `make_layout_dump.py` 原实现旋转方向与 EDA 相反（已定位并修复：rotate() 应用 -delta），导致 rot 变更方案在离线 dump 上漏检重叠，apply 到 EDA 后真实旋转暴露 → 同层 TH Pad 重叠 → 真DRC Clearance。
- **工具已修复**（2026-11-21）：`make_layout_dump.py` 第41-43行改用 `-delta`，修复后重新生成 dump 与 EDA after 焊盘坐标一致（B06-3 验证 U15002 pin1 从 dump(1374.3,-2836.9) 修正为(774.3,-3136.9) 与 after 完全一致）。

## 后续处理建议
- 用修复后的 `make_layout_dump.py` 重新规划（严格禁 rot 变更，或利用修复后的工具让离线仿真能正确预判 rot 方案的焊盘重叠）。
- 背面SMD带 x∈[3540,3845] layer2，U 中心需 ≤3350 避让。
- 真 DRC 是最终判据。

## 现场文件
- `B06-4_CONV2_before.json` / `_after.json` / `_apply_result.json` / `_rollback_layout.json` / `_rollback_result.json` / `_rollback_check.json`
- `plans/B06-4_CONV2/layout.json`（v2失败）+ `layout_v1_failed.json` + `report.md`
