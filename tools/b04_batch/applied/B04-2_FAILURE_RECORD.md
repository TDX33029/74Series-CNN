# B04-2_CONV1 应用失败记录（待后续统一特殊处理）

> 记录日期：2026-11-21。B04 组其余 5 板（B04-1/3/4/5/6）均已成功落地（DRC Clearance=0、固定对象未变、回读一致）。
> 本板两次阶段2方案在阶段3应用后真 DRC 均未通过，已回滚至干净基线，留待后续专门处理。

## 当前状态
- EDA 中 B04-2 已回滚到**原始基线**（`_before_v2.json` / `_rolledback_v2.json` 与基线逐器件 0 差异），DRC 仅 Connection Error 716、Clearance 0、PASS。
- 当前 `plans/B04-2_CONV1/layout.json` 是失败的 v2 方案，**不要再直接应用**。

## 两次失败
| 版本 | 方案 | 应用后真 DRC | 失败类型 |
|---|---|---|---|
| v1 | 只调 y，依赖 check_all_overlap 的 tol=2.0 | Clearance Error **69** | 同层真实铜箔重叠：U7054↔U7055 gap=-0.93mil、U7056↔U7059 gap=-0.83mil，另11对gap<6mil |
| v2 | x+y 联合优化，修好同层（严格间隙6.36mil） | Clearance Error **16** | 异层/孔：SMD Pad to TH Pad×3、TH Pad to TH Pad×10、Hole to TH Pad×3 |

## 根因诊断（数据驱动）
- 背面 Q/R/RP 全在 **layer2、x∈[3547,3620]、y∈[-3146,-586]**。
- 原板右列 U（x=3579.6）的 U7086/87/88 靠 y=-500/-1300/-2100 与背面 R 模块错开约 **50mil**（原板 TH-SMD 最小间隙≈49.9mil），才 DRC=0。
- v1 只调 y 靠带容差判据 → 漏判 ≤2mil 真实同层重叠。
- v2 把右区 4 颗（U7067/U7086/U7087/U7088）移动 y/x 后撞进背面模块 y 带 → 异层/孔冲突。
- **离线判据盲区**：`_strict_gap.py` 只查同层；`check_all_overlap.py` 异层只查 `<88mil且铜箔重叠>0`；均覆盖不到 DRC 实际检查的"异层 SMD↔TH 近距"和"孔↔TH Pad"（孔/焊盘实际形状建模复杂，焊盘外沿圆近似无法可靠复现）。**真 DRC 是唯一可信最终判据。**

## 后续特殊处理建议（供后续对话参考）
- 采用 **右区锁定** 策略：锁定原板 x≥3000 的 7 颗 U（U7085/U7186/U7067/U7064/U7088/U7087/U7086）的 x/y/rot/layer 全部不动，仅优化左侧 18 颗（x<3000，六列 381/757/1115/1476/1999/2690）。
- 左侧 18 颗之间及与锁定 7 颗之间满足同层严格间隙≥7mil + 本体零重叠。
- 左侧最右列 x=2690 到锁定列 x=3214 有 ~524mil 间距，空间充足。
- 方案产出后必须经阶段3 真 DRC 复核（Clearance=0 才算通过）。

## 现场文件
- `B04-2_CONV1_before.json` / `_before_v2.json`：应用前基线
- `_after.json`：v2 失败现场
- `_rolledback.json` / `_rolledback_v2.json`：回滚后状态
- `_apply_result.json` / `_cov_result.txt` / `_sim.md` / `_sim.svg`
- `plans/B04-2_CONV1/layout_v1_failed.json`：v1 失败方案
- `plans/B04-2_CONV1/layout.json`：v2 失败方案
