# B09-5_FC2 完整阶段 A+B 离线布局规划报告

- 板名：B09-5_FC2，uuid=`b94e38305e494377`
- 规划目录：`tools/B09_batch/plans/B09-5_FC2/`
- 几何与连通唯一依据：`tools/B09_batch/data/B09-5_FC2_board.json` + 同目录 `B09-5_FC2_netlist/`
- 坐标系：y 向下为负；板框实测 `['R',0,0,3937.0079,3228.3465,0,0]` → x[0,3937] y[-3228,0]
- 本板：**28 U + 21 LED（20 指示灯 + LEDP1）+ 20 Q + 40 R + 1 RP + 1 J**，器件总数 111、焊盘 712
- **全程纯离线**：未访问 localhost:49620；未运行任何 eda_* / bridge / export / apply / drc 脚本；未 kill 或启动 lceda-pro。全部产物由本地 JSON + Python（`python -I`）离线计算生成。
- 固定对象仅板框 polygon 与排针 J20805，二者绝对未动、未列入 layout.json；U/LED/Q/R/RP 共 110 个全部为本次授权摆放对象。

---

## 1. 硬判据校验 PASS 原文（退出码 rc=0）

### 1.1 `verify_led_layout.py`（LED/Q/R/RP 布局规范）—— rc=0 PASS

执行命令：`python -I tools/layout_tools/verify_led_layout.py <sim_dump.json> <B09-5_FC2_board.json>`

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
[异层TH-SMD] xy外沿间隙<25.0mil: 6 对, 真实重叠(gap<0): 0 对 (仅真实重叠判FAIL;接近项gap>=0仅供参考,原板可能存在且DRC=0)
   U9221<->R30137 gap=24.3
   U9217<->R30117 gap=24.3
   U9229<->R30115 gap=24.4
   U9221<->R3 gap=24.5
   U9221<->R30119 gap=24.5
   U9229<->R30113 gap=24.9
结论: PASS — 全部合规(y符号-1)
```

> 异层 6 对均为「接近项」（gap≈24.3~24.9 mil，非常接近 25 mil 参考线但均 ≥0），真实铜箔重叠 0 对，不判 FAIL。

### 1.3 附加复核 `check_all_overlap.py`（全器件逐焊盘仿真）—— rc=0 PASS

```
=== 全器件重合仿真 (覆盖 U/LED/Q/R/J/RP 全部器件, 逐焊盘判断) ===
器件总数: 111

器件两两重合冲突: 0 处 PASS
焊盘越出板框(<11.8mil边距): 0 处 PASS

结论: PASS — 无任何器件重合、无焊盘重合、无越界
```

---

## 2. 同层 U-U 最小焊盘净距（独立脚本核对，≥10 mil）

用 `check_uu_gap_b091.py` 直接从 `sim_dump.json` 读取全部 U 的**实测焊盘坐标**（make_layout_dump 已按 rot 0→90 旋转焊盘），遍历所有同层（layer1）、不同 net 的 U-U 焊盘对，按 `gap = 中心距 − r1 − r2`（r = max(pad 宽,高)/2）计算：**rc=0**

```
U 焊盘总数(同层) = 464
U-U 同层不同net焊盘对总数 = 95125
最小净距 = 12.0000 mil  (U9201 <-> U9202)
最差 10 对:
   12.0000  U9201    <-> U9202
   12.0000  U9201    <-> U9202
   12.0000  U9207    <-> U9208
   12.0000  U9207    <-> U9208
   12.0800  U9201    <-> U9206
   12.0800  U9201    <-> U9206
   26.4400  U9222    <-> U9233
   26.4400  U9222    <-> U9233
   26.5000  U9217    <-> U9221
   26.5000  U9217    <-> U9221
判定: PASS (目标 >=10 mil)
```

**同层 U-U 最小焊盘 gap = 12.0000 mil ≥ 10 mil，rc=0**（满足 FULL_AB_SPEC 硬约束）。最差对出现在同列相邻 PDIP-16（U9201/U9202、U9207/U9208，列内本体间隙 19.1 mil），系按 `CLEARANCE_FIX_GUIDE.md` 思路对 PDIP 类把列内间隙自适应放大到「焊盘净距 ≥12 mil 留余量」所致；跨列水平净距最小 16.3 mil（C2↔C3，列距 410 mil，不依赖 y 错开）。已给真 DRC（阶段 3）留足余量。

---

## 3. LED 分组（阶段 B，从上 y 大 → 下 y 小）

21 个 LED 全部正面 layer=1、rot=0、单列 **x=3845.5**；组内节距 **122 mil**、跨组距 **192 mil**（节距分布 122×18 + 192×2，与 21LED 模板完全一致）。按名称语义从上往下：**数据组 8 → 控制组 12 → 电源 1（LEDP1=-3140）**。

| # | y (mil) | LED | 分组 | 同 y 背面 Q (x=3535,rot90) | 同 y R 信号 (x=3467,rot90) | 同 y R_VLED (x=3603,rot90) |
|---:|---:|---|---|---|---|---|
| 1 | -560 | LED_FC2_ACC24 | 数据 | Q20052 | R30104 | R30103 |
| 2 | -682 | LED_FC2_SAT_FLAG | 数据 | Q20061 | R30117 | R30116 |
| 3 | -804 | LED_INDEX31_LO_N | 数据 | Q20056 | R4 | R30108 |
| 4 | -926 | LED_INDEX399_LO_N | 数据 | Q20054 | R2 | R30106 |
| 5 | -1048 | LED_INDEX_PE_N | 数据 | Q20066 | R30127 | R30126 |
| 6 | -1170 | LED_NEURON31_LO_N | 数据 | Q20055 | R3 | R30107 |
| 7 | -1292 | LED_RQ_SAT_ANY | 数据 | Q20058 | R30111 | R30110 |
| 8 | -1414 | LED_RQ_SAT_POS | 数据 | Q20062 | R30119 | R30118 |
| — | — | **跨组距 192** | — | — | — | — |
| 9 | -1606 | LED_ADD_SEL0 | 控制 | Q20071 | R30137 | R30136 |
| 10 | -1728 | LED_CNT_RESET_N | 控制 | Q20065 | R30125 | R30124 |
| 11 | -1850 | LED_FC2_BUSY_N | 控制 | Q20063 | R30121 | R30120 |
| 12 | -1972 | LED_FC2_REQ_BUSY | 控制 | Q20059 | R30113 | R30112 |
| 13 | -2094 | LED_FC2_REQ_START | 控制 | Q20060 | R30115 | R30114 |
| 14 | -2216 | LED_MAC_EN | 控制 | Q20053 | R1 | R30105 |
| 15 | -2338 | LED_MEM_STAT_NCE | 控制 | Q20057 | R5 | R30109 |
| 16 | -2460 | LED_MEM_STAT_NOE | 控制 | Q20067 | R30129 | R30128 |
| 17 | -2582 | LED_NEURON_EN | 控制 | Q20068 | R30131 | R30130 |
| 18 | -2704 | LED_NEURON_PE_N | 控制 | Q20069 | R30133 | R30132 |
| 19 | -2826 | LED_RQ_FC_SEL_N | 控制 | Q20064 | R30123 | R30122 |
| 20 | -2948 | LED_RQ_Q_LOAD | 控制 | Q20070 | R30135 | R30134 |
| — | — | **跨组距 192** | — | — | — | — |
| 21 | -3140 | LEDP1 | 电源 | — (RP1@3535,rot90,layer2) | — | — |

- 分组语义：ACC / SAT / INDEX / NEURON 累加与索引/饱和标志归**数据**；ADD_SEL / RESET / BUSY / REQ / MEM_STAT / EN / SEL / LOAD 等控制/使能/请求信号归**控制**；LEDP1 归**电源**。参考同构板 B06-3 / B08-3 / B09-1 / B09-3 的数据→控制→电源顺序。
- **Q/R/RP 严格按 board.json 各 pin 的 net 连通关系配对**（非按名称猜测）：LED pin1 net → 同 y Q 的集电极（pin3）；Q 基极（pin1）net → 同 y 信号电阻；LED pin2 net → 同 y +VLED 电阻；LEDP1 的供电 net → RP1。已独立校验 used_q=20、used_r=40、未使用 Q/R 均为空；20 Q、40 R 各用一次**无遗漏无重复**。全部 Q/R/RP 背面 layer=2、rot=90。

---

## 4. U 列分配（阶段 A，28 片 / 8 列）

28 片 U 全部正面 layer=1、rot=90；本体长度逐片从 footprint `L##.#-W##.#` 解析（×1000/25.4），未套表。列内按「排针理想 y」（连接 J 的 net set 去重后取 J pin y 平均）从上到下排序；J 连接数高的 U 靠左列；强连接相邻。逐片最小平移使焊盘外沿距板顶/底均 ≥15 mil（strict_check 阈值 11.8 mil，留余量）。列内间隙对 PDIP 类自适应放大以保证焊盘净距 ≥12 mil。

| 列 | x (mil) | 片数 | 芯片（上→下，括号内中心 y / 排针网络数） | 列内本体间隙 (mil) |
|---:|---:|---:|---|---|
| C1 | 380 | 3 | U9333(-740,nJ9) ↓ U9204(-1748,nJ6) ↓ U9203(-2729,nJ6) | 10 / 16.4 |
| C2 | 790 | 4 | U16206(-504,nJ6) ↓ U9202(-1272,nJ4) ↓ U9201(-2051,nJ8) ↓ U9206(-2830,nJ4) | 10 / 19.1 / 19.1 |
| C3 | 1200 | 4 | U16205(-451,nJ1) ↓ U9235(-1241,nJ4) ↓ U9222(-2042,nJ5) ↓ U9233(-2832,nJ4) | 10 / 10 / 10 |
| C4 | 1610 | 4 | U9234(-458,nJ3) ↓ U9226(-1260,nJ3) ↓ U9207(-2051,nJ3) ↓ U9208(-2830,nJ4) | 10 / 10 / 19.1 |
| C5 | 2020 | 3 | U9230(-1229,nJ1) ↓ U9236(-2031,nJ1) ↓ U9218(-2832,nJ2) | 10 / 10 |
| C6 | 2430 | 3 | U9225(-854,nJ0) ↓ U9209(-1748,nJ1) ↓ U9210(-2729,nJ1) | 10 / 16.4 |
| C7 | 2840 | 3 | U9313(-1206,nJ1) ↓ U9309(-2019,nJ1) ↓ U9310(-2832,nJ1) | 10 / 10 |
| C8 | 3250 | 4 | U9217(-451,nJ0) ↓ U9221(-1241,nJ0) ↓ U9229(-2031,nJ0) ↓ U9314(-2832,nJ1) | 10 / 10 / 10 |

- 本体零重叠（`strict_check_all.py` [本体]=0 对），无 0 紧贴；J 连接数最高的 U9333(nJ9)、U9201(nJ8)、U16206(nJ6) 置于左侧 C1/C2；PDIP-20 强连接对 U9203/U9204 同列 C1、U9209/U9210 同列 C6、同族 U9309/U9310/U9313 相邻 C7。
- 列 x 整体：380 / 790 / 1200 / 1610 / 2020 / 2430 / 2840 / 3250，统一列距 **410 mil**（列不必等距）。逐列跨列焊盘水平净距（列距 − 两列最大焊盘横向半宽）：

| 相邻列 | 列距 (mil) | 跨列焊盘水平净距 (mil) |
|---|---:|---:|
| C1→C2 | 410 | 23.1 |
| C2→C3 | 410 | 16.3 |
| C3→C4 | 410 | 23.4 |
| C4→C5 | 410 | 38.7 |
| C5→C6 | 410 | 38.4 |
| C6→C7 | 410 | 43.6 |
| C7→C8 | 410 | 52.1 |

全部 ≥10 mil（最小 16.3 mil），不依赖 y 错开侥幸合规，给真 DRC 留足余量。

---

## 5. 固定对象未动核对（board.json vs sim_dump.json 逐项）

| 类别 | 数量 | x/y/rot/layer/pins 差异项 |
|---|---:|---:|
| 板框 outline polygon（layer 11） | 1 | **0**（数组完全一致：`['R',0,0,3937.0079,3228.3465,0,0]`） |
| 排针 J20805（x=95,y=-1620,rot=90,layer=1,64pin） | 1 | **0**（x/y/rot/layer、bbox 及全部 64 焊盘坐标/net 完全一致） |

- 板框 polygon 与 J 均未列入 layout.json（保持原坐标）；`verify_led_layout.py` 固定对象检查 = OK。
- 结论：**固定对象（板框 polygon、排针 J）零变动**。其余 U/LED/Q/R/RP 共 110 个为本次授权的重排对象，全部列入 layout.json（28U + 21LED + 20Q + 40R + 1RP）。

---

## 6. 指标对比（原板 → 新布局，均越小越好）

| 指标 | 原板（board.json） | 新布局（sim_dump.json） | 变化 |
|---|---:|---:|---|
| 排针 y 偏差总和 | 23140 | 12921 | **−10219（约 −44.2%）** |
| 排针 y 偏差平均 | 964 mil | 538 mil | **−426 mil（约 −44.2%）** |
| 总网络布线跨度 | 469154 | 298011 | **−171143（约 −36.5%）** |

- 原值基线用同一工具跑原始 `B09-5_FC2_board.json`，新值跑 `sim_dump.json`；两工具为纯报告工具（退出码恒 0），数值前后对比如实记录。
- 两项指标均显著改善；最大偏差芯片由 U9210(2260 mil) 降至 U9313(1464 mil)。

---

## 7. 交付物与验证链执行记录

| 文件 | 说明 |
|---|---|
| `layout.json` | 完整 110 条：U28 + LED21 + Q20 + R40 + RP1（x/y/rot/layer）；板框/J 不列入 |
| `sim_dump.json` | board.json + layout.json 合成的完整可仿真 dump（111 器件 / 712 焊盘） |
| `report.md` | 本报告 |
| `preview.svg` | 完整布局预览（U 按 8 列着色、LED 正面分组、Q/R/RP 背面、排针 J、板框） |

执行命令（均 `python -I`，全程离线）：

1. `mkdir -p tools/B09_batch/plans/B09-5_FC2/`
2. `python -I tools/B09_batch/scratch_b095_offline/gen_layout_b095.py` → 写完整 `layout.json`（110 条）
3. `python -I tools/layout_tools/make_layout_dump.py <board.json> <layout.json> <sim_dump.json>` → rc=0
4. `python -I tools/layout_tools/verify_led_layout.py <sim_dump.json> <board.json>` → **rc=0 PASS**
5. `python -I tools/layout_tools/strict_check_all.py <sim_dump.json>` → **rc=0 PASS**
6. `python -I tools/B09_batch/scratch_b091_offline/check_uu_gap_b091.py <sim_dump.json>` → **rc=0，同层 U-U 最小 gap=12.0000 mil ≥10 mil**
7. `python -I tools/layout_tools/check_all_overlap.py <sim_dump.json>` → rc=0 PASS（附加全器件仿真）
8. `pin_deviation.py` / `wire_span.py` 新值 vs 原始 board.json → 见第 6 节
9. `python -I tools/B09_batch/scratch_b095_offline/gen_preview_b095.py <sim_dump.json> <preview.svg>` → rc=0

---

## 8. 结论

28 片 U 分 8 列本体零重叠、跨列焊盘水平净距充足，独立核对**同层 U-U 最小焊盘 gap = 12.0000 mil ≥ 10 mil（rc=0）**；LED 21 个单列分组顺序正确（数据 8 / 控制 12 / 电源 1，节距 122 / 跨组 192，LEDP1=-3140）；Q/R/RP 严格按网表 net 配对背面布置、无遗漏无重复；板框与排针零变动；**两个硬判据 verify_led_layout 与 strict_check_all 均 rc=0 PASS**，附加全器件重合仿真亦 PASS。所有数据如实汇报，未伪造。未碰 EDA。

> 说明：真 DRC 是最终判据（阶段 3 做），离线 PASS 不等同真 DRC PASS；本方案已按 `CLEARANCE_FIX_GUIDE.md` 把同层焊盘间隙目标设为 ≥10 mil（实际 12 mil）、跨列净距 ≥16 mil，留足余量。本次为纯离线阶段 A+B 规划，未执行任何真 DRC 操作。
