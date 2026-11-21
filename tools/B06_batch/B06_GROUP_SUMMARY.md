# B06 组处理总结（2026-11-21）

## 结果概览
| 板 | 状态 | 原因 |
|---|---|---|
| B06-1 | ⏸ 待用户确认 | U在板内但LED/Q/R全部在板外(负x) |
| B06-2 | ⏸ 待用户确认 | U/LED/Q/R整体在板外(负x)，2 LED正y |
| B06-3 | ❌ 失败已回滚 | 3次阶段2；v3含3处rot变更，离线漏检→真DRC=12 |
| B06-4 | ❌ 失败已回滚 | v1异层-43.6mil；v2含13处rot变更→真DRC=10 |
| B06-5 | ❌ 失败已回滚 | 无rot变更但仍因7.6~9mil TH Pad间距真DRC=4 |
| B06-6 | ⏸ 待用户确认 | 整体严重偏移(U_x到-8385)，21 LED全同y |
| B06-7 | ⏸ 待用户确认 | 整体在板外(负x) |

B06 组本轮**无成功落地板**，全部待后续统一特殊处理或用户确认。

## 工具链修复（本轮产出，供后续板受益）
1. **`tools/layout_tools/make_layout_dump.py`**：修复 rot 旋转方向 bug。原 rotate() 方向与 EDA setState_Rotation 相反，导致 rot 变更方案的离线 dump 焊盘位置错误、漏检重叠。已改为 rotate(ox,oy,-delta)，验证修复后 dump 与 EDA after 焊盘坐标一致。
2. **`tools/layout_tools/strict_check_all.py`**：新增增强验证器，含同层间隙/越界/本体/异层TH-SMD四项，自动探测y符号、豁免J越界。
3. **工具链结论**：离线仿真（check_all_overlap/strict_check/strict_check_all）均无法完全复现真DRC（阈值因网络/焊盘类型而异），**真DRC是唯一最终判据**。后续规划应：禁或慎用一个rot变更、焊盘间隙目标拉到≥10mil、异层TH-SMD不重叠，但仍必须经阶段3真DRC闭环。

## 失败记录文件
- `applied/B06-3_FAILURE_RECORD.md`
- `applied/B06-4_FAILURE_RECORD.md`
- `applied/B06-5_FAILURE_RECORD.md`
- `ANOMALY_B06_1_2_6_7.md`（板外异常）
