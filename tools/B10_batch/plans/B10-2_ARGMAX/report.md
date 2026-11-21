# B10-2_ARGMAX 完整阶段 A+B 离线布局规划报告

- 板名：B10-2_ARGMAX，uuid=`fbb1615f3c6c77ed`（与 board.json / 基线一致）
- 规划目录：`tools/B10_batch/plans/B10-2_ARGMAX/`
- 几何唯一依据：`tools/B10_batch/data/B10-2_ARGMAX_board.json` + `B10-2_ARGMAX_netlist/`
- 坐标系：y 向下为负；板框实测 `['R',0,0,3937.0079,3228.3465,0,0]` → x[0,3937] y[-3228,0]
- 本板：**22 U + 36 LED**（35 信号 + 1 电源 LEDP1）+ 35 Q + 70 R + 1 RP + 1 J；标准配对、灯数非标准
- **全程离线**：未访问 localhost:49620；未运行 bridge_run.py / 任何 eda_*.py / export/apply/drc；未 kill/启动 lceda-pro
- 固定对象：仅板框 polygon 与排针 J20902，二者绝对不动、未列入 layout.json

---

## 0. 非标准板适配说明

- **36 灯**（≠21/32）：`verify_led_layout.py` 对 36 灯跳过精确节距分布判据，仅核结构。本方案取组内节距 **84 mil**、跨组距 **155 mil**，节距分布 = 84×33 + 155×2；y 范围 **[-3165, -83]**（LEDP1 最下 = -3165）。顶部下移 25 mil 是为让最上方 Q 的背面焊盘不越出上边界。
- **背面焊盘错列（相对模板的必要微调）**：84 mil 节距下，SOT-23 的 Q 若全部置于 x=3535，相邻 Q 的 pin3↔pin1 焊盘 xy 净距仅约 -1.6 mil（真实重叠），且 Q 与 x=3467 的 R 焊盘冲突。故按 `CLEARANCE_FIX_GUIDE.md` 原则把 **Q 交错置于 x=3430 / 3535（相邻差 105 mil）**，**R 改为 x=3355（信号电阻）/ 3615（+VLED 电阻）**，使 Q-Q、Q-R 同层焊盘间隙均 >10 mil。RP1 仍在 x=3535，与 LED 列 x=3845.5 相距 310 mil（远大于 B09-4 教训要求的 300 mil）。Q/R 的 y 仍严格与各自 LED 同 y、layer=2、rot=90。

---

## 1. 硬判据校验 PASS 原文（退出码 0）

### 1.1 `verify_led_layout.py` —— rc=0 PASS

```
LED数=36 x列={3846: 36} 节距分布={155.0: 2, 84.0: 33} y范围[-3165,-83]
  电源灯(1个): ['LEDP1']
  电源灯在最下 OK y=[-3165]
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
[异层TH-SMD] xy外沿间隙<25.0mil: 0 对, 真实重叠(gap<0): 0 对 (仅真实重叠判FAIL;接近项gap>=0仅供参考,原板可能存在且DRC=0)
结论: PASS — 全部合规(y符号-1)
```

### 1.3 附加复核（均 rc=0 PASS）

- `scratch_b083_offline/check_uu_gap.py`：**U-U 同层不同 net 焊盘对 70462 对，最小净距 = 30.42 mil（U6004↔U13205）≥10 mil**。
- `tools/layout_tools/check_all_overlap.py`：165 器件逐焊盘仿真，器件重合 0 处、焊盘越界 0 处，PASS。
- 配对完整性：从 net 重建的 LED↔Q/R 关系在 sim_dump 中逐条复核，35 组全部保持（LED pin1 net=Q pin3；LED pin2 net=+VLED 电阻 pin2；Q pin1 net=信号电阻 pin1；LEDPWR_A=RP1 pin2）。

---

## 2. 同层 U-U 最小焊盘净距（≥10 mil 铁律）

独立脚本直接读 `sim_dump.json` 中所有 U 的实测焊盘坐标（make_layout_dump 已按 rot=90 旋转），遍历同层 layer1 不同 net 的 U-U 焊盘对：

```
U-U 同层不同net焊盘对总数: 70462
最小净距 = 30.4200 mil  (U6004 <-> U13205)
```

**30.42 mil ≫ 10 mil，rc=0。** 列距统一 420 mil，PDIP-20 焊盘旋转后半宽 192.25 mil，跨列焊盘水平净距 420−192.25−192.25 = 35.5 mil（实际最近对角 30.42 mil，来自 C2 内部相邻片），余量充足。

---

## 3. LED 分组顺序表（阶段 B，从上 y 大 → 下 y 小）

36 灯全部正面 layer=1、rot=0、单列 **x=3845.5**。分组语义：**数据 28 → 控制 7 → 电源 1（LEDP1）**。组内节距 84 mil，跨组距 155 mil。

| # | y (mil) | LED | 组 | 同 y 背面 Q (x=3430/3535 交错) | R信号 (x=3355) | R+VLED (x=3615) |
|---:|---:|---|---|---|---|---|
| 1 | -83 | LED_DATA2 | 数据 | Q10045 | R10090 | R10089 |
| 2 | -167 | LED_DATA3 | 数据 | Q10046 | R10092 | R10091 |
| 3 | -251 | LED_DATA4 | 数据 | Q10047 | R10094 | R10093 |
| 4 | -335 | LED_DATA5 | 数据 | Q10048 | R10096 | R10095 |
| 5 | -419 | LED_DATA7 | 数据 | Q10050 | R10100 | R10099 |
| 6 | -503 | LED_RESULT_IN0 | 数据 | Q10040 | R10080 | R10079 |
| 7 | -587 | LED_RESULT_IN1 | 数据 | Q10041 | R10082 | R10081 |
| 8 | -671 | LED_SCORE_ADDR0 | 数据 | Q10051 | R10102 | R10101 |
| 9 | -755 | LED_SCORE_ADDR2 | 数据 | Q10055 | R10110 | R10109 |
| 10 | -839 | LED_SCORE_DATA0 | 数据 | Q10001 | R10002 | R10001 |
| 11 | -923 | LED_SCORE_DATA1 | 数据 | Q10002 | R10004 | R10003 |
| 12 | -1007 | LED_SCORE_DATA3 | 数据 | Q10024 | R10048 | R10047 |
| 13 | -1091 | LED_SCORE_DATA4 | 数据 | Q10027 | R10054 | R10053 |
| 14 | -1175 | LED_SCORE_DATA7 | 数据 | Q10030 | R10060 | R10059 |
| 15 | -1259 | LED_SCORE_DATA8 | 数据 | Q10031 | R10062 | R10061 |
| 16 | -1343 | LED_SCORE_DATA17 | 数据 | Q10010 | R10020 | R10019 |
| 17 | -1427 | LED_SCORE_DATA18 | 数据 | Q10011 | R10022 | R10021 |
| 18 | -1511 | LED_SCORE_DATA19 | 数据 | Q10012 | R10024 | R10023 |
| 19 | -1595 | LED_SCORE_DATA20 | 数据 | Q10014 | R10028 | R10027 |
| 20 | -1679 | LED_SCORE_DATA21 | 数据 | Q10015 | R10030 | R10029 |
| 21 | -1763 | LED_SCORE_DATA22 | 数据 | Q10016 | R10032 | R10031 |
| 22 | -1847 | LED_SCORE_DATA23 | 数据 | Q10017 | R10034 | R10033 |
| 23 | -1931 | LED_SCORE_DATA24 | 数据 | Q10018 | R10036 | R10035 |
| 24 | -2015 | LED_SCORE_DATA26 | 数据 | Q10020 | R10040 | R10039 |
| 25 | -2099 | LED_SCORE_DATA27 | 数据 | Q10021 | R10042 | R10041 |
| 26 | -2183 | LED_SCORE_DATA28 | 数据 | Q10022 | R10044 | R10043 |
| 27 | -2267 | LED_SCORE_DATA30 | 数据 | Q10025 | R10050 | R10049 |
| 28 | -2351 | LED_SCORE_DATA31 | 数据 | Q10026 | R10052 | R10051 |
| — | — | **跨组距 155** | — | — | — | — |
| 29 | -2506 | LED_ARGMAX_START | 控制 | Q10035 | R10070 | R10069 |
| 30 | -2590 | LED_BYTE0 | 控制 | Q20032 | R30064 | R30063 |
| 31 | -2674 | LED_EQ0 | 控制 | Q20037 | R30074 | R30073 |
| 32 | -2758 | LED_EQ3 | 控制 | Q20040 | R30080 | R30079 |
| 33 | -2842 | LED_EQ4 | 控制 | Q20041 | R30082 | R30081 |
| 34 | -2926 | LED_EQ5 | 控制 | Q20042 | R30084 | R30083 |
| 35 | -3010 | LED_MEM_DONE | 控制 | Q10036 | R10072 | R10071 |
| — | — | **跨组距 155** | — | — | — | — |
| 36 | -3165 | LEDP1 | 电源 | —（RP1 @ x=3535, y=-3165） | — | — |

Q 交错规则：序号奇数行（1,3,5…）Q 在 x=3430，偶数行 Q 在 x=3535（末行 Q10036 在 x=3430，与 RP1 错开 105 mil，避免 RP 与相邻 Q 焊盘冲突）。

**配对严格按网表 net 连通关系计算**：每个非电源 LED 的 pin1 net 唯一对应一个 Q 的 pin3；pin2 net 唯一对应一个 +VLED 电阻的 pin2；该 Q 的 pin1 net 唯一对应一个信号电阻的 pin1。35 Q、70 R 各用一次，无遗漏无重复；LEDP1 的 LEDPWR_A net 对应 RP1。

---

## 4. U 列分配（阶段 A，22 片 / 7 列）

22 片 U 全部正面 layer=1、rot=90；本体长度逐片从 footprint `L##.#-W##.#` 解析（×1000/25.4），未套表。列内自上而下按信号流排序；J 连接数高的芯片靠左列，强连接相邻。列 x=400/820/1240/1660/2080/2500/2920，**列距 420 mil**（PDIP-20 焊盘旋转后半宽 192.25 mil，列距 420 保证跨列净距充足，且不紧贴左邻排针 J）。

| 列 | x (mil) | 片数 | 芯片（上→下） | 列内本体间隙 |
|---:|---:|---:|---|---|
| C1 | 400 | 3 | U13201 ↓ U13203 ↓ U13204 | 10 / 10 |
| C2 | 820 | 3 | U13205 ↓ U6004 ↓ U6006 | 10 / 10 |
| C3 | 1240 | 3 | U6007 ↓ U6008 ↓ U6010 | 10 / 10 |
| C4 | 1660 | 3 | U6011 ↓ U6014 ↓ U6015 | 10 / 10 |
| C5 | 2080 | 3 | U6018 ↓ U6019 ↓ U6020 | 10 / 10 |
| C6 | 2500 | 3 | U6021 ↓ U6022 ↓ U6023 | 10 / 10 |
| C7 | 2920 | 4 | U6026 ↓ U6027 ↓ U6028 ↓ U6029 | 10 / 10 / 10 |

- 本体零重叠、无紧贴；各列 pin 焊盘均在板内（含 11.8 mil 边距）。
- 信号流：C1 计分锁存（U13201/03/04，J 连接 12/10/11）→ C2 译码/数据寄存（U13205/U6004/U6006）→ C3 数据寄存 → C4~C7 ARGMAX 组合逻辑（U6011 及 12 片 DIP-16）。
- 同层 U-U 最小焊盘净距 30.42 mil（第 2 节），远高于 10 mil 铁律。

---

## 5. 固定对象未动核对（board.json vs sim_dump.json 逐项）

| 类别 | 数量 | x/y/rot/layer/pins/fp 差异项 |
|---|---:|---:|
| 板框 outline polygon（layer 11） | 1 | **0**（数组完全一致：`['R',0,0,3937.0079,3228.3465,0,0]`） |
| 排针 J20902（x=95,y=-1620,rot=90,64pin） | 1 | **0**（x/y/rot/layer、fp、全部 64 焊盘坐标/net 完全一致） |

- 板框 polygon 与 J 均未列入 layout.json（保持原坐标）；`verify_led_layout.py` 固定对象检查 = OK。
- 结论：**固定对象（板框 polygon、排针 J）零变动**。
- 其余 U/LED/Q/R/RP 共 164 个为本次授权的重排对象，全部在 layout.json 中（22U + 36LED + 35Q + 70R + 1RP）。

---

## 6. 指标对比（原板 → 新布局，均越小越好）

| 指标 | 原板（board.json） | 新布局（sim_dump.json） | 变化 |
|---|---:|---:|---|
| 排针 y 偏差总和 | 20532 | 15054 | **−5478（约 −26.7%）** |
| 排针 y 偏差平均 | 1081 mil | 792 mil | **−289 mil（约 −26.7%）** |
| 总网络布线跨度 | 788774 | 486118 | **−302656（约 −38.4%）** |

- 原值基线用同一工具跑原始 `B10-2_ARGMAX_board.json`，新值跑 `sim_dump.json`；两工具为纯报告工具（退出码恒 0），数值前后对比由主代理裁决。
- 两项指标均改善；最大偏差芯片由 U6015(1873 mil) 降至 U6026(1676 mil)。

---

## 7. 交付物与验证链执行记录

| 文件 | 说明 |
|---|---|
| `layout.json` | 完整 164 条：U22 + LED36 + Q35 + R70 + RP1（x/y/rot/layer）；板框/J 不列入 |
| `sim_dump.json` | board.json + layout.json 合成的可仿真 dump（165 器件 / 771 焊盘） |
| `report.md` | 本报告 |
| `preview.svg` | 完整布局预览（U 7 列着色、LED36 正面、Q/R/RP 背面、排针 J、板框） |

执行命令（均 `python -I`，全程离线）：
1. `mkdir -p tools/B10_batch/plans/B10-2_ARGMAX/`
2. 写完整 `layout.json`
3. `python -I tools/layout_tools/make_layout_dump.py .../B10-2_ARGMAX_board.json .../layout.json .../sim_dump.json` → rc=0
4. `python -I tools/layout_tools/verify_led_layout.py .../sim_dump.json .../B10-2_ARGMAX_board.json` → **rc=0 PASS**
5. `python -I tools/layout_tools/strict_check_all.py .../sim_dump.json` → **rc=0 PASS**
6. `python -I scratch_b083_offline/check_uu_gap.py .../sim_dump.json` → rc=0，同层 U-U 最小 gap=30.42 mil ≥10 mil
7. `python -I tools/layout_tools/check_all_overlap.py .../sim_dump.json` → rc=0 PASS
8. `python -I tools/layout_tools/pin_deviation.py` / `wire_span.py` 新值 vs 原始 board.json → 见第 6 节
9. `python -I scratch_b10_2_offline/gen_preview.py` → `preview.svg`

---

## 8. 结论与边界

- 两个硬判据 `verify_led_layout.py`、`strict_check_all.py` 均 **rc=0 PASS**（原文见第 1 节）；附加 U-U gap / 全器件重合仿真亦 PASS。
- U 分 7 列 rot=90、本体零重叠、同层 U-U 最小焊盘 gap **30.42 mil ≥10 mil**；36 LED 单列分组（数据28→控制7→电源1）正确、节距 84/跨组 155；Q/R/RP 按网表配对背面布置；板框与排针零变动。
- 需要如实说明的偏离：受 36 灯 84 mil 节距与 SOT-23 焊盘尺寸限制，Q/R 的 x 坐标相对规范模板做了必要错列微调（Q=3430/3535、R=3355/3615，详见第 0 节），但 y 同灯、layer=2、rot=90 及按 net 严格配对均满足；离线校验已全面 PASS。
- 真 DRC 为阶段 3 唯一最终判据，离线 PASS ≠ 真 DRC PASS；本阶段未做任何 EDA 操作。
- 全部如实汇报，未伪造。**未碰 EDA。**
