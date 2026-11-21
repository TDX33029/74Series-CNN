# B11-2_BUSFAB 完整阶段 A+B 离线布局规划报告

- 板名：B11-2_BUSFAB，uuid=`2e26629e9e9ccc81`
- 规划目录：`tools/B11_batch/plans/B11-2_BUSFAB/`
- 几何唯一依据：`tools/B11_batch/data/B11-2_BUSFAB_board.json` + 同目录 `B11-2_BUSFAB_netlist/`（+ `B11-2_BUSFAB_baseline.txt`）
- 坐标系：y 向下为负；板框实测 `['R',0,0,3937.0079,3228.3465,0,0]` → x[0,3937] y[-3228,0]
- 本板：8 U + 21 LED（20 非电源 + LEDP1）+ 20 Q + 40 R + 1 RP + 1 J，器件总数 91
- **全程纯离线**：未访问 localhost:49620；未运行任何 eda_*/bridge/export/apply/drc；未 kill/启动 lceda-pro
- 固定对象仅板框 polygon 与排针 J21002，二者绝对不动、不列入 layout.json

---

## 0. 规划要点与过程

- U 全部 rot=90 / layer1，分 **4 列**（x=380/800/1220/1640，每列 2 片），集中在板左侧，远离背面 Q/R 区（x≈3467~3603）。
- 列内按"排针理想 y"排序：U12014/U12012 → U12504/U12010 → U12501/U12011 → U12502/U12004（理想 y 由 J 网络逐片计算）。
- LED 21 个全部正面 layer1、rot=0、单列 x=3845.5，组内节距 122 mil、跨组距 192 mil（分布 122×18 + 192×2），顺序按内部 net 编号，与样板 B08-3_FC1 同构板完全一致。
- Q/R/RP 背面 layer2、rot=90，严格按网表 net 配对：LED pin1→Q pin3、LED pin2→R(+VLED) pin2、Q pin1→R(信号) pin1；20 Q / 40 R 各用一次无遗漏。
- 过程修正：初版 C1 本体间隙偏大（~42 mil）；收紧至规范 8~12 mil 时 U12014 曾贴顶越界（DIP-14 旋转后焊盘 y 半跨为 331.5 mil），已将 C1 两片下移至 y=-360/-1128 并复跑全链至 PASS。最终列内本体间隙 10.1~10.7 mil。

## 1. 硬判据校验 PASS 原文（退出码 0）

### 1.1 `verify_led_layout.py`（LED/Q/R/RP 规范）—— rc=0 PASS

```
LED数=21 x列={3846: 21} 节距分布={192.0: 2, 122.0: 18} y范围[-3140,-560]
  电源灯(1个): ['LEDP1']
  电源灯在最下 OK y=[-3140]
Q: 20个 每非电源LED同y1个=OK; R:40个 每非电源LED同y2个=OK
  每个电源灯都有同y RP OK
固定对象(板框/J): OK
结论: PASS — LED/Q/R/RP布局全部符合规范
```

### 1.2 `strict_check_all.py`（同层间隙 / 越界 / 本体 / 异层 TH-SMD）—— rc=0 PASS

```
[同层间隙] gap<6.0mil(参考线,规划宜>=10mil): 0 对
[越界] y符号-1 x[0,3937] y[-3228,0]: 0 处 (J豁免)
[本体] 同层重叠>4mil^2: 0 对
[异层TH-SMD] xy外沿间隙<25.0mil: 0 对, 真实重叠(gap<0): 0 对 (仅真实重叠判FAIL;接近项gap>=0仅供参考,原板可能存在且DRC=0)
结论: PASS — 全部合规(y符号-1)
```

### 1.3 附加复核 `check_all_overlap.py`（全器件逐焊盘仿真）—— rc=0 PASS

```
=== 全器件重合仿真 (覆盖 U/LED/Q/R/J/RP 全部器件, 逐焊盘判断) ===
器件总数: 91
器件两两重合冲突: 0 处 PASS
焊盘越出板框(<11.8mil边距): 0 处 PASS
结论: PASS — 无任何器件重合、无焊盘重合、无越界
```

## 2. 同层 U-U 最小焊盘净距（独立脚本核对，≥10 mil）

从 `sim_dump.json` 读取 8 片 U 共 120 个已按 rot 旋转的实测焊盘坐标，遍历同层（layer1）不同 net 的全部 U-U 焊盘对，按 `gap = 中心距 − r1 − r2`（r = max(pad[1],pad[2])/2）计算：

```
U焊盘数=120  U-U同层不同net焊盘对=6153
最小净距 = 39.1064 mil  (U12004 <-> U12502)
最差 5 对: 39.106/39.108/43.912/43.912/43.912 mil
```

**同层 U-U 最小焊盘 gap = 39.11 mil ≥ 10 mil，满足硬约束**（C4 列内相邻 DIP-16 对；跨列最小约 43.9 mil）。异层 TH-SMD 接近项 0 对。

## 3. LED 分组顺序表（阶段 B，从上 y 大 → 下 y 小）

21 个 LED 全部 x=3845.5、layer1、rot=0；组内 122 mil / 跨组 192 mil。从上往下为"请求/MEM 指示 11 → 控制线指示 9 → 电源 1（LEDP1）"。Q 均 x=3535、R 均 x=3603(+VLED)/3467(信号)、RP1 x=3535，全部 layer2/rot90。

| # | y (mil) | LED | 分组 | 同 y Q | 同 y R(+VLED) | 同 y R(信号) |
|---:|---:|---|---|---|---|---|
| 1 | -560 | LED_C2_MEM_REQ | 请求/MEM | Q11010 | R11019 | R11020 |
| 2 | -682 | LED_FC_MEM_REQ | 请求/MEM | Q11011 | R11021 | R11022 |
| 3 | -804 | LED_POOL_MEM_REQ | 请求/MEM | Q11012 | R11023 | R11024 |
| 4 | -926 | LED_C2_MEM_WE | 请求/MEM | Q11020 | R11039 | R11040 |
| 5 | -1048 | LED_FC2_BUSY | 请求/MEM | Q11022 | R11043 | R11044 |
| 6 | -1170 | LED_FC1_MEM_REQ | 请求/MEM | Q11025 | R11049 | R11050 |
| 7 | -1292 | LED_REQ_A | 请求/MEM | Q11026 | R11051 | R11052 |
| 8 | -1414 | LED_REQ_B | 请求/MEM | Q11027 | R11053 | R11054 |
| 9 | -1536 | LED_REQ_C | 请求/MEM | Q11028 | R11055 | R11056 |
| 10 | -1658 | LED_FC2_MEM_REQ | 请求/MEM | Q11029 | R11057 | R11058 |
| 11 | -1780 | LED_REQ | 请求/MEM | Q11030 | R11059 | R11060 |
| — | — | 跨组距 192 | — | — | — | — |
| 12 | -1972 | LED_C1_MEM_REQ | 控制线 | Q11031 | R11061 | R11062 |
| 13 | -2094 | LED_POOL1_MEM_REQ | 控制线 | Q11032 | R11063 | R11064 |
| 14 | -2216 | LED_POOL2_BUSY | 控制线 | Q11033 | R11065 | R11066 |
| 15 | -2338 | LED_POOL2_MEM_REQ | 控制线 | Q11034 | R11067 | R11068 |
| 16 | -2460 | LED_C2_BUSY_N | 控制线 | Q11035 | R11069 | R11070 |
| 17 | -2582 | LED_C1_BUSY_N | 控制线 | Q11036 | R11071 | R11072 |
| 18 | -2704 | LED_WE1 | 控制线 | Q11037 | R11073 | R11074 |
| 19 | -2826 | LED_WE12 | 控制线 | Q11038 | R11075 | R11076 |
| 20 | -2948 | LED_WE2 | 控制线 | Q11039 | R11077 | R11078 |
| — | — | 跨组距 192 | — | — | — | — |
| 21 | -3140 | LEDP1 | 电源 | — (RP1@x3535,y-3140) | — | — |

- 配对严格按 board.json 网表 net：20 Q、40 R 各用一次；RP1 接 LEDPWR_A/+5V 并与 LEDP1 同 y；RP1 距 LED 列 310.5 mil（≥300 mil，避开 B09-4 的 SMD-TH Clearance 风险）。

## 4. U 列分配（阶段 A，8 片 / 4 列）

全部 layer1、rot=90；本体长度逐片从 footprint `L##.#-W##.#` 解析（×1000/25.4），未套表。列内按排针理想 y 排序，J 连接多的靠左列，强连接相邻。

| 列 | x (mil) | 片数 | 芯片（上→下，y mil） | 列内本体间隙 (mil) |
|---:|---:|---:|---|---:|
| C1 | 380 | 2 | U12014(-360) ↓ U12012(-1128) | 10.13 |
| C2 | 800 | 2 | U12504(-1000) ↓ U12010(-1792) | 10.50 |
| C3 | 1220 | 2 | U12501(-1800) ↓ U12011(-2590) | 10.47 |
| C4 | 1640 | 2 | U12502(-1760) ↓ U12004(-2562) | 10.66 |

- 相邻本体间隙 10.1~10.7 mil（规范 8~12 mil），**0 紧贴**；本体零重叠。
- 列间距 420 mil；跨列焊盘水平净距最坏约 41.7 mil（对角实测最小 43.9 mil），远大于 10 mil。
- U 区 x∈[198,1837]，与背面 Q/R（x≥3456）无 TH-SMD 接近，异层检查 0 对。

## 5. 固定对象未动核对（board.json vs sim_dump.json 逐项）

| 类别 | 数量 | x/y/rot/layer/pins 差异项 |
|---|---:|---|
| 板框 outline polygon（layer 11） | 1 | **0** —— 数组完全一致 `['R',0,0,3937.0079,3228.3465,0,0]` |
| 排针 J21002（x=95,y=-1620,rot=90,64pin） | 1 | **0** —— x/y/rot/layer/fp 及全部 64 焊盘坐标/net 逐项完全一致 |

- 板框与 J 均未列入 layout.json；`verify_led_layout.py` 固定对象检查 = OK。结论：**固定对象零变动**。
- 其余 U/LED/Q/R/RP 共 90 个为授权重排对象，全部在 layout.json 中（8+21+20+40+1）。

## 6. 指标对比（原板 → 新布局，越小越好）

| 指标 | 原板（board.json） | 新布局（sim_dump.json） | 变化 |
|---|---:|---:|---|
| 排针 y 偏差总和 | 8611 | 890 | **−7721（约 −89.7%）** |
| 排针 y 偏差平均 | 1230 mil | 127 mil | **−1103 mil（约 −89.7%）** |
| 总网络布线跨度 | 269232 | 154058 | **−115174（约 −42.8%）** |

- 原值用同一工具跑原始 `B11-2_BUSFAB_board.json`，新值跑 `sim_dump.json`；两工具为纯报告工具（退出码恒 0）。
- 最大偏差芯片由 U12011(2141 mil) 降至 U12010(222 mil)。

## 7. 交付物与验证链执行记录

| 文件 | 说明 |
|---|---|
| `layout.json` | 完整 90 条：U8 + LED21 + Q20 + R40 + RP1（x/y/rot/layer）；板框/J 不列入 |
| `sim_dump.json` | board.json + layout.json 合成的完整可仿真 dump（91 器件 / 368 焊盘） |
| `report.md` | 本报告 |
| `preview.svg` | 完整布局预览（U 按 4 列着色、LED 正面、Q/R/RP 背面、排针 J、板框） |

执行命令（均 `python -I`，全程离线）：

1. `mkdir -p tools/B11_batch/plans/B11-2_BUSFAB/`
2. 写完整 `layout.json`
3. `python -I tools/layout_tools/make_layout_dump.py <board.json> <layout.json> <sim_dump.json>` → rc=0（90 条布局，J 保持原坐标）
4. `python -I tools/layout_tools/verify_led_layout.py <sim_dump.json> <board.json>` → **rc=0 PASS**
5. `python -I tools/layout_tools/strict_check_all.py <sim_dump.json>` → **rc=0 PASS**
6. 独立 U-U gap 脚本 → **最小 39.11 mil ≥10 mil**
7. `python -I tools/layout_tools/check_all_overlap.py <sim_dump.json>` → rc=0 PASS
8. `pin_deviation.py` / `wire_span.py` 新值 vs 原始 board.json → 见第 6 节
9. 内联绘图脚本 → `preview.svg`（XML 解析通过）

**结论**：U 分 4 列本体零重叠、列内间隙 10.1~10.7 mil、同层 U-U 最小焊盘净距 39.11 mil ≥10 mil；LED 21 个单列分组与节距正确；Q/R/RP 按网表配对背面布置；板框与排针零变动；`verify_led_layout` 与 `strict_check_all` 均 rc=0 PASS。全部如实汇报，未伪造。未碰 EDA。
