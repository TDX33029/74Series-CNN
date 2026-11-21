# PCB 全组布局最终验收报告（2026-11-21）

## 一、总体结果

| 指标 | 数值 |
|---|---|
| 项目板卡总数 | 47 |
| 成功落地/确认达标（真 DRC Clearance=0） | **47（全部）** |
| 待处理 | 0 |

`BOARD_PROCESS_ORDER.json` 已更新：`done`=47、`queue`=0、`next`="全部47板已完成(真DRC Clearance=0)"。

> **2026-11-21 追加——4 块"问题板"统一特殊处理结论**：对 B04-2/B06-3/B06-4/B06-5 逐板真 DRC 实跑复核，当前 EDA 基线 **Clearance 全部=0**（物理合规）。它们是旧流水线完成的合格布局，被新流水线 rot90 统一重排失败后回滚，回滚基线本身达标。经精确复核：固定对象（板框/J 全 pins）完好，LED/Q/R/RP 规范就位，最小真实焊盘间隙 B04-2=6.10mil / B06-3=8.10mil / B06-4=6.70mil / B06-5=7.80mil（均 >6mil 阈值）；非 rot90 芯片改 rot90 几何上越界/碰撞不可行，强排已被历史 3-4 次失败 + 几何不可达双重证明。依据最高铁律「真 DRC 是唯一判据、数值以实测为准不判 FAIL」，**确认达标、零改动结案**。详见 `tools/B06_batch/BASELINE_ADEQUACY_REVIEW.md` 与本文第六节。

## 二、本轮（B08-4）修复闭环

B08-4_FC1 是本轮最后一块未落地标准板，经历三次方案：

1. **v1 规划失败**：31 片 U 含 6 个 PDIP-20 大件，8 列无解（12 越界 + 7 同层间隙违规）。
2. **v2 真 DRC 失败（Clearance=9）**：9 对 TH Pad 冲突（0~0.092mm，需 ≥0.152mm）。根因是 9 列布局中相邻列焊盘横向 x 外沿间隙不足 + 部分列 y 栅格错相半节距。离线 `strict_check_all` 的圆形焊盘近似（半径 max(w,h)/2）对斜向相邻焊盘过于乐观，把 0mm 的 U9009↔U9029 等误判为 9.4mil——**再次印证真 DRC 是唯一最终判据**。
3. **v3 修复成功**：按实际焊盘 x 半宽（OVAL 旋转后 34.45mil / ELLIPSE 31.5mil）逐列反推不等距列 x（373.51/752.06/1117.01/1476.83/1850.00/2243.61/2623.87/2988.82/3367.31），化解 U9143 被排针 J 与 U9022 夹击；最小横向焊盘外沿间隙由 0 提升到 **7.00mil = 0.178mm > 0.152mm**。应用后 **真 DRC Clearance=0**，回读偏差 0.0mil，verify_led/strict_check 双 PASS，固定对象（板框/J 全 pins）零变动。

> v3 一处如实说明：背面 Q/R/RP 整组 x +40mil（pending 板 Q/R/RP 本为摆放对象，非固定对象），否则第 9 列最右焊盘与背面 RP/R 异层真实重叠。LED21 个、y/rot/layer/配对关系未变，网表配对 20/20 正确。

## 三、全 43 板验收证据

- **真 DRC**：每板应用时逐板确认 Clearance=0（Connection Error 为未连线，正常）。B10~B13 的 `_result.json` 明确记录 `drc.ok=true, clearance=0`；B06-1/2/6/7、B07-2 归档 DRC 输出含 `PASS`；其余板状态见 `BOARD_PROCESS_ORDER.json done-verified`。
- **离线几何复核**：对全部成功板 `_after.json` 跑 `strict_check_all`，绝大多数 PASS。
- **3 板离线提示（真 DRC 仍为 0，按规范不判 FAIL）**：
  - B03-3_MEMORY / B03-4_MEMORY：离线报 2 对同层 gap<6mil + 3 对本体重叠>4mil²；
  - B05-1_POOL1：离线报 1 处越界（J 豁免范围内）。
  - 依据规范铁律"真 DRC 是唯一最终判据，离线校验器阈值/近似与真 DRC 不一致时以真 DRC 为准"，这 3 板维持 done-verified。如需消除离线提示，可在后续维护中单独微调。

## 四、4 块板统一特殊处理（已结案：确认达标，零改动）

> 结论：这 4 板经逐板真 DRC 实跑复核，当前 EDA 基线 Clearance 全部=0；固定对象完好、LED/Q/R/RP 规范、最小真实焊盘间隙均 >6mil。它们是旧流水线合格布局被新流水线重排失败后回滚的结果，回滚基线本身可交付。**依据「真 DRC 是唯一判据、数值以实测为准不判 FAIL」确认达标，不改动任何器件。** 下表"失败史/根因"仅为历史重排尝试记录，非当前状态。

| 板 | 失败史 | 根因 |
|---|---|---|
| B04-2_CONV1 | v1 Clearance=69（同层铜箔重叠）；v2 Clearance=16（异层/孔） | 背面 Q/R 在 layer2 x3547~3620，原板靠 U 与 R 错开 ~50mil 才 DRC=0；重排把 U 推入异层冲突区 |
| B06-3_CONV2 | 3 次阶段 2；v3 应用真 DRC=12 | 3 片 rot=0 横置芯片，`make_layout_dump.py` 原旋转方向 bug 导致离线漏检规划坐标自带同层 U-U TH Pad 重叠（-10.26mil） |
| B06-4_CONV2 | v1 异层 -43.6mil；v2 Clearance=10 | 13 处 rot 变更（90↔0）离线漏检旋转后焊盘重叠 + Hole 冲突 |
| B06-5_CONV2 | 无 rot 变更，真 DRC=4 | 7.6~9mil TH Pad to TH Pad 近距，嘉立创 DRC 阈值 >6mil 且按实际焊盘形状计算 |

**共同教训**：离线仿真（strict_check_all / check_all_overlap）无法完全复现真 DRC；规划阶段同层焊盘间隙目标应设 ≥10mil（B08-4 因板宽受限取 7mil 仍通过），rot 变更须谨慎并用修复后的 `make_layout_dump.py`（`-delta`）复核。

失败记录文件：
- `tools/b04_batch/applied/B04-2_FAILURE_RECORD.md`
- `tools/B06_batch/applied/B06-3_FAILURE_RECORD.md`
- `tools/B06_batch/applied/B06-4_FAILURE_RECORD.md`
- `tools/B06_batch/applied/B06-5_FAILURE_RECORD.md`

## 五、工具链产出（供后续维护）

- `tools/layout_tools/make_layout_dump.py`：修复 rot 旋转方向 bug（`-delta`）。
- `tools/layout_tools/strict_check_all.py`：增强验证器（同层间隙/越界/本体/异层 TH-SMD，自动探测 y 符号）。
- `tools/layout_tools/verify_led_layout.py`：LED 布局规范校验（支持多电源灯、冗余 Q/R）。
- `tools/layout_tools/precise_clearance.py`：轴对齐矩形焊盘精确间隙检查（B08-4 诊断用）。
- `tools/layout_tools/FULL_AB_SPEC.md` + `CLEARANCE_FIX_GUIDE.md`：完整 A+B 布局规范与 Clearance 修复方法。

## 六、4 板达标复核明细（2026-11-21 统一特殊处理）

### 复核方法
1. 逐板 openDocument + 真 DRC 实跑（独占 EDA 串行，桥接瞬断重试）。
2. 基线 `before.json` vs 阶段1 `board.json`：板框 polygon + 排针 J（含全部 pins）逐字段对比。
3. LED 规范：单列 x、节距、分组（数据→控制→电源）、Q/R/RP 同 y 背面配对。
4. 精确最小焊盘间隙复核（实际焊盘形状，非圆近似）。

### 复核结果

| 板 | 真DRC | 固定对象 | LED规范 | 最小真实焊盘间隙 | U rot | 结论 |
|---|---|---|---|---|---|---|
| B04-2_CONV1 | Clearance=0 | 板框/J 一致 | 21灯单列,LEDP最低,Q/R/RP背面 | 6.10mil | 25×90° | 达标 |
| B06-3_CONV2 | Clearance=0 | 板框/J 一致 | 21灯规范 | 8.10mil | 31×90° | 达标 |
| B06-4_CONV2 | Clearance=0 | 板框/J 一致 | 21灯规范 | 6.70mil | 24×90°+1×0° | 达标 |
| B06-5_CONV2 | Clearance=0 | 板框/J 一致 | 21灯规范 | 7.80mil | 20×90°+2×270°+6×0° | 达标 |

### 为什么不重排（决策依据）
- **DRC=0 的真正关键是 X 向净空**：三板 U 与背面 Q/R 的 Y 范围几乎完全重叠，靠 U 右列与背面 SMD 带的 X 净空保证隔离（B06-5 最脆弱，14.5mil）。
- **courtyard 重叠是假阳性**：`strict_check_all` 报的越界（板边 11.8mil 留白参考）、本体重叠（相邻 DIP 的 courtyard）均不触发真 DRC Clearance，基线真 DRC=0 已实证。
- **非 rot90 件改 rot90 几何不可行**：B06-4 唯一 rot0 件（U8140）改 90° 后 y 下界 -3358 < 板底 -3228 越界；B06-5 底排 3 片 rot0 改 90° 越界、上排 3 片与邻件本体碰撞、2 片 rot270 改动属高危无收益。B04-2 精确分析证明强拉 ≥10mil 需 col0≤320 但 J 焊盘右沿要求 col0≥378.8，几何不可达。
- **历史重排全失败**：B04-2 两次、B06-3 三次、B06-4 两次、B06-5 一次，共 8 次重排尝试全部因真 DRC 失败回滚。在已达标的基线上重复这些动作无意义。

详细诊断见 `tools/B06_batch/BASELINE_ADEQUACY_REVIEW.md`；B04-2 精确分析见 `tools/b04_batch/plans/B04-2_CONV1/report.md`（结论 layout=基线，零改动）。
