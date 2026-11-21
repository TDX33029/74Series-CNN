# B06-5_CONV2 离线布局规划报告

- 板卡：B06-5_CONV2（uuid=8f37d401e8303546）
- 几何唯一依据：`tools/B06_batch/data/B06-5_CONV2_board.json`（阶段1重新导出数据）
- 坐标系：负 y（y 符号 -1），板框 x∈[0,3937] y∈[-3228,0]
- 全程离线规划，未访问 EDA / 未运行任何 bridge/eda/apply 工具
- 方法：逐片解析 footprint `L##.#-W##.#` 得本体尺寸；焊盘半径取 pad 最长边/2；确定性逐列枚举（列内排列×纵向偏移）+ 模拟退火思想的多目标权衡（排针对齐优先、强连接次级），硬约束为本体零重叠/焊盘真实间隙≥6mil/板框内/固定器件焊盘避让

---

## 1. 主硬判据 strict_check.py 结果

### 原板基线（board.json，对照用）
```
[间隙] 同层不同网络焊盘 gap<6.0mil: 0 对, 真实重叠(gap<0): 0
[越界] y符号=-1 板框 x[0,3937] y[-3228,0] -> 越界 2 处
   U8002 @(1003,-40)
   U8002 @(692,-40)
[本体] 同层本体重叠>4mil^2: 1 对
   U8051<->U8156 面积=9137
结论: FAIL
```
原板 FAIL 的 3 项均为 **U 相关既存问题**（U8002 顶部两焊盘越界、U8051/U8156 本体重叠），固定对象无违规。

### 规划后（sim_dump.json，主判据）
```
[间隙] 同层不同网络焊盘 gap<6.0mil: 0 对, 真实重叠(gap<0): 0
[越界] y符号=-1 板框 x[0,3937] y[-3228,0] -> 越界 0 处
[本体] 同层本体重叠>4mil^2: 0 对
结论: PASS — 间隙/越界/本体全合规 (y符号-1)
```
**结论：PASS（退出码 0）。全板同层焊盘真实间隙 0 违规、0 越界、0 本体重叠；U 相关违规由 3 降为 0，且未新增任何固定对象违规。**

---

## 2. 每列相邻 U 本体间隙（★用户新要求）

按 footprint 解析的沿 y 本体尺寸（rot=90/270 取 L，rot=0 取 W）计算，相邻间隙 = |Δy| − (上半长+下半长)：

| 列 (x≈) | 片数 | 相邻对本体间隙 (mil) |
|---|---|---|
| 399（竖，满员列） | 4 | U8032↔U8001=16.01, U8001↔U8013=16.06, U8013↔U8014=15.96 |
| 821（竖，含固定U8031） | 3 | U8031↔U8002=63.95, U8002↔U8015=11.93 |
| 1306（竖） | 3 | U8026↔U8033=11.07, U8033↔U8043=10.97 |
| 1750（竖） | 3 | U8034↔U8046=11.07, U8046↔U8029=10.97 |
| 2194（竖） | 3 | U8039↔U8049=10.97, U8049↔U8038=11.07 |
| 2638（竖） | 3 | U8050↔U8044=11.07, U8044↔U8047=10.97 |
| 3097（竖） | 3 | U8048↔U8156=10.98, U8156↔U8051=10.98 |
| 1351（底部水平） | 2 | U8042↔U8041=158.09 |
| 2172（底部水平） | 2 | U8126↔U8125=185.65 |
| 2993（底部水平） | 2 | U8130↔U8129=185.65 |

- 竖列相邻本体间隙范围 **10.97 ~ 16.06 mil**，全部落在 8~12mil 目标带附近（满员列 4 片因 PDIP-16 焊盘外凸，按焊盘真实间隙留 16mil 本体间隙，对应焊盘间隙 >8mil）。
- **零紧贴（间隙≈0）数量 = 0**；原板 U8051↔U8156 的 -35.7mil 本体重叠已消除。
- 列 A 采用较大 16mil：该列 PDIP-16 焊盘纵向半高 383.5mil > 本体半长 379.9mil（焊盘外凸 3.6mil），若仅留 11mil 本体间隙，焊盘真实间隙只有约 4mil 会触发 strict_check FAIL；16mil 是满足 ≥6mil（含余量）所需。其余列封装焊盘内缩，11mil 本体间隙即对应 >6mil 焊盘间隙。

---

## 3. 固定对象 0 变动核对

board.json vs sim_dump.json 逐项比对（位置 x/y、角度 rot、层 layer、焊盘 net 与坐标）：
- 固定对象总数 **83**（J×1、LED×21、Q×20、R×40、RP×1），**差异 0 项 → PASS 零变动**
- 板框 outline polygon（layer 11）逐数组一致 → PASS
- layout.json 仅含 U（21 项），无非 U 条目 → PASS
- 未改动的 U（保持原坐标，未列入 layout.json）：U8031、U8041、U8042、U8125、U8126、U8129、U8130

---

## 4. 指标对比（原值 → 新值）

| 指标 | 原板 | 规划后 | 变化 |
|---|---|---|---|
| 排针 y 偏差总和 | 15274 mil（平均 849） | **9721 mil（平均 540）** | **−5553（−36.4%，改善）** |
| 总网络布线跨度 | 325627 | 329471 | +3844（+1.18%，略增，见下） |

- 排针对齐显著改善：列内按排针理想 y 排序 + 连接多的芯片靠左列，达成优先级 3 目标。
- 走线跨度 +1.18% 为略增（优先级 4）。该板最大网络为 LED 控制网（跨度约 5000~5500mil，从 U 到最右 LED 列 x≈3845），受固定 LED 列与 U 列 x 上限（≤3098）物理限制，仅靠列内 y 调整难以进一步压缩；曾测试提高强连接权重变体可使走线跨度降至 324762（低于原板），但排针偏差退化为 12653（仅 −17%），按“排针对齐优先级高于走线跨度”取舍，采用当前排针偏差最优方案。硬约束（0 重合/固定对象不动）均满足，此项交主代理裁决。

---

## 5. 异层说明

- 背面 SMD 带（Q/R/RP，layer 2）位于 x∈[3400,3845]。
- 全部 U（layer 1）最大 x≈3098，焊盘外沿最右约 3288mil < 3400，无任何 U 进入背面 SMD 带正上方；逐焊盘校验 U 与 Q/R/RP（异层）无过近冲突。为阶段 3 真 DRC 保留余量。

---

## 6. simulate.py 辅助结果（bbox 告警不作判据）

```
1 约束矩形重叠 0 PASS / 2 焊盘间隙<6mil 0 PASS / 3 本体重叠 0 PASS / 4 板框越界 0 PASS
5 排针J/LED避让: 1 处冲突 FAIL  -> U8032 <-> J20505 gap=0.0mil（bbox 误报）
6 丝印重叠仅提示（不影响电气/物理）
```
- 第 5 项为 simulate.py 用器件**焊盘外包矩形**判断所致的已知误报：J20505 为 2×32 排针，真实焊盘仅位于 x=45/145 两列（焊盘右沿约 176.5mil）；U8032 位于 x=395（焊盘左沿约 213.5mil），逐焊盘真实水平间隙约 37mil，strict_check 逐焊盘检查同为 0 违规。该告警在原板上同样存在（U8032 本就在 x=395），非本次规划引入，按任务指令“bbox 告警不作判据”处理。
- 芯片级硬指标（约束矩形/焊盘间隙/本体/越界）全部 PASS。

---

## 7. 交付文件

- `layout.json`：21 片 U 的新坐标（仅含改动 U）
- `sim_dump.json`：board + layout 合成的完整可仿真 dump
- `report.md`：本报告
- `preview.svg`：simulate.py 生成的布局预览

验证复现（全部 `python -I`）：
```
python -I tools/layout_tools/make_layout_dump.py tools/B06_batch/data/B06-5_CONV2_board.json tools/B06_batch/plans/B06-5_CONV2/layout.json tools/B06_batch/plans/B06-5_CONV2/sim_dump.json
python -I tools/layout_tools/strict_check.py tools/B06_batch/plans/B06-5_CONV2/sim_dump.json   # 退出码0=PASS
python -I tools/layout_tools/simulate.py tools/B06_batch/plans/B06-5_CONV2/sim_dump.json tools/B06_batch/plans/B06-5_CONV2/layout.json tools/B06_batch/plans/B06-5_CONV2/sim_aux.md tools/B06_batch/plans/B06-5_CONV2/preview.svg
python -I tools/layout_tools/pin_deviation.py tools/B06_batch/plans/B06-5_CONV2/sim_dump.json
python -I tools/layout_tools/wire_span.py tools/B06_batch/plans/B06-5_CONV2/sim_dump.json
```
