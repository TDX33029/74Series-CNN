# B10-1_ARGMAX 完整阶段 A+B 离线布局规划报告

- 板名：B10-1_ARGMAX，uuid=`69883b70d43d1c78`（与 baseline 期望一致）
- 规划目录：`tools/B10_batch/plans/B10-1_ARGMAX/`
- 几何唯一依据：`tools/B10_batch/data/B10-1_ARGMAX_board.json` + 同目录 `B10-1_ARGMAX_netlist/` + `B10-1_ARGMAX_baseline.txt`
- 坐标系：y 向下为负；板框 `['R',0,0,3937.0079,3228.3465,0,0]` → x[0,3937] y[-3228,0]
- 本板（非标准）：**28 U + 36 LED（35 信号 LED + 1 电源 LEDP1）+ 35 Q + 70 R + 1 RP + 1 J**。标准配对（每非电源 LED = 1 Q + 2 R），仅灯数多。
- **全程离线**：未访问 localhost:49620；未运行任何 `eda_*` / `bridge` / `export` / `apply` / `drc` 脚本；未 kill/启动 lceda-pro。
- 固定对象：板框 polygon、排针 J20901（x=95, y=-1620, rot=90, 64pin）——绝对未动，未列入 layout.json。

---

## 0. 非标准板节距处理（本板关键调整）

标准 21 灯用 122 mil 节距：35×122 = 4270 mil ≫ 板高 3228 mil，**36 灯放不下**。改用更小节距：

| 参数 | 取值 | 说明 |
|---|---:|---|
| 组内节距 | **84 mil** | 数据组 22 灯（21 段）、控制组 13 灯（12 段），共 33 段 ×84 = 2772 mil |
| 跨组距 | **154 mil**（=节距+70） | 数据→控制、控制→电源，共 2 段 ×154 = 308 mil |
| LED 总跨度 | 3080 mil | y 从 **-80（顶部 DATA0）** 到 **-3160（底部 LEDP1）** |
| LED 列 x | 3845.5 mil | 单列、全部 layer1、rot=0（与排针相对的最右侧） |

- `verify_led_layout.py` 对 36 灯**跳过精确节距分布检查**（仅 21/32 灯检查），只检查结构：单列 / Q-R 同 y 配对 / 电源灯最下 / RP 同 y / 固定对象。
- 实测节距分布：`{84.0: 33, 154.0: 2}`，y 范围 `[-3160, -80]`，LEDP1 在最下（y=-3160）——结构全部合规。
- **Q 交错的必要性**：SOT-23 本体长 114 mil，84 mil 节距下若 Q 全部同 x 则相邻 Q 本体/焊盘重叠。本方案把 35 个 Q 按 LED 序号奇偶交错放在 x=3490 / x=3575（Δ=85 mil），既保持每 Q 与对应 LED 同 y，又消除同层 Q-Q 冲突；R 信号列放 x=3220（C7 与 C8 之间的通道）、R+VLED 列放 x=3280，RP 放 x=3535（与 LEDP1 同 y，远离 LED 列）。

---

## 1. 硬判据校验 PASS 原文（退出码 0）

### 1.1 `verify_led_layout.py` —— rc=0 PASS

```
LED数=36 x列={3846: 36} 节距分布={154.0: 2, 84.0: 33} y范围[-3160,-80]
  电源灯(1个): ['LEDP1']
  电源灯在最下 OK y=[-3160]
Q: 35个 每非电源LED同y1个=OK; R:70个 每非电源LED同y2个=OK
  每个电源灯都有同y RP OK
固定对象(板框/J): OK
结论: PASS — LED/Q/R/RP布局全部符合规范
```

### 1.2 `strict_check_all.py` —— rc=0 PASS

```
[同层间隙] gap<6.0mil(参考线,规划宜>=10mil): 0 对
[越界] y符号-1 x[0,3937] y[-3228,0]: 0 处 (J豁免)
[本体] 同层重叠>4mil^2: 0 对
[异层TH-SMD] xy外沿间隙<25.0mil: 15 对, 真实重叠(gap<0): 0 对 (仅真实重叠判FAIL;接近项gap>=0仅供参考,原板可能存在且DRC=0)
   U6033<->Q10032 gap=9.0
   U6034<->Q10052 gap=9.2
   U6033<->Q20035 gap=9.9
   U6034<->Q10042 gap=12.5
   U6033<->Q20033 gap=13.5
   U6034<->Q10054 gap=13.9
   U6034<->Q10003 gap=13.9
   U6033<->Q10029 gap=17.2
结论: PASS — 全部合规(y符号-1)
```

> 异层 15 对为「接近项」（gap≥0，最小 9.0 mil），真实铜箔重叠 0 对，不判 FAIL。

### 1.3 附加 `check_all_overlap.py` —— rc=0 PASS

```
=== 全器件重合仿真 (覆盖 U/LED/Q/R/J/RP 全部器件, 逐焊盘判断) ===
器件总数: 171
器件两两重合冲突: 0 处 PASS
焊盘越出板框(<11.8mil边距): 0 处 PASS
结论: PASS — 无任何器件重合、无焊盘重合、无越界
```

---

## 2. 同层 U-U 最小焊盘净距（独立脚本核对，≥10 mil）

用 `scratch_b101_offline/check_uu_gap.py` 从 `sim_dump.json` 读取全部 U 的实测焊盘坐标（make_layout_dump 已按 rot90 旋转焊盘），遍历 layer1 上所有不同 U、不同 net 的焊盘对，按 `gap = 中心距 − r1 − r2`（r = max(pad[1],pad[2])/2）计算：

```
U-U 同层不同net焊盘对总数: 95154
最小净距 = 22.5743 mil  (U6002 <-> U6031)
最差 10 对:
    22.574  U6002      <-> U6031
    22.579  U6002      <-> U6031
    30.420  U6016      <-> U6017
    30.420  U6016      <-> U6017
    30.440  U6001      <-> U6009
    30.440  U6001      <-> U6009
    44.512  U6012      <-> U6045
    ...
```

**同层 U-U 最小焊盘 gap = 22.57 mil ≫ 10 mil**，余量充足。所有相邻列横向焊盘净距 20.6~148.4 mil（脚本逐列核对），列内本体间隙 6~10 mil、零重叠。

---

## 3. LED 分组与 Q/R/RP 严格网表配对（阶段 B，从上 y 大 → 下 y 小）

配对依据 board.json 各引脚 net：每非电源 LED pin1 net → 对应 Q 的 pin3（集电极）；Q pin1（基极）net → 信号电阻 R 的一端；LED pin2 net → +VLED 电阻 R 的一端。LEDP1 的 LEDPWR_A net → RP1。35 Q、70 R 各用一次，无遗漏无重复。

| # | y(mil) | LED | 分组 | Q | R信号 | R+VLED |
|---:|---:|---|---|---|---|---|
| 1 | -80 | LED_DATA0 | 数据 | Q10043 | R10086 | R10085 |
| 2 | -164 | LED_DATA1 | 数据 | Q10044 | R10088 | R10087 |
| 3 | -248 | LED_DATA6 | 数据 | Q10049 | R10098 | R10097 |
| 4 | -332 | LED_RESULT_IN2 | 数据 | Q10042 | R10084 | R10083 |
| 5 | -416 | LED_RESULT_IN3 | 数据 | Q10054 | R10108 | R10107 |
| 6 | -500 | LED_SCORE_ADDR1 | 数据 | Q10052 | R10104 | R10103 |
| 7 | -584 | LED_SCORE_ADDR3 | 数据 | Q10056 | R10112 | R10111 |
| 8 | -668 | LED_SCORE_ADDR4 | 数据 | Q20029 | R30058 | R30057 |
| 9 | -752 | LED_SCORE_ADDR5 | 数据 | Q20030 | R30060 | R30059 |
| 10 | -836 | LED_SCORE_DATA10 | 数据 | Q10003 | R10006 | R10005 |
| 11 | -920 | LED_SCORE_DATA11 | 数据 | Q10004 | R10008 | R10007 |
| 12 | -1004 | LED_SCORE_DATA12 | 数据 | Q10005 | R10010 | R10009 |
| 13 | -1088 | LED_SCORE_DATA13 | 数据 | Q10006 | R10012 | R10011 |
| 14 | -1172 | LED_SCORE_DATA14 | 数据 | Q10007 | R10014 | R10013 |
| 15 | -1256 | LED_SCORE_DATA15 | 数据 | Q10008 | R10016 | R10015 |
| 16 | -1340 | LED_SCORE_DATA16 | 数据 | Q10009 | R10018 | R10017 |
| 17 | -1424 | LED_SCORE_DATA2 | 数据 | Q10013 | R10026 | R10025 |
| 18 | -1508 | LED_SCORE_DATA25 | 数据 | Q10019 | R10038 | R10037 |
| 19 | -1592 | LED_SCORE_DATA29 | 数据 | Q10023 | R10046 | R10045 |
| 20 | -1676 | LED_SCORE_DATA5 | 数据 | Q10028 | R10056 | R10055 |
| 21 | -1760 | LED_SCORE_DATA6 | 数据 | Q10029 | R10058 | R10057 |
| 22 | -1844 | LED_SCORE_DATA9 | 数据 | Q10032 | R10064 | R10063 |
| — | — | **跨组距 154** | — | — | — | — |
| 23 | -1998 | LED_ARGMAX_BUSY | 控制 | Q10037 | R10074 | R10073 |
| 24 | -2082 | LED_ARGMAX_BUSY_N | 控制 | Q10053 | R10106 | R10105 |
| 25 | -2166 | LED_ARGMAX_DONE | 控制 | Q10039 | R10078 | R10077 |
| 26 | -2250 | LED_BC1 | 控制 | Q20035 | R30070 | R30069 |
| 27 | -2334 | LED_BYTE1 | 控制 | Q20033 | R30066 | R30065 |
| 28 | -2418 | LED_BYTE3 | 控制 | Q20034 | R30068 | R30067 |
| 29 | -2502 | LED_CLK | 控制 | Q10038 | R10076 | R10075 |
| 30 | -2586 | LED_D_LD0 | 控制 | Q20036 | R30072 | R30071 |
| 31 | -2670 | LED_EQ1 | 控制 | Q20038 | R30076 | R30075 |
| 32 | -2754 | LED_EQ2 | 控制 | Q20039 | R30078 | R30077 |
| 33 | -2838 | LED_MEM_ACK | 控制 | Q10034 | R10068 | R10067 |
| 34 | -2922 | LED_RESET_N | 控制 | Q10033 | R10066 | R10065 |
| 35 | -3006 | LED_S_LD0 | 控制 | Q20031 | R30062 | R30061 |
| — | — | **跨组距 154** | — | — | — | — |
| 36 | -3160 | LEDP1 | 电源 | — | — | RP1@x3535 |

- 分组顺序：**数据 22 → 控制 13 → 电源 1（LEDP1 最下）**，符合「从上往下 = 数据→控制→电源」。
- 背面板：Q 交错 x=3490/3575（rot90），R 信号 x=3220、R+VLED x=3280（均 rot90，layer2），RP1 x=3535（layer2，与 LEDP1 同 y，距 LED 列 x3845 约 310 mil，远离 LED，规避 B09-4 教训）。

---

## 4. U 列分配（阶段 A，28 片 / 8 列，全部 rot90 layer1）

列内按「排针理想 y」（该 U 所连 J 网络在排针上的 y 均值）从上到下排序；排针连接数高的靠左列。逐片从 footprint `L##.#-W##.#` 解析本体长（×1000/25.4），未套表。列采用**不等距 x**（400/830/1260/1690/2120/2550/2980/3530），把最后两列间通道加宽以容纳两列背面板电阻。

| 列 | x (mil) | 片数 | 芯片（上→下） | 列内本体间隙 (mil) |
|---:|---:|---:|---|---|
| C1 | 400 | 3 | U6031 ↓ U6002 ↓ U6039 | 10 / 10 |
| C2 | 830 | 3 | U6045 ↓ U6030 ↓ U13202 | 10 / 10 |
| C3 | 1260 | 3 | U6012 ↓ U6044 ↓ U6005 | 10 / 10 |
| C4 | 1690 | 3 | U6038 ↓ U6001 ↓ U6009 | 10 / 10 |
| C5 | 2120 | 4 | U6043 ↓ U6013 ↓ U6003 ↓ U6032 | 6 / 6 / 6 |
| C6 | 2550 | 4 | U6035 ↓ U6037 ↓ U6017 ↓ U6016 | 6 / 6 / 6 |
| C7 | 2980 | 4 | U6024 ↓ U6025 ↓ U6041 ↓ U6040 | 6 / 6 / 6 |
| C8 | 3530 | 4 | U6034 ↓ U6042 ↓ U6033 ↓ U6036 | 6 / 6 / 6 |

- 满员 4 片列用 6 mil 本体间隙（规范允许 4~6 mil），3 片列用 10 mil，全部非零紧贴；本体零重叠。
- 相邻列横向焊盘净距 20.6 / 28.4 / 33.0 / 36.4 / 40+ / 148.4 mil，两侧余量充足。
- 同层 U-U 最小焊盘 gap 22.57 mil（见第 2 节），远超 10 mil 目标。

---

## 5. 固定对象未动核对（board.json vs sim_dump.json 逐项）

| 类别 | 数量 | x/y/rot/layer/pins 差异项 |
|---|---:|---:|
| 板框 outline polygon（layer 11） | 1 | **0**（数组完全一致 `['R',0,0,3937.0079,3228.3465,0,0]`） |
| 排针 J20901（x=95,y=-1620,rot=90,64pin） | 1 | **0**（x/y/rot/layer 及全部 64 焊盘坐标/net 完全一致） |

- 固定对象未列入 layout.json；`verify_led_layout.py` 固定对象检查 = OK。结论：**板框与排针零变动**。
- 其余 170 个为本次授权重排对象（28U+36LED+35Q+70R+1RP），全部列入 layout.json。

---

## 6. 指标对比（原板 → 新布局，均越小越好）

| 指标 | 原板（board.json） | 新布局（sim_dump.json） | 变化 |
|---|---:|---:|---|
| 排针 y 偏差总和 | 18938 | 12939 | **−5999（约 −31.7%）** |
| 排针 y 偏差平均 | 789 mil | 539 mil | **−250 mil（约 −31.7%）** |
| 总网络布线跨度 | 809551 | 479955 | **−329596（约 −40.7%）** |

- 原值用同一工具跑 `B10-1_ARGMAX_board.json`，新值跑 `sim_dump.json`；两工具为纯报告工具（退出码恒 0），数值前后对比由主代理裁决。
- 最大偏差芯片由 U6003(1968 mil) 降至 U6024(1622 mil)。

---

## 7. 交付物与验证链执行记录

| 文件 | 说明 |
|---|---|
| `layout.json` | 完整 170 条：U28 + LED36 + Q35 + R70 + RP1（x/y/rot/layer）；板框/J 不列入 |
| `sim_dump.json` | board.json + layout.json 合成的完整 dump（171 器件 / 837 焊盘） |
| `report.md` | 本报告 |
| `preview.svg` | 布局预览（U 按 8 列着色、LED 正面、Q/R/RP 背面、排针 J、板框） |

执行命令（均 `python -I`，全程离线）：
1. `mkdir -p tools/B10_batch/plans/B10-1_ARGMAX/`
2. 写完整 `layout.json`
3. `python -I tools/layout_tools/make_layout_dump.py <board.json> <layout.json> <sim_dump.json>` → rc=0
4. `python -I tools/layout_tools/verify_led_layout.py <sim_dump.json> <board.json>` → **rc=0 PASS**
5. `python -I tools/layout_tools/strict_check_all.py <sim_dump.json>` → **rc=0 PASS**
6. `python -I scratch_b101_offline/check_uu_gap.py <sim_dump.json>` → 同层 U-U 最小 gap **22.57 mil ≥10 mil**
7. `python -I tools/layout_tools/check_all_overlap.py <sim_dump.json>` → rc=0 PASS
8. `pin_deviation.py` / `wire_span.py` 新值 vs 原 board.json → 见第 6 节
9. `gen_preview.py` → `preview.svg`

**结论**：36 灯用 84/154 mil 节距单列分组（数据22→控制13→电源1），结构校验 PASS；Q 交错 x 消除同层冲突、R/RP 按网表严格配对；28 片 U 分 8 列不等距布置、同层 U-U 最小焊盘 gap 22.57 mil；板框与排针零变动；两个硬判据 `verify_led_layout` 与 `strict_check_all` 均 rc=0 PASS，附加全器件仿真 PASS。全部如实汇报，未伪造。**未碰 EDA**。

> 注：离线 PASS ≠ 真 DRC PASS；真 DRC 为最终判据（阶段 3 做）。异层 TH-SMD 接近项最小 gap 9.0 mil（≥0，无真实重叠），真 DRC 时若个别网络报 Clearance 可按 `CLEARANCE_FIX_GUIDE.md` 微调对应 U 列 x。
