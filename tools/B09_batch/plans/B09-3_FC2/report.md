# B09-3_FC2 完整阶段 A+B 离线布局规划报告

- 板名：B09-3_FC2，uuid=`4236c1ccc276d795`
- 规划目录：`tools/B09_batch/plans/B09-3_FC2/`
- 几何与连通唯一依据：`tools/B09_batch/data/B09-3_FC2_board.json`（阶段 1 从 EDA 重新导出实测数据包）+ 同目录 `B09-3_FC2_netlist/`、`B09-3_FC2_baseline.txt`
- 坐标系：y 向下为负；板框实测 `['R',0,0,3937.0079,3228.3465,0,0]` → x[0,3937] y[-3228,0]
- 本板：**24 U + 21 LED（20 指示灯 + LEDP1）+ 20 Q + 40 R + 1 RP + 1 J**，器件总数 107、焊盘 702
- **全程离线**：未访问 localhost:49620；未运行任何 eda_* / bridge / export / apply / drc 脚本；未 kill 或启动 lceda-pro。所有产物由本地 JSON + Python 离线计算生成。

---

## 1. 硬判据校验 PASS 原文（退出码 rc=0）

### 1.1 `verify_led_layout.py`（LED/Q/R/RP 布局规范）—— rc=0 PASS

执行命令：`python -I tools/layout_tools/verify_led_layout.py <sim_dump.json> <B09-3_FC2_board.json>`

```
LED数=21 x列={3846: 21} 节距分布={192.0: 2, 122.0: 18} y范围[-3140,-560]
  LEDP1在最下 y=-3140 OK
Q: 20个 每非电源LED同y1个=OK; R:40个 每非电源LED同y2个=OK
  RP与LEDP1同y OK
固定对象(板框/J): OK
结论: PASS — LED/Q/R/RP布局全部符合规范
```

### 1.2 `strict_check_all.py`（同层间隙 / 越界 / 本体 / 异层 TH-SMD）—— rc=0 PASS

执行命令：`python -I tools/layout_tools/strict_check_all.py <sim_dump.json>`

```
[同层间隙] gap<6.0mil(参考线,规划宜>=10mil): 0 对
[越界] y符号-1 x[0,3937] y[-3228,0]: 0 处 (J豁免)
[本体] 同层重叠>4mil^2: 0 对
[异层TH-SMD] xy外沿间隙<25.0mil: 26 对, 真实重叠(gap<0): 0 对 (仅真实重叠判FAIL;接近项gap>=0仅供参考,原板可能存在且DRC=0)
   U9249<->R9042 gap=15.2
   U9249<->R9038 gap=15.2
   U9250<->R9039 gap=15.3
   U9250<->R9050 gap=16.0
   U9250<->R9056 gap=16.0
   U9250<->R9054 gap=16.5
   U9249<->R9040 gap=16.5
   U9250<->R9048 gap=16.6
结论: PASS — 全部合规(y符号-1)
```

> 异层 26 对为「接近项」（gap≥0，最小 15.2 mil），真实铜箔重叠 0 对，不判 FAIL。

### 1.3 附加复核（非必检，均 rc=0 PASS）

```
--- check_all_overlap.py ---
=== 全器件重合仿真 (覆盖 U/LED/Q/R/J/RP 全部器件, 逐焊盘判断) ===
器件总数: 107
器件两两重合冲突: 0 处 PASS
焊盘越出板框(<11.8mil边距): 0 处 PASS
结论: PASS — 无任何器件重合、无焊盘重合、无越界
```

---

## 2. 同层 U-U 最小焊盘净距（独立脚本核对，≥10 mil）

用 `scratch_b083_offline/check_uu_gap.py` 直接从 `sim_dump.json` 读取全部 U 的**实测焊盘坐标**（make_layout_dump 已按 rot=90 旋转焊盘），遍历所有同层（layer1）、不同 net 的 U-U 焊盘对，按 `gap = 中心距 − r1 − r2`（r = max(pad[1],pad[2])/2）计算：**rc=0**

```
U-U 同层不同net焊盘对总数: 96716
最小净距 = 11.2300 mil  (U9263 <-> U9265)
最差 10 对:
   11.230  U9263    <-> U9265
   ...（最差 10 对均为 U9263<->U9265 的不同焊盘组合）
```

**同层 U-U 最小焊盘 gap = 11.23 mil ≥ 10 mil（满足 FULL_AB_SPEC 硬约束，rc=0）**。该对位于相邻 PDIP-28 列 C3/C4（x=1326 / 1858），列距 532 mil、焊盘横向净距 11.23 mil；已按 `CLEARANCE_FIX_GUIDE.md` 思路取「跨列焊盘水平净距天然 ≥10 mil」的列间距区间，给真 DRC 留足余量。

---

## 3. LED 分组（阶段 B，从上 y 大 → 下 y 小）

21 个 LED 全部正面 layer=1、rot=0、单列 **x=3845.5**；组内节距 **122 mil**、跨组距 **192 mil**（节距分布 122×18 + 192×2，与 21LED 模板完全一致）。按名称语义从上往下：**数据组 14 → 控制组 6 → 电源 1（LEDP1）**。

| # | y (mil) | LED | 分组 | 同 y 背面 Q (x=3535,rot90) | 同 y R信号 (x=3467,rot90) | 同 y R_VLED (x=3603,rot90) |
|---:|---:|---|---|---|---|---|
| 1 | -560 | LED_DATA0 | 数据 | Q9031 | R9059 | R9058 |
| 2 | -682 | LED_DATA1 | 数据 | Q9016 | R9032 | R9031 |
| 3 | -804 | LED_DATA2 | 数据 | Q9017 | R9034 | R9033 |
| 4 | -926 | LED_DATA3 | 数据 | Q9018 | R9036 | R9035 |
| 5 | -1048 | LED_DATA4 | 数据 | Q9034 | R9065 | R9064 |
| 6 | -1170 | LED_DATA5 | 数据 | Q9032 | R9061 | R9060 |
| 7 | -1292 | LED_DATA6 | 数据 | Q9033 | R9063 | R9062 |
| 8 | -1414 | LED_DATA7 | 数据 | Q9035 | R9067 | R9066 |
| 9 | -1536 | LED_PSUM12 | 数据 | Q9025 | R9047 | R9046 |
| 10 | -1658 | LED_PSUM13 | 数据 | Q9026 | R9049 | R9048 |
| 11 | -1780 | LED_PSUM14 | 数据 | Q9027 | R9051 | R9050 |
| 12 | -1902 | LED_PSUM15 | 数据 | Q9028 | R9053 | R9052 |
| 13 | -2024 | LED_PSUM_C2 | 数据 | Q9029 | R9055 | R9054 |
| 14 | -2146 | LED_PSUM_C3 | 数据 | Q9030 | R9057 | R9056 |
| — | — | **跨组距 192** | — | — | — | — |
| 15 | -2338 | LED_A_LAT0 | 控制 | Q9021 | R1 | R9039 |
| 16 | -2460 | LED_A_LOAD | 控制 | Q9022 | R9041 | R9040 |
| 17 | -2582 | LED_B_LOAD | 控制 | Q9023 | R9043 | R9042 |
| 18 | -2704 | LED_CLK | 控制 | Q9024 | R9045 | R9044 |
| 19 | -2826 | LED_MEM_STAT_NWE | 控制 | Q9019 | R2 | R9037 |
| 20 | -2948 | LED_SHIFT_EN | 控制 | Q9020 | R3 | R9038 |
| — | — | **跨组距 192** | — | — | — | — |
| 21 | -3140 | LEDP1 | 电源 | — (RP1@x=3535,rot90,layer2) | — | — |

- **Q/R/RP 严格按网表 net 连通关系配对**（由 `board.json` 各 pin 的 net 自动求得，非按名称猜测）：LED pin1 net → 同 y Q 的集电极 net；Q 基极 net → 同 y 信号电阻 net；LED pin2 net → 同 y +VLED 电阻 net；LEDP1 的 `LEDPWR_A` net → RP1。已校验 20 个 Q、40 个 R 各用一次，**无遗漏、无重复**。
- 全部 Q/R/RP 为背面 layer=2、rot=90。

---

## 4. U 列分配（阶段 A，24 片 / 8 列）

24 片 U 全部正面 layer=1、rot=90；本体长度逐片从 footprint `L##.#-W##.#` 解析（×1000/25.4），未套表。列内按排针理想 y 从上到下排序；J 连接数高的芯片靠左列；强连接相邻。

| 列 | x (mil) | 片数 | 封装 | 芯片（上→下） | 列内本体间隙 (mil) |
|---:|---:|---:|---|---|---|
| C1 | 380 | 3 | PDIP-20 | U9238 ↓ U9237 ↓ U9246 | 10 / 10 |
| C2 | 778 | 3 | PDIP-20 | U9239 ↓ U9240 ↓ U9245 | 10 / 10 |
| C3 | 1326 | 2 | PDIP-28 | U9265 ↓ U9266 | 10 |
| C4 | 1858 | 2 | PDIP-28 | U9263 ↓ U9264 | 10 |
| C5 | 2394 | 4 | DIP-16(L19.8) | U9272 ↓ U9273 ↓ U9282 ↓ U9274 | 8 / 8 / 8 |
| C6 | 2768 | 3 | DIP-16(L20.4) | U9241 ↓ U9242 ↓ U9243 | 10 / 10 |
| C7 | 3142 | 3 | DIP-16(L20.4) | U9244 ↓ U9248 ↓ U9247 | 10 / 10 |
| C8 | 3516 | 4 | DIP-16×3 + DIP-14 | U9340 ↓ U9271 ↓ U9250 ↓ U9249 | 8 / 8 / 8 |

- 相邻本体间隙：非满员列 10 mil，满员 4 片列 8 mil，**无 0 紧贴**；本体零重叠（`strict_check_all.py` [本体]=0 对）。
- 两片 PDIP-28 强连接对（U9265/U9266、U9263/U9264）置于 C3/C4；无 J 强连接的电源类 U 置于 C8。
- 列 x 整体：380 / 778 / 1326 / 1858 / 2394 / 2768 / 3142 / 3516（列不必等距；已逐列核对跨列焊盘水平净距，最小 11.23 mil ≥10 mil）。
- U 设计器映射依据：本板与已完成样板 B08-3_FC1 板框相同、封装组成相同（PDIP-20×6 / PDIP-28×4 / DIP-16 L20.4×8 / DIP-16 L19.8×5 / DIP-14×1）、J 引脚网表模式一一对应，故复用其已验证的 8 列几何；设计器按「U90xx→U92xx（+200）」及 U9079→U9282、U9186→U9340 对应。

---

## 5. 固定对象未动核对（board.json vs sim_dump.json 逐项）

| 类别 | 数量 | x/y/rot/layer/pins 差异项 |
|---|---:|---:|
| 板框 outline polygon（layer 11） | 1 | **0**（数组完全一致：`['R',0,0,3937.0079,3228.3465,0,0]`） |
| 排针 J20803（x=95,y=-1620,rot=90,layer=1,64 pin） | 1 | **0**（x/y/rot/layer、bbox 及全部 64 焊盘坐标/net 完全一致） |

- 板框 polygon 与 J 均未列入 layout.json（保持原坐标）；`verify_led_layout.py` 固定对象检查 = OK。
- 结论：**固定对象（板框 polygon、排针 J）零变动**。
- 其余 U/LED/Q/R/RP 共 106 个为本次授权重排对象，全部列入 layout.json（24U + 21LED + 20Q + 40R + 1RP）。

---

## 6. 指标对比（原板 → 新布局，均越小越好）

| 指标 | 原板（board.json） | 新布局（sim_dump.json） | 变化 |
|---|---:|---:|---|
| 排针 y 偏差总和 | 28631 | 11800 | **−16831（约 −58.8%）** |
| 排针 y 偏差平均 | 1363 mil | 562 mil | **−801 mil（约 −58.8%）** |
| 总网络布线跨度 | 735034 | 536031 | **−199003（约 −27.1%）** |

- 原值基线用同一工具跑原始 `B09-3_FC2_board.json`，新值跑 `sim_dump.json`；两工具为纯报告工具（退出码恒 0），数值前后对比如实记录。
- 两项指标均显著改善；最大偏差芯片由 U9244(2568 mil) 降至 U9243(1726 mil)。

---

## 7. 交付物与验证链执行记录

| 文件 | 说明 |
|---|---|
| `layout.json` | 完整 106 条：U24 + LED21 + Q20 + R40 + RP1（x/y/rot/layer）；板框/J 不列入 |
| `sim_dump.json` | board.json + layout.json 合成的完整可仿真 dump（107 器件 / 702 焊盘） |
| `report.md` | 本报告 |
| `preview.svg` | 完整布局预览（U 按 8 列着色、LED 正面、Q/R/RP 背面、排针 J、板框） |

执行命令（均 `python -I`，全程离线）：

1. `mkdir -p tools/B09_batch/plans/B09-3_FC2/`
2. `python -I scratch_b093_offline/gen_layout.py` → 写完整 `layout.json`（106 条）
3. `python -I tools/layout_tools/make_layout_dump.py .../B09-3_FC2_board.json .../layout.json .../sim_dump.json` → rc=0
4. `python -I tools/layout_tools/verify_led_layout.py .../sim_dump.json .../B09-3_FC2_board.json` → **rc=0 PASS**
5. `python -I tools/layout_tools/strict_check_all.py .../sim_dump.json` → **rc=0 PASS**
6. `python -I scratch_b083_offline/check_uu_gap.py .../sim_dump.json` → **rc=0，同层 U-U 最小 gap=11.23 mil ≥10 mil**
7. `python -I tools/layout_tools/check_all_overlap.py .../sim_dump.json` → rc=0 PASS（附加全器件仿真）
8. `pin_deviation.py` / `wire_span.py` 新值 vs 原始 board.json → 见第 6 节
9. `python -I scratch_b093_offline/gen_preview.py` → `preview.svg`

---

## 8. 结论

U 分 8 列本体零重叠、跨列焊盘水平净距充足，独立核对同层 U-U 最小焊盘 gap **11.23 mil ≥10 mil**；LED 21 个单列分组顺序正确、节距 122 / 跨组 192；Q/R/RP 严格按网表 net 配对背面布置；板框与排针零变动；**两个硬判据 verify_led_layout 与 strict_check_all 均 rc=0 PASS**。全部数据如实汇报，未伪造。未碰 EDA。

> 说明：真 DRC 是最终判据（阶段 3 做），离线 PASS ≠ 真 DRC PASS；本方案已按 `CLEARANCE_FIX_GUIDE.md` 把同层焊盘间隙目标设为 ≥10 mil 留足余量。本次为纯离线阶段 A+B 规划，未执行任何真 DRC 操作。
