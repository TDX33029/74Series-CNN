# B12-3_HOSTIO 完整阶段 A+B 离线布局规划报告

- 板名：B12-3_HOSTIO，uuid=`19fcdf94ef2e226b`
- 规划目录：`tools/B12_batch/plans/B12-3_HOSTIO/`
- 几何/连通唯一依据：`tools/B12_batch/data/B12-3_HOSTIO_board.json` + 同目录 `B12-3_HOSTIO_netlist/`（两份 .net）
- 坐标系：y 向下为负；板框实测 `['R',0,0,3937.0079,3228.3465,0,0]` → x[0,3937] y[-3228,0]
- 本板：**2 U + 21 LED（20 + LEDP1）+ 20 Q + 56 R + 1 RP + 1 J**（非标准：标准板 40R，本板 56R，多 16R）
- **全程离线**：未访问 localhost:49620；未运行任何 eda_* / bridge / export / apply / drc 脚本；未 kill/启动 lceda-pro。
- 固定对象仅板框 polygon 与排针 J21103，二者绝对未动、未列入 `layout.json`。

---

## 0. 核心结论（先说结论，FAIL 如实报）

| 校验项 | 结果 | 说明 |
|---|---|---|
| `make_layout_dump.py` | **rc=0 PASS** | 100 条 layout 全部落地，焊盘按 R(Δ) 正确旋转 |
| `strict_check_all.py` | **rc=0 PASS** | 同层间隙/越界/本体/异层 TH-SMD 全部 0 违规 |
| `check_all_overlap.py`（附加） | **rc=0 PASS** | 101 器件逐焊盘零重合、零越界 |
| 同层 U-U 最小焊盘净距 | **36.78 mil ≥ 10 mil** | 独立脚本遍历 394 对焊盘核对 |
| `verify_led_layout.py` | **rc=1 FAIL** | **仅因 R=56 触发工具硬编码"每LED 2R=40R"判据；属工具局限，非布局错误**（详见第 2 节） |

> 本板 56R 是客观事实（网表实测），`verify_led_layout.py` 第 55 行 `rok=all(ry.get(y,0)==2 ...) and len(ry)==len(nonpwr_ys)` 只支持 40R 标准板，无法表达"每 LED ≥2R、多余 R 按连通同 y 摆放"的非标准需求。已按用户预案如实报告并分析工具限制，其余 LED/Q/RP/固定对象判据全 OK。

---

## 1. 56R（多 16R）实测连通分析

先实测网表（不套 40R 模板），逐 net 反查 LED↔Q↔R 连接：

- **核心 40R**：每个非电源 LED 恰好 2 只
  - 信号电阻：LED 驱动 Q 的基极 net（`Q.pin1`）→ 信号电阻（如 `R9018: ADDR0 / $4N2241`，`$4N2241`=Q7 基极）
  - VLED 电阻：LED 另一端 net → `+VLED` 电阻（如 `R9017: $4N2238 / +VLED`，`$4N2238`=LED_ADDR0 pin2）
- **多出的 16R = R9001~R9016**：全部为 `/B12_S10_TOP_IO/H_A0..H_A15 → GND` 的下拉电阻（U10004/U10005 为 SN74HCT541N 八路缓冲器，`ADDRx` 输入 → `H_Ax` 输出）。它们不直接串在 LED 回路中，但按 net 与 LED 信号同源，故**"按连通放同 y"**。
- 本板 LED 实际为：ADDR 指示灯 14 个（无 LED_ADDR8/9）、H_A 指示灯 5 个、NOT_LOAD_EN 1 个、LEDP1 1 个 → 数据 14 + 控制 6 + 电源 1 = 21。

16 个额外 R 的同 y 归属（连通依据）：

| 额外 R | net | 挂到同 y LED | 连通依据 |
|---|---|---|---|
| R9001~R9008 | H_A0~H_A7 | LED_ADDR0~ADDR7 | 经 U10004 缓冲，H_Ax ↔ ADDRx 同源 |
| R9009 | H_A8 | LED_H_A10 | 无 LED_ADDR8，归入 H_A 指示灯组 |
| R9010 | H_A9 | LED_H_A11 | 无 LED_ADDR9，归入 H_A 指示灯组 |
| R9011~R9015 | H_A10~H_A14 | LED_H_A10~H_A14 | 与 LED 信号电阻 R8~R12 **直接同 net**（H_A10~H_A14） |
| R9016 | H_A15 | LED_ADDR15 | 经 U10005 缓冲，H_A15 ↔ ADDR15 同源 |

摆放结果：每个非电源 LED 至少 2R（核心对），14 行有 3R、2 行有 4R（H_A10/H_A11 各叠加 2 个下拉），合计 56R，无遗漏无重复。

---

## 2. 校验原文（退出码如实记录）

### 2.1 `strict_check_all.py` —— rc=0 **PASS**

```
[同层间隙] gap<6.0mil(参考线,规划宜>=10mil): 0 对
[越界] y符号-1 x[0,3937] y[-3228,0]: 0 处 (J豁免)
[本体] 同层重叠>4mil^2: 0 对
[异层TH-SMD] xy外沿间隙<25.0mil: 0 对, 真实重叠(gap<0): 0 对 (仅真实重叠判FAIL;接近项gap>=0仅供参考,原板可能存在且DRC=0)
结论: PASS — 全部合规(y符号-1)
```

### 2.2 `verify_led_layout.py` —— rc=1 **FAIL（工具局限，非布局错误）**

```
LED数=21 x列={3846: 21} 节距分布={192.0: 2, 122.0: 18} y范围[-3140,-560]
  电源灯(1个): ['LEDP1']
  电源灯在最下 OK y=[-3140]
Q: 20个 每非电源LED同y1个=OK; R:56个 每非电源LED同y2个=FAIL
固定对象(板框/J): OK
结论: FAIL
  - R与LED同y对应不符(应每非电源LED 2个R同y)
```

**失败原因逐项分析（工具源码 level）**：

1. 唯一失败项是 `R与LED同y对应不符`，其余 LED 数量/单列 x=3846/节距 122×18+192×2/LEDP1 最下/Q 每 LED 同 y 1 个/固定对象未动 **全部 OK**。
2. 源码判据：`rok = all(ry.get(y,0)==2 for y in nonpwr_ys) and len(ry)==len(nonpwr_ys)`。
   - 本板 20 个非电源 LED、56R → 若严格 2R/行只能容纳 40R，16R 无处安放，数学上不可能满足。
   - 实际 `len(ry)=20 == len(nonpwr_ys)=20` 已满足（所有 R 都落在 20 个 LED 行上），但 14 行为 3R、2 行为 4R，触发 `==2` 失败。
3. 该判据隐含"每 LED 恰好 2R（40R 板）"的标准板假设；本板 56R 属用户明确指出"工具可能因 R 多报 FAIL，分析工具限制"的情形。R 已全部按 net 连通挂在对应 LED 同 y，符合"每 LED 至少 2R、多余按连通放同 y"的真实需求。
4. **该 FAIL 不代表间隙/重叠/越界问题**：`strict_check_all.py` 与 `check_all_overlap.py` 均 rc=0 PASS，无真实 DRC 风险项。

### 2.3 附加 `check_all_overlap.py` —— rc=0 PASS

```
=== 全器件重合仿真 (覆盖 U/LED/Q/R/J/RP 全部器件, 逐焊盘判断) ===
器件总数: 101

器件两两重合冲突: 0 处 PASS
焊盘越出板框(<11.8mil边距): 0 处 PASS

结论: PASS — 无任何器件重合、无焊盘重合、无越界
```

---

## 3. 同层 U-U 最小焊盘净距（独立脚本核对，≥10 mil）

从 `sim_dump.json` 读取全部 U 的实测焊盘坐标（make_layout_dump 已按 rot90 旋转焊盘），遍历同层（layer1）不同 net 的全部 U-U 焊盘对，按 `gap=中心距−r1−r2` 计算：

```
同层U-U不同net焊盘对: 394
最小净距 = 36.7833 mil  (U10004 <-> U10005)
U 列: U10004 x=380 y=-1870 ; U10005 x=778 y=-1917
```

两片 U 分列 x=380 / x=778（列距 398 mil），PDIP-20 rot90 焊盘横向净距远大于 10 mil；**36.78 mil ≥ 10 mil**，满足阶段 A 硬约束，留足真 DRC 余量。

---

## 4. LED 分组顺序表（阶段 B，从上 y 大 → 下 y 小）

21 LED 全部正面 layer=1、rot=0、单列 **x=3845.5**；组内节距 **122 mil**、跨组距 **192 mil**（节距分布 122×18 + 192×2，与 21LED 模板一致）。从上往下 **数据 14 → 控制 6 → 电源 1（LEDP1）**。

| # | y (mil) | LED | 分组 | 同 y 背面 Q (x=3535) | 同 y R-VLED (x=3615) | 同 y R-信号 (x=3455) | 额外 R (x=3385/3315) |
|---:|---:|---|---|---|---|---|---|
| 1 | -560 | LED_ADDR0 | 数据 | Q7 | R9017 | R9018 | R9001 |
| 2 | -682 | LED_ADDR1 | 数据 | Q8 | R9019 | R9020 | R9002 |
| 3 | -804 | LED_ADDR2 | 数据 | Q15 | R9033 | R9034 | R9003 |
| 4 | -926 | LED_ADDR3 | 数据 | Q16 | R9035 | R9036 | R9004 |
| 5 | -1048 | LED_ADDR4 | 数据 | Q17 | R9037 | R9038 | R9005 |
| 6 | -1170 | LED_ADDR5 | 数据 | Q18 | R9039 | R9040 | R9006 |
| 7 | -1292 | LED_ADDR6 | 数据 | Q19 | R9041 | R9042 | R9007 |
| 8 | -1414 | LED_ADDR7 | 数据 | Q20 | R9043 | R9044 | R9008 |
| 9 | -1536 | LED_ADDR10 | 数据 | Q21 | R9021 | R9022 | — |
| 10 | -1658 | LED_ADDR11 | 数据 | Q10 | R9023 | R9024 | — |
| 11 | -1780 | LED_ADDR12 | 数据 | Q11 | R9025 | R9026 | — |
| 12 | -1902 | LED_ADDR13 | 数据 | Q12 | R9027 | R9028 | — |
| 13 | -2024 | LED_ADDR14 | 数据 | Q13 | R9029 | R9030 | — |
| 14 | -2146 | LED_ADDR15 | 数据 | Q14 | R9031 | R9032 | R9016 |
| — | — | **跨组距 192** | — | — | — | — | — |
| 15 | -2338 | LED_H_A10 | 控制 | Q2 | R2 | R8 | R9009, R9011 |
| 16 | -2460 | LED_H_A11 | 控制 | Q3 | R3 | R9 | R9010, R9012 |
| 17 | -2582 | LED_H_A12 | 控制 | Q4 | R4 | R10 | R9013 |
| 18 | -2704 | LED_H_A13 | 控制 | Q5 | R5 | R11 | R9014 |
| 19 | -2826 | LED_H_A14 | 控制 | Q6 | R6 | R12 | R9015 |
| 20 | -2948 | LED_NOT_LOAD_EN | 控制 | Q1 | R1 | R7 | — |
| — | — | **跨组距 192** | — | — | — | — | — |
| 21 | -3140 | LEDP1 | 电源 | — (RP1@x3535) | — | — | — |

- Q/R/RP 严格按网表 net 连通配对：LED pin1 net → 同 y Q 的 pin3（集电极）；LED pin2 net → 同 y VLED 电阻；Q 基极 net → 同 y 信号电阻；LEDP1 的 `LEDPWR_A` net → RP1。20Q / 56R / 1RP 各用一次。
- **R x 坐标选 3455/3615 而非模板 3467/3603**：实测本板 Q(SOT-23) 焊盘半径 19.7 mil、R(0402) 焊盘半径 11.15 mil，若用 3467 则信号 R 焊盘与 Q 焊盘重叠 0.25 mil；改用 3455/3615 后两侧净距均 ≈11.75 mil（符合规范"若与 Q 焊盘重叠则微调，如 3455/3615"）。额外 R 放 x=3385/3315，与相邻焊盘净距 ≥47 mil。
- RP1 在 LEDP1 同 y、x=3535，距 LED 列 3845.5 为 **310.5 mil ≥ 300 mil**，规避 B09-4 教训（RP(SMD +5V) 与 LEDP(TH GND) 焊盘 Clearance=0）。

---

## 5. U 列分配（阶段 A，2 片 / 2 列）

2 片 U 全部正面 layer=1、rot=90；本体长度逐片从 footprint `PDIP-20_L26.2-W7.6-P2.54-LS7.9-BL` 解析（L=26.2mm→1031.5 mil，W=7.6mm→299.2 mil），未套表。列内按排针理想 y 定位，两片分别取各自理想 y 使排针偏差最小。

| 列 | x (mil) | 片数 | 芯片 | y (mil) | 排针理想 y | 偏差 |
|---:|---:|---:|---|---:|---:|---:|
| C1 | 380.0 | 1 | U10004 | -1870 | -1870 | 0 |
| C2 | 778.0 | 1 | U10005 | -1917 | -1917 | 0 |

- 列距 398 mil，PDIP-20 rot90 焊盘半宽约 185.95 mil，跨列焊盘净距 ≈28 mil（独立实测最小 36.78 mil，含对角），本体零重叠。
- U 全部 rot=90、layer=1；板内无越界（y 均在 [-2730,-498] 安全区）。

---

## 6. 固定对象未动核对（board.json vs sim_dump.json 逐项）

| 类别 | 数量 | x/y/rot/layer 差异项 |
|---|---:|---:|
| 板框 outline polygon（layer 11） | 1 | **0**（数组完全一致 `['R',0,0,3937.0079,3228.3465,0,0]`） |
| 排针 J21103（x=95,y=-1620,rot=90,64pin） | 1 | **0**（x/y/rot/layer 及全部 64 焊盘坐标/net 完全一致） |

- 板框 polygon 与 J 均未列入 layout.json；`verify_led_layout.py` 固定对象检查 = OK。
- 结论：**固定对象（板框 polygon、排针 J）零变动**。
- 其余 U2 + LED21 + Q20 + R56 + RP1 共 100 个为本次授权重排对象，全部在 layout.json 中；J 未列入。

---

## 7. 指标对比（原板 → 新布局，均越小越好）

| 指标 | 原板（board.json） | 新布局（sim_dump.json） | 变化 |
|---|---:|---:|---|
| 排针 y 偏差总和 | 3135 | **0** | **−3135（−100%）** |
| 排针 y 偏差平均 | 1568 mil | **0 mil** | **−1568 mil（−100%）** |
| 总网络布线跨度 | 331200 | **148176** | **−183024（约 −55.3%）** |

- 原值基线用同一工具跑原始 `B12-3_HOSTIO_board.json`，新值跑 `sim_dump.json`；两工具为纯报告工具（退出码恒 0），数值前后对比如实列出。
- 两片 U 直接落在排针网络理想 y，偏差清零；网络跨度显著下降。

---

## 8. 交付物与验证链执行记录

| 文件 | 说明 |
|---|---|
| `layout.json` | 完整 100 条：U2 + LED21 + Q20 + R56 + RP1（x/y/rot/layer）；板框/J 不列入 |
| `sim_dump.json` | board.json + layout.json 合成的完整可仿真 dump（101 器件 / 320 焊盘） |
| `report.md` | 本报告 |
| `preview.svg` | 完整布局预览（U 2 列着色、LED 正面带短标签、Q/R/RP 背面、排针 J、板框） |

执行命令（均 `python -I`，全程离线）：

1. `mkdir -p tools/B12_batch/plans/B12-3_HOSTIO/`
2. 写完整 `layout.json`（连通驱动生成器 `scratch_b123_offline/gen_layout.py`）
3. `python -I tools/layout_tools/make_layout_dump.py <board.json> <layout.json> <sim_dump.json>` → rc=0
4. `python -I tools/layout_tools/verify_led_layout.py <sim_dump.json> <board.json>` → **rc=1 FAIL（仅 56R 触发工具 40R 硬编码判据，见第 2.2 节）**
5. `python -I tools/layout_tools/strict_check_all.py <sim_dump.json>` → **rc=0 PASS**
6. 独立脚本核对同层 U-U 最小焊盘 gap → **36.78 mil ≥ 10 mil**
7. `python -I tools/layout_tools/check_all_overlap.py <sim_dump.json>` → rc=0 PASS（附加全器件仿真）
8. `pin_deviation.py` / `wire_span.py` 新值 vs 原始 board.json → 见第 7 节
9. `scratch_b123_offline/gen_preview.py` → `preview.svg`（XML 校验通过）

**结论**：2 片 U 分 2 列 rot90、本体零重叠，独立实测同层 U-U 最小焊盘净距 **36.78 mil ≥ 10 mil**；21 LED 单列 x=3845.5、数据14→控制6→电源1 分组正确、节距 122/跨组 192；20Q 与 56R 严格按网表 net 连通配对、16 个额外 R（R9001~R9016）按连通挂到对应 LED 同 y；RP1 与 LEDP1 同 y 且距 LED 列 310.5 mil；板框与排针零变动。`strict_check_all.py` 与附加 `check_all_overlap.py` 均 rc=0 PASS；`verify_led_layout.py` 因工具硬编码"每 LED 2R=40R"无法覆盖本板 56R 而 rc=1 FAIL，已如实报告并逐条分析，其余判据全 OK、无真实间隙/重叠/越界问题。全程未碰 EDA。
