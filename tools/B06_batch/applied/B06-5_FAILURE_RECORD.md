# B06-5_CONV2 应用失败记录（待后续统一特殊处理）

> 记录日期 2026-11-21。阶段2方案严格验证PASS、无rot变更，但阶段3应用真DRC Clearance=4 FAIL，已回滚。

## 当前状态
- EDA 中 B06-5 已回滚到应用前基线，rollback_check.json 与 before 逐项0差异，真DRC Clearance=0（PASS）。
- `plans/B06-5_CONV2/layout.json` 已证实失败，勿直接应用。

## 失败详情
- apply 回读一致 rc=0（21片U，无 rot 变更）。
- strict_check_all(after) **PASS**（同层间隙阈值6mil下0违规）。
- 真 DRC **Clearance Error=4**（4条 TH Pad to TH Pad；Connection 671正常）。
- 诊断：应用后新增同层 U-U TH Pad 近距对，最小 `U8002.pin11↔U8015.pin20`=7.6mil，另有 U8001↔U8031 等 8.97~9.0mil 对。嘉立创 DRC 判定这些为 Clearance 错误。

## 关键教训（工具链缺陷，已记录）
- `strict_check_all.py` / `check_all_overlap.py` 用 6mil 焊盘间隙阈值 + 焊盘半径近似(max(w,h)/2圆)，**会漏判真 DRC 中约 7.6~9mil 的 TH Pad to TH Pad Clearance**。
- 嘉立创 DRC 的 TH Pad clearance 实际阈值 > 6mil（推测 8~10mil），且按焊盘实际形状（矩形/OVAL）计算，非圆近似。
- 原板这些板 done-verified DRC=0 是因为原板 U 间距足够；规划重排后把 U 推到 7.6mil 触发。
- **真 DRC 是唯一可信最终判据**——离线仿真（无论 strict_check 还是 check_all_overlap）都不能替代。

## 后续处理建议
- 重做规划时把同层焊盘间隙硬线从 6mil 提高到 **≥10mil**（留余量），用修复后的 make_layout_dump.py（rot 方向已修正）。
- 或对失败板走"规划→应用→真DRC→若FAIL则微调"的迭代，以真DRC闭环。
- 真 DRC 必须作为每板落地判据。

## 现场文件
- `B06-5_CONV2_before.json` / `_after.json` / `_apply_result.json` / `_rollback_layout.json` / `_rollback_result.json` / `_rollback_check.json`
- `plans/B06-5_CONV2/layout.json` + `report.md`
