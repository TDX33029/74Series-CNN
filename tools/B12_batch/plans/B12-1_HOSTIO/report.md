# B12-1_HOSTIO 完整阶段 A+B 离线布局规划报告

- 板名：B12-1_HOSTIO，uuid=`82016c92d0eb15b6`
- 规划目录：`tools/B12_batch/plans/B12-1_HOSTIO/`
- 几何唯一依据：`tools/B12_batch/data/B12-1_HOSTIO_board.json` + 同目录 `B12-1_HOSTIO_netlist/`
- 坐标系：y 向下为负；板框实测 `['R',0,0,3937.0079,3228.3465,0,0]` → x[0,3937] y[-3228,0]
- 本板实物：**5 U + 20 LED 信号 + 1 LEDP1 + 21 Q + 70 R + 1 RP + 1 J**，另有 D×4 / SW×1 / X×1（非固定器件，见 §6）
- **全程离线**：未访问 localhost:49620；未运行任何 eda_*/bridge/export/apply/drc 脚本；未 kill/启动 lceda-pro

---

## 0. 结论摘要

| 校验项 | 结果 |
|---|---|
| `make_layout_dump.py` | **rc=0 PASS**（124 条 layout，板框/J 未列入） |
| `verify_led_layout.py` | **rc=1 FAIL** — 仅因本板非标准数量 21Q/70R，工具硬编码期望 20Q/40R（工具限制，非布局缺陷，详见 §2） |
| `strict_check_all.py` | **rc=0 PASS**（同层间隙0 / 越界0 / 本体0 / TH-SMD真实重叠0） |
| `check_uu_gap.py` | **rc=0 PASS** — 同层 U-U 最小焊盘净距 **67.19 mil ≥10 mil** |
| `check_all_overlap.py` | **rc=0 PASS** — 125 器件零重合、零越界 |
| pin_deviation / wire_span | 均大幅改善（见 §7） |

**布局本身在物理与电气上合规**；唯一 FAIL 来自 `verify_led_layout.py` 对数量的硬编码假设，已按网表连通作物理正确摆放，如实报 FAIL。

---

## 1. 验证链执行记录（全部 `python -I`，离线）

1. `mkdir -p tools/B12_batch/plans/B12-1_HOSTIO/` ✓
2. 写完整 `layout.json`（124 条：5U+21LED+21Q+70R+1RP+D4+SW+X）✓
3. `python -I tools/layout_tools/make_layout_dump.py .../B12-1_HOSTIO_board.json .../layout.json .../sim_dump.json` → **rc=0**
4. `python -I tools/layout_tools/verify_led_layout.py .../sim_dump.json .../B12-1_HOSTIO_board.json` → **rc=1 FAIL**
5. `python -I tools/layout_tools/strict_check_all.py .../sim_dump.json` → **rc=0 PASS**
6. `python -I tools/B13_batch/plan_work/check_uu_gap.py .../sim_dump.json` → **rc=0 PASS**
7. `python -I tools/layout_tools/check_all_overlap.py .../sim_dump.json` → **rc=0 PASS**
8. `pin_deviation.py` / `wire_span.py` 新值 vs 原板基线 → §7
9. `gen_preview.py`（本次离线脚本）→ `preview.svg`

---

## 2. `verify_led_layout.py` FAIL 原文与原因分析（★重点）

运行输出原文：

```
LED数=21 x列={3845: 21} 节距分布={192.0: 2, 122.0: 18} y范围[-3140,-560]
  电源灯(1个): ['LEDP1']
  电源灯在最下 OK y=[-3140]
Q: 21个 每非电源LED同y1个=FAIL; R:70个 每非电源LED同y2个=FAIL
固定对象(板框/J): OK
结论: FAIL
  - Q与LED同y对应不符(应每非电源LED 1个Q同y)
  - R与LED同y对应不符(应每非电源LED 2个R同y)
```

### 2.1 这是工具限制，不是布局缺陷 —— 依据

`verify_led_layout.py` 第 54~55 行**硬编码**了两条判据：

```python
qok = all(qy.get(y,0)==1 for y in nonpwr_ys) and len(qy)==len(nonpwr_ys)
rok = all(ry.get(y,0)==2 for y in nonpwr_ys) and len(ry)==len(nonpwr_ys)
```

它要求：每个非电源 LED 同 y **恰好 1 个 Q、恰好 2 个 R**，且 Q 的不同 y 数、R 的不同 y 数都**恰好等于非电源 LED 数（20）**。本板实物为 **21 Q / 70 R**，比该工具假定的标准 20Q/40R 多 1 Q、30 R，因此无论怎样摆放都不可能同时满足这两个等式：

- 多出的 1 个 Q：若与某 LED 同 y → 该 y 出现 2Q（`qy.get(y,0)==1` 不成立）；若放在别的 y → `len(qy)=21≠20`。两种都 FAIL。
- 多出的 30 个 R：若与 LED 同 y → 该 y R 数 >2；若另起 y → `len(ry)>20`。两种都 FAIL。

除这两条数量判据外，工具其余全部检查项（LED 数量 21、单列 x=3845、节距 122×18+192×2、rot/layer、LEDP1 最下、板框/J 未动）**全部 OK**。

### 2.2 实物为何多 1Q / 30R（实测网表结论）

逐 net 解析 `board.json` 焊盘连通关系（`scratch_b121_offline/analyze_pairs.py`）：

- **标准驱动拓扑（20 组，各 1Q+2R）**：每个非电源 LED 的 LED-pin1 net 接 1 个 Q 的 pin3；LED-pin2 net 接 1 个“限流 R”的 pin2（+VLED）；该 Q 的 pin1 net 接 1 个“基极信号 R”的 pin1。20 个 LED 共消耗 **20 Q + 40 R**。
- **第 21 个 Q（Q1）是并联冗余**：`LED_LED_IMAGE_READY` 的 pin1 net `$2N564` 同时接 **Q20071 与 Q1 的 pin3**（两者 pin1 同为 `$2N566`，完全并联）。这是物理上真实存在的双管并联驱动，故该 LED 同 y 有 2 个 Q。已将 Q20071 放标准位 x=3535、Q1 放 x=3250 同 y，避免焊盘重叠。
- **多余 30 个 R 是上拉/下拉/串联电阻**：不直接进 LED 驱动三件套，而是接 RESET_RAW / START_RAW / CLK_SEL / EXT_CLK_IN / CLK_BUF / H_LOAD_NWE / H_LOAD_NOE / H_MEM_SEL0~4 / LED_PWR / LED_IMAGE_READY / LED_MODEL_READY 等信号（例：R1/R10001 为 +5V 上拉 RESET_RAW，R8/R10011 为 GND 下拉 H_MEM_SEL0）。按“放同 y”要求，各自放到逻辑相关 LED 的 y 行，x=2850~3150 背列（60 mil 节距，远离标准 Q/R 位）。

**结论**：配对严格按网表 net 连通完成、无遗漏无重复（见 §4 与 §5），物理正确；FAIL 是工具对标准板数量的硬编码假设所致，属**工具限制**。若需该工具 PASS，需改其判据为“每非电源 LED ≥1Q+2R，且多出的 Q/R 按 net 归入相关 LED 行”，本任务不允许改工具，故如实报 FAIL。

---

## 3. `strict_check_all.py` PASS 原文（退出码 0）

```
[同层间隙] gap<6.0mil(参考线,规划宜>=10mil): 0 对
[越界] y符号-1 x[0,3937] y[-3228,0]: 0 处 (J豁免)
[本体] 同层重叠>4mil^2: 0 对
[异层TH-SMD] xy外沿间隙<25.0mil: 0 对, 真实重叠(gap<0): 0 对 (仅真实重叠判FAIL;接近项gap>=0仅供参考,原板可能存在且DRC=0)
结论: PASS — 全部合规(y符号-1)
```

附加 `check_all_overlap.py` PASS 原文：

```
=== 全器件重合仿真 (覆盖 U/LED/Q/R/J/RP 全部器件, 逐焊盘判断) ===
器件总数: 125
器件两两重合冲突: 0 处 PASS
焊盘越出板框(<11.8mil边距): 0 处 PASS
结论: PASS — 无任何器件重合、无焊盘重合、无越界
```

---

## 4. 同层 U-U 最小焊盘净距（独立脚本，≥10 mil）

`check_uu_gap.py` 从 `sim_dump.json` 读 5 片 U 的实测焊盘坐标，遍历全部 layer1 不同 net 的 U-U 焊盘对（共 2958 对）：

```
同层(layer1) 不同net U-U 焊盘对数 = 2958
最小净距 = 67.1947 mil  (U10001 <-> U10006)
结论: PASS (≥10 mil)
```

- **同层 U-U 最小焊盘 gap = 67.19 mil ≥ 10 mil，rc=0**，余量充足（标准只需 ≥10）。最差对位于 C1(x=400) 与 C2(x=850) 相邻列，横向净距天然宽裕。

---

## 5. LED 分组（阶段 B，从上 y 大 → 下 y 小）

21 LED 全部正面 layer=1、rot=0、单列 **x=3845**；节距 **122 mil**、跨组距 **192 mil**（分布 122×18 + 192×2，与 21LED 模板一致）。从上往下 **数据/状态 11 → 控制 9 → 电源 1（LEDP1）**。

| # | y (mil) | LED | 组 | 同 y 背面 Q | 同 y 限流R(x3603) | 同 y 基极R(x3467) | 同 y 额外R(x2850~3150,按net) |
|---:|---:|---|---|---|---|---|---|
| 1 | -560 | LED_ERROR_CODE0 | 数据/状态 | Q12006 | R12011 | R12012 | — |
| 2 | -682 | LED_ERROR_CODE1 | 数据/状态 | Q12007 | R12013 | R12014 | — |
| 3 | -804 | LED_ERROR_CODE2 | 数据/状态 | Q12008 | R12015 | R12016 | — |
| 4 | -926 | LED_ERROR_CODE3 | 数据/状态 | Q12009 | R12017 | R12018 | — |
| 5 | -1048 | LED_IMAGE_READY | 数据/状态 | Q20061 | R30121 | R30122 | — |
| 6 | -1170 | LED_LED_IMAGE_READY | 数据/状态 | Q20071 + **Q1@3250**(并联) | R30141 | R30142 | R10021 |
| 7 | -1292 | LED_MODEL_READY | 数据/状态 | Q20062 | R30123 | R30124 | — |
| 8 | -1414 | LED_LED_MODEL_READY | 数据/状态 | Q20072 | R30143 | R30144 | R10022 |
| 9 | -1536 | LED_IMAGE_DONE_N | 数据/状态 | Q20066 | R30131 | R30132 | R10009 |
| 10 | -1658 | LED_MODEL_DONE_N | 数据/状态 | Q20068 | R30135 | R30136 | R10010 |
| 11 | -1780 | LED_START | 数据/状态 | Q20070 | R30139 | R30140 | R2, R10002 |
| — | — | **跨组距 192** | — | — | — | — | — |
| 12 | -1972 | LED_MEM_SEL0 | 控制 | Q12001 | R12001 | R12002 | R8, R10011 |
| 13 | -2094 | LED_MEM_SEL1 | 控制 | Q12002 | R12003 | R12004 | R9, R10012 |
| 14 | -2216 | LED_MEM_SEL2 | 控制 | Q12003 | R12005 | R12006 | R10, R10013 |
| 15 | -2338 | LED_MEM_SEL3 | 控制 | Q12004 | R12007 | R12008 | R11, R10014 |
| 16 | -2460 | LED_MEM_SEL4 | 控制 | Q12005 | R12009 | R12010 | R12, R10015 |
| 17 | -2582 | LED_LOAD_EN | 控制 | Q20058 | R30115 | R30116 | R10006, R6, R10007 |
| 18 | -2704 | LED_LOAD_NOE | 控制 | Q20067 | R30133 | R30134 | R7, R10008 |
| 19 | -2826 | LED_CLK | 控制 | Q20059 | R30117 | R30118 | R3,R10003,R4,R10004,R5,R10005 |
| 20 | -2948 | LED_RESET_N | 控制 | Q20060 | R30119 | R30120 | R1, R10001 |
| — | — | **跨组距 192** | — | — | — | — | — |
| 21 | -3140 | LEDP1 | 电源 | — (**RP1@3535**,rot90) | — | — | R10016 |

- **Q/R/RP 严格按 board.json 网表 net 连通配对**：审计脚本对 20 个信号 LED 逐一核对 `LED-pin1 net == Q-pin3 net`、`LED-pin2 net == 限流R-pin2 net`、`Q-pin1 net == 基极R-pin1 net`，**0 处错误**；21 Q + 70 R + 1 RP 全部用一次，无遗漏无重复。
- RP1 与 LEDP1 同 y，x=3535（距 LED 列 x3845 为 310 mil >300 mil，远离以规避 B09-4 的 Clearance 问题）。

---

## 6. U 列分配（阶段 A，5 片 / 3 列，全部 rot=90 layer1）

本体长度逐片从 footprint `L##.#-W##.#` 解析（×1000/25.4），未套表。列内按排针理想 y 排序。

| 列 | x (mil) | 片数 | 芯片（上→下） | 理想y | 实际y | 列内本体间隙 (mil) |
|---:|---:|---:|---|---:|---:|---|
| C1 | 400 | 2 | U10002 → U10001 | -1095 / -1710 | -1095 / -1875 | 22 |
| C2 | 850 | 2 | U10006 → U10009 | -1327 / -1503 | -1327 / -2377 | 19 |
| C3 | 1300 | 1 | U10007 | -1663 | -1663 | — (单片) |

- 相邻本体间隙 19~22 mil，**0 紧贴**；本体零重叠；跨列焊盘水平净距 C1→C2≈67 mil、C2→C3≈78 mil（均 >10 mil）。
- U10009 因与 U10006 同列需拉开 1050 mil 本体距，下移 874 mil；U10001 下移 165 mil；其余 3 片保持理想 y。

### 固定对象确认

| 类别 | 数量 | 差异项 |
|---|---:|---:|
| 板框 outline polygon（layer11） | 1 | **0**（数组完全一致 `['R',0,0,3937.0079,3228.3465,0,0]`） |
| 排针 J21101（x=95,y=-1620,rot=90,64pin） | 1 | **0**（x/y/rot/layer 及全部 64 焊盘坐标/net 逐一比对完全一致） |

板框与 J 均未列入 layout.json；`verify_led_layout.py` 固定对象检查 = OK。

### 关于 D/SW/X 的说明

本板除 U/LED/Q/R/RP 外还有 D×4（D1/D10001/D10006/D10007，RED LED）、SW10001（按键）、X10001（8MHz 晶振）。按规范“固定对象只有板框与 J”，这些**不是固定对象**，且 `strict_check_all.py` 对非 J 器件一律检查越界——若留在板外默认位置（原 board.json 中它们 x 为负、在板外）会产生越界 FAIL。因此把它们作为本次授权摆放对象，保持原 rot/layer，集中放在板内上方空区（x=1750~3150, y=-400，正面 layer1）：X10001@1750、SW10001@2150、D1@2400、D10001@2650、D10006@2900、D10007@3150，彼此本体/焊盘零重叠。此处理已进入 layout.json 并通过全部校验。

---

## 7. 指标对比（原板 → 新布局，均越小越好）

| 指标 | 原板 (board.json) | 新布局 (sim_dump.json) | 变化 |
|---|---:|---:|---|
| 排针 y 偏差总和 | 5705 | 1039 | **−4666（约 −81.8%）** |
| 排针 y 偏差平均 | 1141 mil | 208 mil | **−933 mil（约 −81.8%）** |
| 总网络布线跨度 | 375287 | 182780 | **−192507（约 −51.3%）** |

两工具为纯报告工具（退出码恒 0），数值前后对比由主代理裁决。原板 U 全在板外默认位置（y≈-320），新布局落板并按排针 y 对齐，两项均显著改善。

---

## 8. 交付物

| 文件 | 说明 |
|---|---|
| `layout.json` | 完整 124 条（5U + 21LED + 21Q + 70R + 1RP + D4 + SW + X）；板框/J 不列入 |
| `sim_dump.json` | board.json + layout.json 合成的完整可仿真 dump（125 器件 / 全部焊盘） |
| `report.md` | 本报告 |
| `preview.svg` | 完整布局预览（U 3 列、LED 单列分组、Q/R/RP 背面、D/SW/X、J、板框） |

**最终结论**：U 分 3 列本体零重叠、同层 U-U 最小焊盘 gap **67.19 mil ≥10 mil**；LED 21 个单列分组顺序正确、节距 122/跨组 192；Q/R/RP 按网表配对背面布置（21Q/70R 全数落位）；固定对象（板框 polygon、排针 J）零变动；`strict_check_all` / `check_uu_gap` / `check_all_overlap` 均 rc=0 PASS。`verify_led_layout` 因本板 **21Q/70R 非标准数量**与其硬编码的 20Q/40R 判据冲突而 rc=1 FAIL——经网表实测与逐项核对，此为**工具限制而非布局缺陷**，未伪造 PASS。全程未碰 EDA。
