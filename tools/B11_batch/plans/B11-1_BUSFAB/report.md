# B11-1_BUSFAB 完整阶段 A+B 离线布局规划报告

- 板名：B11-1_BUSFAB，doc uuid=`5f343c18d39c83a3`（与基线期望一致）
- 规划目录：`tools/B11_batch/plans/B11-1_BUSFAB/`
- 几何与网表唯一依据：`tools/B11_batch/data/B11-1_BUSFAB_board.json` + 同目录 `B11-1_BUSFAB_baseline.txt` + `B11-1_BUSFAB_netlist/`
- 依据规范：`tools/layout_tools/FULL_AB_SPEC.md`、`tools/layout_tools/CLEARANCE_FIX_GUIDE.md`
- 样板：`tools/B08_batch/plans/B08-3_FC1/`
- 坐标系：y 向下为负；板框 `['R',0,0,3937.0079,3228.3465,0,0]` → x[0,3937] y[-3228,0]
- 本板：**11 U + 21 LED + 20 Q + 40 R + 1 RP + 1 J**（布局对象 93 个）
- **全程离线**：未访问 localhost:49620，未运行任何 eda_* / bridge / export / apply / drc 脚本，未 kill/启动 lceda-pro。
- 固定对象：板框 polygon（layer 11）与排针 J21001 绝对未动，且**未列入 layout.json**。

---

## 1. 硬判据校验 PASS 原文（退出码均为 0）

### 1.1 `verify_led_layout.py`（阶段 B LED/Q/R/RP 规范）—— rc=0 PASS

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

> 本板异层 TH-SMD 接近项为 0 对（样板 B08-3 为 24 对接近项），背面 Q/R 与正面 U 无近距耦合，余量更宽裕。

### 1.3 附加复核

- `scratch_b083_offline/check_uu_gap.py`（逐焊盘独立算 U-U 同层不同 net 净距）—— **rc=0，最小 gap=26.55 mil ≥ 10 mil**（见第 2 节）。
- `tools/layout_tools/check_all_overlap.py`（全器件逐焊盘重合仿真）—— rc=0 PASS：

```
=== 全器件重合仿真 (覆盖 U/LED/Q/R/J/RP 全部器件, 逐焊盘判断) ===
器件总数: 94

器件两两重合冲突: 0 处 PASS
焊盘越出板框(<11.8mil边距): 0 处 PASS

结论: PASS — 无任何器件重合、无焊盘重合、无越界
```

---

## 2. 同层 U-U 最小焊盘净距（独立脚本，≥10 mil）

用 `check_uu_gap.py` 直接从 `sim_dump.json` 读取 11 片 U 的**实测焊盘坐标**（make_layout_dump 已按 rot=90 旋转），遍历全部同层（layer1）**不同 net** 的 U-U 焊盘对，按 `gap = 中心距 − r1 − r2`（r = max(pad[1],pad[2])/2）计算：

```
U-U 同层不同net焊盘对总数: 16013
最小净距 = 26.5500 mil  (U12002 <-> U12003)
最差 10 对:
   26.550  U12002   <-> U12003
   26.550  U12002   <-> U12003
   32.289  U12005   <-> U12505
   32.289  U12005   <-> U12505
   33.911  U12005   <-> U12007
   33.911  U12005   <-> U12007
   37.597  U12005   <-> U12503
   37.597  U12005   <-> U12503
   37.597  U12005   <-> U12503
   37.597  U12005   <-> U12503
```

**同层 U-U 最小焊盘 gap = 26.55 mil ≥ 10 mil，rc=0**。最差对位于 C2 列内相邻两片（U12002↔U12003，DIP-16 L19.8，本体间隙 10 mil）；跨列最小对为 C4(PDIP-28)↔C3(DIP-16) 的 32.29 mil。列间距按焊盘外沿净距选取（水平净距即最坏情况，与 y 无关），两侧余量均充足，无需依赖 y 错开。

---

## 3. LED 分组（阶段 B，从上 y 大 → 下 y 小）

21 个 LED 全部正面 layer=1、rot=0、单列 **x=3845.5**；组内节距 **122 mil**、跨组距 **192 mil**（节距分布 122×18 + 192×2，符合 21LED 模板）。本板 20 个非电源 LED 均为控制语义，按子块分两段：**段1 C1/C2/FC1（11）→ 段2 FC/LOAD/MEM_SEL/POOL（9）→ 电源 LEDP1（1）**。Q/R/RP 严格按网表 net 连通配对（每非电源 LED：Q.pin3 接 LED.pin1；+VLED 电阻 pin2 接 LED.pin2；信号电阻 pin1 接 Q 基极 net、pin2 接控制信号；LEDP1 的 LEDPWR_A 接 RP1），20 Q、40 R 各用一次，无遗漏无重复。

| # | y (mil) | LED | 分组 | 同 y 背面 Q (x=3535,rot90) | 同 y R+VLED (x=3603,rot90) | 同 y R信号 (x=3467,rot90) |
|---:|---:|---|---|---|---|---|
| 1 | -560 | LED_C1_BUSY_N | 控制/C1 | Q11007 | R11013 | R11014 |
| 2 | -682 | LED_C1_MEM_NCE_B | 控制/C1 | Q11013 | R11025 | R11026 |
| 3 | -804 | LED_C1_MEM_NCE_Q | 控制/C1 | Q11014 | R11027 | R11028 |
| 4 | -926 | LED_C1_MEM_NCE_W | 控制/C1 | Q11015 | R11029 | R11030 |
| 5 | -1048 | LED_C1_MEM_REQ | 控制/C1 | Q11008 | R11015 | R11016 |
| 6 | -1170 | LED_C1_MEM_WE | 控制/C1 | Q11016 | R11031 | R11032 |
| 7 | -1292 | LED_C2_BUSY_N | 控制/C2 | Q11009 | R11017 | R11018 |
| 8 | -1414 | LED_C2_MEM_NCE_B | 控制/C2 | Q11017 | R11033 | R11034 |
| 9 | -1536 | LED_C2_MEM_NCE_Q | 控制/C2 | Q11018 | R11035 | R11036 |
| 10 | -1658 | LED_C2_MEM_NCE_W | 控制/C2 | Q11019 | R11037 | R11038 |
| 11 | -1780 | LED_FC1_BUSY_N | 控制/FC1 | Q11024 | R11047 | R11048 |
| — | — | **跨组距 192** | — | — | — | — |
| 12 | -1972 | LED_FC_BUSY_N | 控制/FC | Q11021 | R11041 | R11042 |
| 13 | -2094 | LED_LOAD_EN | 控制/LOAD | Q11006 | R11011 | R11012 |
| 14 | -2216 | LED_MEM_SEL0 | 控制/MEM_SEL | Q11001 | R11001 | R11002 |
| 15 | -2338 | LED_MEM_SEL1 | 控制/MEM_SEL | Q11002 | R11003 | R11004 |
| 16 | -2460 | LED_MEM_SEL2 | 控制/MEM_SEL | Q11003 | R11005 | R11006 |
| 17 | -2582 | LED_MEM_SEL3 | 控制/MEM_SEL | Q11004 | R11007 | R11008 |
| 18 | -2704 | LED_MEM_SEL4 | 控制/MEM_SEL | Q11005 | R11009 | R11010 |
| 19 | -2826 | LED_POOL2_BUSY | 控制/POOL | Q11023 | R11045 | R11046 |
| 20 | -2948 | LED_POOL_BUSY | 控制/POOL | Q11025 | R11049 | R11050 |
| — | — | **跨组距 192** | — | — | — | — |
| 21 | -3140 | LEDP1 | 电源 | — (RP1@x3535,rot90) | — | — |

- RP1 置于 x=3535，与 LED 列 x=3845.5 相距 **310.5 mil ≥ 300 mil**，远离 LED 列（B09-4 教训：不可放 x3700+，否则 RP(+5V SMD) 与 LEDP1(GND TH) 焊盘 Clearance=0）。
- Q/R/RP 全部背面 layer=2、rot=90。

---

## 4. U 列分配（阶段 A，11 片 / 4 列）

11 片 U 全部正面 layer=1、rot=90；本体长度逐片从 footprint `L##.#-W##.#` 解析（×1000/25.4），未套表。列内按排针理想 y 从上到下排序；排针连接多的靠左列、强连接相邻。列间距按焊盘外沿净距选取，**水平净距即最坏情况**，无需靠 y 错开：

| 相邻列 | 列距 (mil) | 类型 | 焊盘外沿水平净距 (mil) |
|---|---:|---|---:|
| C1→C2 | 410 | PDIP-20 ↔ DIP-16 | 42.55 |
| C2→C3 | 400 | DIP-16 ↔ DIP-16 | 37.0 |
| C3→C4 | 545 | DIP-16 ↔ PDIP-28 | 20.95 |

| 列 | x (mil) | 片数 | 芯片（上→下，实际 y） | 本体间隙 (mil) |
|---:|---:|---:|---|---|
| C1 | 380 | 3 | U12009@-752.6 ↓ U12001@-1668.1 ↓ U12008@-2583.7 | 10 / 10 |
| C2 | 790 | 3 | U12003@-991.2 ↓ U12002@-1780.8 ↓ U12006@-2582.1 | 10 / 10 |
| C3 | 1190 | 3 | U12505@-684.6 ↓ U12503@-1497.8 ↓ U12007@-2310.9 | 10 / 10 |
| C4 | 1735 | 2 | U12013@-410.0 ↓ U12005@-1550.0 | 10 |

- 列内本体间隙统一 10 mil、零紧贴、本体零重叠。
- 列功能分组：C1=地址/存储选择锁存（U12008/U12009 共享 LOAD_EN+MAP_SEL0-4，强连接同列；J 连接 9+6）；C2=C1/C2 NCE + REG 组（U12002/U12003/U12006）；C3=BUSY/FC/ANY_CONV 组（U12505/U12503/U12007）；C4=REGION 译码 + PDIP-28 主控（U12013/U12005）。
- 本体半宽/焊盘外沿：PDIP-20 ±149.6/±185.95、DIP-16(L19.8) ±127.96/±181.5、DIP-16(L20.4) ±114.18/±176.4、PDIP-28 ±265.75/±342.55 mil（焊盘半径：31.5 / 35.95 / 35.45 mil）。

---

## 5. 固定对象未动核对（board.json vs sim_dump.json 逐项）

| 类别 | 数量 | x/y/rot/layer/pins 差异项 |
|---|---:|---:|
| 板框 outline polygon（layer 11） | 1 | **0**（数组完全一致：`['R',0,0,3937.0079,3228.3465,0,0]`） |
| 排针 J21001（x=95,y=-1620,rot=90,64pin） | 1 | **0**（x/y/rot/layer 及全部 64 焊盘坐标/net 完全一致） |

- 板框 polygon 与 J 均未列入 layout.json（保持原坐标）；`verify_led_layout.py` 固定对象检查 = OK。
- 器件总数 94、焊盘总数 444 前后一致。
- 结论：**固定对象（板框 polygon、排针 J）零变动**。其余 U/LED/Q/R/RP 共 93 个为授权重排对象，全部在 layout.json 中（11U+21LED+20Q+40R+1RP）。

---

## 6. 指标对比（原板 → 新布局，均越小越好）

| 指标 | 原板（board.json） | 新布局（sim_dump.json） | 变化 |
|---|---:|---:|---|
| 排针 y 偏差总和 | 9126 | 3393 | **−5733（约 −62.8%）** |
| 排针 y 偏差平均 | 830 mil | 308 mil | **−522 mil（约 −62.9%）** |
| 总网络布线跨度 | 344629 | 182187 | **−162442（约 −47.1%）** |

- 原值基线用同一工具跑原始 `B11-1_BUSFAB_board.json`，新值跑 `sim_dump.json`；两工具为纯报告工具（退出码恒 0）。
- 三项指标均显著改善；最大偏差芯片由 U12001(1682 mil) 降至 U12005(780 mil)。

---

## 7. 交付物与验证链执行记录

| 文件 | 说明 |
|---|---|
| `layout.json` | 完整 93 条：U11 + LED21 + Q20 + R40 + RP1（x/y/rot/layer）；板框/J 不列入 |
| `sim_dump.json` | board.json + layout.json 合成的完整可仿真 dump（94 器件 / 444 焊盘） |
| `report.md` | 本报告 |
| `preview.svg` | 完整布局预览（U 按 4 列着色、LED 正面单列含名称、Q/R/RP 背面、排针 J、板框），XML 解析通过 |

执行命令（均 `python -I`，全程离线）：

1. `mkdir -p tools/B11_batch/plans/B11-1_BUSFAB/` → 写完整 `layout.json`
2. `python -I tools/layout_tools/make_layout_dump.py .../B11-1_BUSFAB_board.json .../layout.json .../sim_dump.json` → rc=0
3. `python -I tools/layout_tools/verify_led_layout.py .../sim_dump.json .../B11-1_BUSFAB_board.json` → **rc=0 PASS**
4. `python -I tools/layout_tools/strict_check_all.py .../sim_dump.json` → **rc=0 PASS**
5. `python -I scratch_b083_offline/check_uu_gap.py .../sim_dump.json` → **rc=0，同层 U-U 最小 gap=26.55 mil ≥ 10 mil**
6. `python -I tools/layout_tools/check_all_overlap.py .../sim_dump.json` → rc=0 PASS（附加全器件仿真）
7. `python -I tools/layout_tools/pin_deviation.py` / `wire_span.py`：新值 vs 原 board.json → 第 6 节
8. `python -I scratch_b111_offline/gen_preview.py` → `preview.svg`（XML 解析通过）

---

## 8. 结论

U 分 4 列本体零重叠、跨列焊盘水平净距天然充足，独立核对同层 U-U 最小焊盘 gap **26.55 mil ≥ 10 mil**；LED 21 个单列分组顺序正确、节距 122/跨组 192、电源灯 LEDP1 最下；Q/R/RP 按网表配对背面布置、RP 远离 LED 列 310.5 mil；板框与排针零变动；两个硬判据 `verify_led_layout.py` 与 `strict_check_all.py` 均 **rc=0 PASS**，附加重合仿真与 U-U 间隙核对亦 PASS。**无 FAIL 项，全部如实汇报，未伪造。未碰 EDA。**

> 说明：真 DRC 为阶段 3 的唯一最终判据，离线 PASS ≠ 真 DRC PASS；本规划间隙目标按规范设 ≥10 mil（实测 26.55 mil）留足余量。
