# B01 新 skill 布局能力对比评估（只读）

日期：2026-11-22
对象：工程 `74CNN-BRD` / PCB `564310954c577de3`（B01，6 层，125 器件，752 焊盘）
性质：**纯只读对比**。未执行任何 `pcb save` / `auto-place`(实写) / `refine --apply` / `modify` / `track` / `via` / `pour` / `clear` / `rip-up`，未关闭或重启 EDA，未移动任何器件。所有写文件仅限 `tools/route_b01/newskill_compare/` 与本报告。

## 0. 结论（先看这里）

**不值得在当前阶段用新 skill 重排。** 当前板 60.1 分；新 skill 的两个计划：
- `refine`(grid-snap)：模拟后 **62.3**（+2.2），但收益全部来自 tidy 维度的亚 2mil 网格对齐（69.6→99.3），且会移动 **124 个器件，其中 98 个属于固定对象（LED/Q/R/RP）**；
- `auto-place`：模拟后 **59.5（blocked）**，比当前还低 0.6，并产生 **155 个 blocking（119 跨网短路 + 36 器件重叠）**，会移动 **97 个器件，100% 都是固定对象**，位移中位数约 1392mil/最大约 2886mil。

两案都触碰铁律禁止的固定对象，且任何器件位移都会使已完成的 1938 段走线 / 130 过孔 / 3 个铺铜与焊盘脱节，等于丢弃 190/199 网（95.5%）布线与电源铺铜全部重来。而当前真 DRC 的 Clearance 已 = 0。评分工具给出的低分维度（compact=10、lint=0、routable=29.1）经核实是**对一块"已布线完成"的板使用"布线前诊断"产生的测量假象**，不是布局质量差的证据。综合权衡：收益 ≤ +2.2（且为纯外观项），代价是整板重做 + 违反固定对象约束 + 引入 155 项电气 blocking → **明确否决重排**。

## 1. 证据文件

| 文件 | 内容 |
|---|---|
| `newskill_compare/01_layout_score.json` | 当前板 live 九维评分 |
| `newskill_compare/02_layout_lint.json` | 当前板 layout-lint |
| `newskill_compare/03_refine_dryrun.json` | refine 默认 dry-run 计划 |
| `newskill_compare/04_autoplace_dryrun.json` | auto-place --dry-run 计划 |
| `newskill_compare/b01_current.json` (+`.capture.json`) | 当前板快照（含铜，125 器件，1938 routedLines，6 层） |
| `newskill_compare/06_layout_score_offline.json` | `layout-score --from b01_current.json` 离线复核 |
| `newskill_compare/simulate_plans.py` | 本地 JSON 模拟脚本（不连 EDA、不写项目文件） |
| `newskill_compare/b01_refine_sim.json` / `b01_autoplace_sim.json` | 在快照副本上应用两计划后的模拟布局 |
| `newskill_compare/07_layout_score_refine_sim.json` / `07_layout_score_autoplace_sim.json` | 模拟候选的离线评分 |

**离线一致性复核通过**：live 与 `--from` 离线重放的 overall 与全部 dimensionScores 完全一致（60.1 / `{clearance:100, compact:10, edge-io:100, partition:38.5, routable:29.1, tidy:69.6}`）。因此模拟评分可信。

## 2. 当前布局评分

### 2.1 layout-score（九维）

overall **60.1 / 100（fair）**，blocking = 0；仅 6 维参与打分，3 维 skipped。权重口径：60.1 = (38.5×1.2 + 69.6×0.5 + 10×0.8 + 29.1×1.5 + 100×1.5 + 100×1.2) / 6.7，即**只对 6 个 scored 维做加权平均**。

| 维度 | 状态 | 分数 | 权重 | 说明（工具原文要点） |
|---|---|---|---|---|
| partition 功能分区 | degraded | 38.5 | 1.2 | 无 spec，按信号网连通性启发式推断 4 个簇；非设计者声明意图 |
| flow-order 信号流向 | **skipped** | — | 0.8 | 未提供 S0 spec（--spec），无可对照的意图 |
| edge-io 对外接口 | degraded | 100 | 1.2 | 板框只有 AABB 近似；连接器插头包络为估算值；开口方向未能校验 |
| protection 保护/去耦 | **skipped** | — | 1.0 | 板上无 F*/TVS/ESD/RV*，也未识别到 rail-to-GND 去耦 |
| tidy 齐整度 | scored | 69.6 | 0.5 | 正常评分 |
| compact 紧凑度 | degraded | 10 | 0.8 | 无 courtyard 数据，用渲染 bbox（含丝印，比本体大 40%+）当包络；板框仅 AABB |
| rf 射频 | **skipped** | — | 1.0 | 无天线/RF 器件 |
| routable 可布性 | degraded | 29.1 | 1.5 | **"board is already routed (1938 tracks) — ratsnest crossings overstate difficulty on a finished board; treat this dimension as relative, not absolute"** |
| clearance 装配间距 | degraded | 100 | 1.5 | 手烙铁操作走廊未检查；6.0mil 阈值低于 7.9mil SMD 装配最小间距，仅抓到近接触对 |

覆盖度：`coverage.complete=true`，125 器件 / 752 焊盘全部已知几何，unsupported/unknown/legacy pad 均为 0；`incomplete=false`。唯一 `partial`：板框是 AABB 近似（连接器返回轮廓格式异常 `unexpected-start:R`），异形板边缘距离不准。

### 2.2 layout-lint

score **0 / 100（very-hard）**，但 `incomplete=false`、coverage 完整。摘要原文：
`125 comps [bottom 73 / top 52], 0 short, 0 overlap, 0 off-board, 0 tight; 199 signal nets, ratsnest 277113mil, 2363 crossings`。

即**几何本身干净**（0 短路 / 0 重叠 / 0 出框 / 0 过紧），分数 0 完全由 2363 条"跨网飞线交叉"造成。该工具按设计用于**布线前**评估：它对每条信号网取 MST 飞线并统计交叉，不考虑已有铜线；在一块已完成 1938 段走线的板上，这些飞线只是几何构造物。因此 lint=0 **不能**解释为真布线失败（实际 190/199 网已连通、真 DRC Clearance=0）。另有丝印告警 74 条 silk-over-pad、23 条 silk-off-board（WARN，非 blocking）。

小差异：`overlaps` / `outsideOutline` / `tightSpacing` 三个字段在 JSON 里是 `null` 而非空数组，但 summary 报 0；记录为工具的报告口径 quirks，不影响"几何无硬错"的结论。

## 3. 新 skill 两个计划的分析与模拟评分

模拟方法：用 `b01_current.json` 副本，按 dry-run 计划把器件 anchor、bbox 角点与焊盘做同一刚体变换（平移；旋转时绕新 anchor 旋转焊盘并取 bbox 的 AABB），再用 `layout-score --from` 离线评分。**未写回 EDA。**

### 3.1 refine（grid-snap，默认 dry-run）

- 1 轮、1 步（grid-snap → tidy）；计划移动 **124 个器件**。
- 位移均为 off-grid `(-0.5, +1.5) mil`，即约 **1.58mil** 的纯网格吸附。
- 按类别：**LED 25 + Q 24 + R 48 + RP 1 = 98 个固定对象**，另有 26 个 U(IC)；`immovableParts=0`，工具未识别任何不可动件。
- 工具 dry-run 自报 `60.1 → 60.1`，但 step 内 `applied=0`、`reason="dry run — nothing was moved"` —— **该数字不是应用后的预测分**（dry-run 并未真正重算）。
- **离线模拟实际分：overall 62.3（+2.2）**；tidy 69.6→**99.3**，其余 5 维完全不变，blocking 仍为 0。
- 工具自带警告：compact=10、routable=29.1、partition=38.5 三维"无确定性变换器，需手工修复"。即 refine 只能动 tidy 一维。

**判断**：+2.2 全部来自亚 2mil 的"整齐度"外观项；但会移动 98 个铁律固定对象，且在已布线板上哪怕 1.58mil 的焊盘位移也会破坏走线/铺铜对准，必须重布线验证。收益极小、代价极大 → 否决。

### 3.2 auto-place（--dry-run）

- 26 个主芯片（U1001–U1026）作为 anchor 不动；计划 **97 次移动**，`applied=0`。
- 按类别：**LED 24 + Q 24 + R 48 + RP 1 = 97 个，100% 是固定对象**；U 一个不动。
- J20001 被明确跳过（"high-pin connector — mechanical anchor"）；LEDP1 因无空位未能安排（diag）。板框不动。
- 73/97 会旋转（40 个 180°、24 个 90°）；位移中位数约 **1392mil**、最大约 **2886mil**。
- **离线模拟实际分：overall 59.5（verdict=blocked）**，比当前低 0.6；维度：partition 40、routable 31.5、tidy 51、compact 10、edge-io 100、clearance 100。
- **155 个 blocking ERROR**（全部为当前布局 0 个）：119 条 `cross-net-short`（如 `LED_CLK.1($1N2146) ↔ U1015.12(GND)` 重叠 3.6×41.5mil）、36 条 `component-overlap`。短路基于变换后的真实焊盘坐标计算，是该计划本身的几何后果。

**判断**：分数更低且电气上直接失效（155 项 blocking），并会把全部 97 个固定件大范围搬动 → 绝对否决。

## 4. 当前分 vs 候选分对照

| 方案 | overall | verdict | blocking | tidy | 其余维度变化 | 移动器件 | 其中固定对象 | 是否触碰固定对象 |
|---|---|---|---|---|---|---|---|---|
| 当前（live） | **60.1** | fair | 0 | 69.6 | 基准 | 0 | 0 | 否 |
| 当前（离线 --from） | **60.1** | fair | 0 | 69.6 | 与 live 完全一致 | 0 | 0 | 否 |
| refine 模拟 | **62.3** | fair | 0 | 99.3 | 其余 5 维不变 | 124 | **98**（LED/Q/R/RP） | **是** |
| auto-place 模拟 | **59.5** | **blocked** | **155** | 51 | partition 38.5→40、routable 29.1→31.5 | 97 | **97**（LED/Q/R/RP） | **是** |

## 5. 是否需要重排的权衡

1. **收益侧**：最好情况仅 +2.2 分，且来自 tidy 的亚 2mil 网格吸附（外观项）。compact=10、routable=29.1、partition=38.5 这三个"真弱项"工具明确表示没有安全的自动变换，重排也修不好；flow-order/protection/rf 三维根本没测。
2. **代价侧**：两案分别移动 124 / 97 个器件，其中 98 / 97 个是铁律固定对象（LED/Q/R/RP）；J 与板框虽未被 auto-place 移动，但其余固定类别全部被触碰。已完成的 1938 段走线、130 过孔、3 个电源铺铜与 190/199 网（95.5%）布线将全部作废，需从头再来；auto-place 还会引入 155 项电气 blocking。
3. **真值判据侧**：当前真 DRC Clearance = 0（主控复核），Connection Error=107 属既有连接状态，并非新 skill 评分所指的布局问题。低分维度经核实是"对已布线板用布线前度量"的假象（compact 无 courtyard、AABB 板框；routable 工具自述对成品板 overstate；lint 的 2363 crossings 是 MST 飞线构造）。
4. **结论**：**不重排**。保留现有已布线+铺铜成果；新 skill 的布局工具可作为"布线前"阶段的参考，但不适用于当前已完成的 B01。

## 6. 新 skill 评分工具的缺测/异常记录

- **九维只测六维**：flow-order、protection、rf 因无 spec / 无相应器件被 skipped（score 记为 0 但不计入加权分母），overall 60.1 的口径是"6 维加权平均"，不是九维完备分。项目内未找到可用的 S0 layout intent spec（`--spec` 无法提供）。
- **routable 维度在成品板上失真**：工具原文承认 1938 段已布线使 ratsnest crossings "overstate difficulty"，并要求"treat this dimension as relative, not absolute"。29.1 不能作为当前布局好坏的绝对证据。
- **lint 分值崩塌**：0 分完全由 2363 条 MST 飞线交叉驱动，与"0 short / 0 overlap / 0 off-board / 0 tight"的干净几何并存；对已布线板属于误用场景。
- **compact=10 依赖近似**：无 courtyard，用含丝印的渲染 bbox（比本体大 40%+）与 AABB 板框计算，拐点为待校准初值。
- **clearance=100 覆盖不足**：不检查手烙铁操作走廊；6.0mil 阈值低于 7.9mil SMD 装配最小间距，只抓近接触对。
- **edge-io=100 依赖近似**：板框仅有 AABB（连接器返回 `unexpected-start:R`），插头包络与开口方向均为估算/未校验。
- **dry-run 自报分不可信**：refine dry-run 的 `scoreAfter=60.1` 实际是"未移动任何东西"的占位值（step `applied=0`），真实应用后为 62.3（离线模拟）。评估必须用 `--from` 重放模拟快照。
- **lint 字段口径 quirks**：`overlaps`/`outsideOutline`/`tightSpacing` 为 `null` 而 summary 报 0。
