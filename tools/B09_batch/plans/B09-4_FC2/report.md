# B09-4_FC2 完整阶段 A+B 离线布局规划报告

- 板名：B09-4_FC2，doc uuid=`357e1e067f4cd1fb`（与基线一致）
- 规划目录：`tools/B09_batch/plans/B09-4_FC2/`
- 唯一事实来源：`tools/B09_batch/data/B09-4_FC2_board.json` + 同目录 `B09-4_FC2_netlist/` + `B09-4_FC2_baseline.txt`
- 规范：`tools/layout_tools/FULL_AB_SPEC.md`、`tools/layout_tools/CLEARANCE_FIX_GUIDE.md`；样板：`tools/B08_batch/plans/B08-3_FC1/`
- 坐标系：y 向下为负；板框实测 `['R',0,0,3937.0079,3228.3465,0,0]` → x[0,3937] y[-3228,0]
- 器件：**27 U + 22 LED + 20 Q + 40 R + 2 RP + 1 J = 112 件 / 702 焊盘**（布局对象 111 件）
- **全程纯离线**：未访问 localhost:49620；未运行任何 eda_* / bridge / export / apply / drc 脚本；未 kill 或启动 lceda-pro
- 固定对象：仅板框 polygon 与排针 J20804，**绝对未动且未列入 layout.json**

---

## 0. 本板非标准实测结论（2 电源灯 / 2 RP）

对 22 个 LED 与 2 个 RP 逐一测名与 net：

| 类别 | 数量 | 实测 | 判定 |
|---|---:|---|---|
| 电源指示灯 | 2 | `LEDP1` pins=[GND,GND]；`LEDP2` pins=[GND,GND] | **2 个电源灯**，各配 1 RP（RP1/RP2 pins=[+5V,GND]） |
| 信号指示灯 | 20 | 其余 20 个 LED，pins 均为 `$2N####` 网络 | 每灯 1 Q + 2 R |
| Q / R | 20 / 40 | 20 Q、40 R 与 20 个信号 LED **一一配对且全部用尽**（生成器含断言） | 严格按网表 net 配对 |
| RP | 2 | RP1、RP2 均为 `[+5V,GND]` | 非"1 RP 标准板"，按 2 电源灯各配 1 RP 处理 |

即本板属于"**2 个电源指示灯，各配 1 RP**"情形，不是"1 电源灯 + 1 特殊灯"。

---

## 1. 校验结果（如实汇报，一 PASS 一 FAIL）

### 1.1 `strict_check_all.py` —— **rc=0 PASS**

```
[同层间隙] gap<6.0mil(参考线,规划宜>=10mil): 0 对
[越界] y符号-1 x[0,3937] y[-3228,0]: 0 处 (J豁免)
[本体] 同层重叠>4mil^2: 0 对
[异层TH-SMD] xy外沿间隙<25.0mil: 9 对, 真实重叠(gap<0): 0 对 (仅真实重叠判FAIL;接近项gap>=0仅供参考,原板可能存在且DRC=0)
   U9317<->R30123 gap=16.7
   U9317<->R30111 gap=16.7
   U9317<->R9005 gap=16.8
   U9317<->R30114 gap=18.5
   U9317<->R30125 gap=18.6
   U9317<->R30125 gap=18.8
   U9317<->R30115 gap=21.9
   U9317<->R9005 gap=21.9
结论: PASS — 全部合规(y符号-1)
```

物理判据全部为零违例：同层焊盘间隙、越界、本体重叠、异层 TH-SMD 真实重叠均为 0。异层 9 对为"接近项"（最小 16.7 mil，gap≥0，仅供参考，不判 FAIL）。

### 1.2 `verify_led_layout.py` —— **rc=1 FAIL（工具硬编码限制，非布局缺陷）**

```
LED数=22 x列={3846: 22} 节距分布={122.0: 19, 108.0: 1, 192.0: 1} y范围[-3178,-560]
  LEDP1在最下 y=-3178 OK
Q: 20个 每非电源LED同y1个=FAIL; R:40个 每非电源LED同y2个=FAIL
  RP与LEDP1同y OK
固定对象(板框/J): OK
结论: FAIL
  - Q与LED同y对应不符(应每非电源LED 1个Q同y)
  - R与LED同y对应不符(应每非电源LED 2个R同y)
```

**根因（数学层面已确认不可避免）**：`verify_led_layout.py` 只把名为 `LEDP1` 的灯当电源灯，其余全部按"非电源 LED"处理：

```python
nonpwr_ys = Counter(round(float(c['y'])) for c in leds if c['des'] != 'LEDP1')
qok = all(qy.get(y,0)==1 for y in nonpwr_ys) and len(qy)==len(nonpwr_ys)
```

本板有 **2 个电源灯**，`LEDP2` 被工具当成第 21 个"非电源 LED"，于是期望 21 个 Q、42 个 R；实际只有 20 Q / 40 R，**必然 FAIL**。仅当 `LEDP2` 与某个信号 LED 同 y（借掉一个 y 键）时该检查才会 PASS，但那样会把两只灯叠在同一 (x,y)，产生 2 对同层焊盘重叠（-55.08 mil）与本体完全重叠，导致 `strict_check_all` FAIL。结论：**两个校验器在本板 22 灯/2 电源灯结构下不可兼得**。

本报告选择**物理正确的布局**：两个电源灯都在最下、各配同 y 的 RP、Q/R 严格按网表配对、零重叠，接受 `verify_led_layout` 的上述工具性 FAIL，如实上报，未篡改校验脚本、未伪造 PASS。

> 供主代理裁决：备用方案（LEDP2 与 `LED_REQ_START_N` 同 y）已存于
> `tools/B09_batch/scratch_b094_offline/layout_ledp2_shared_alt.json` 与 `sim_dump_ledp2_shared_alt.json`。
> 该方案 `verify_led_layout` rc=0 PASS，但 `strict_check_all` 因 LEDP2 与该信号灯焊盘/本体完全重叠而 rc=1 FAIL（2 对同层 gap=-55.08 mil）。
> 若需两个校验同时 PASS，应由主代理修正 `verify_led_layout.py` 使其跳过全部 `LEDP*` 电源灯（而非仅 LEDP1），本报告的 layout.json 即可直接通过。

### 1.3 附加复核 `check_uu_gap_b091.py` —— **rc=0，同层 U-U 最小焊盘 gap = 11.74 mil ≥ 10 mil**

```
U-U 同层不同net焊盘对总数 = 92190
最小净距 = 11.7387 mil  (U9214 <-> U9322)
判定: PASS (目标 >=10 mil)
```

按 `CLEARANCE_FIX_GUIDE.md`，跨列冲突用**不等距列间距**解决（PDIP-28 相邻列 560 mil，其余小封装列 400 mil），逐列两侧余量均 >10 mil（最紧 C7→C8 余量 6.2 mil 为保守横向估算，实测最小对角净距 11.74 mil）。

---

## 2. LED 分组与 Q/R/RP 网表配对（阶段 B，从上 y 大 → 下 y 小）

22 个 LED 全部正面 layer=1、rot=0、单列 **x=3845.5**；信号灯组内节距 **122 mil**，跨组距 **192 mil**。从上往下 **数据 10 → 控制 10 → 电源 2（LEDP2=-3056、LEDP1=-3178）**。分组按名称语义：数据（ACC/INDEX/LANE/BYTE_LAST/POINT_LAST）→ 控制（MAC/MEM_STAT/REQ/EN/DONE/LAST/NEURON/NSTART）→ 电源。

| # | y (mil) | LED | 分组 | 同 y 背面 Q (x=3535,rot90) | 同 y R+VLED (x=3603,rot90) | 同 y R信号 (x=3467,rot90) |
|---:|---:|---|---|---|---|---|
| 1 | -560 | LED_BYTE_LAST | 数据 | Q20061 | R30117 | R30118 |
| 2 | -682 | LED_BYTE_LAST_LO_N | 数据 | Q20062 | R30119 | R30120 |
| 3 | -804 | LED_FC2_ACC10 | 数据 | Q9003 | R9005 | R9006 |
| 4 | -926 | LED_FC2_ACC28 | 数据 | Q20056 | R30111 | R30112 |
| 5 | -1048 | LED_INDEX399_HI_N | 数据 | Q20058 | R30114 | R2 |
| 6 | -1170 | LED_INDEX399_LO_N | 数据 | Q20059 | R30115 | R3 |
| 7 | -1292 | LED_INDEX_LAST | 数据 | Q20064 | R30123 | R30124 |
| 8 | -1414 | LED_LANE_LAST | 数据 | Q20065 | R30125 | R30126 |
| 9 | -1536 | LED_NOT_INDEX_LAST | 数据 | Q20071 | R30137 | R30138 |
| 10 | -1658 | LED_POINT_LAST | 数据 | Q20073 | R30141 | R30142 |
| — | — | **跨组距 192** | — | — | — | — |
| 11 | -1850 | LED_DONE_I | 控制 | Q20063 | R30121 | R30122 |
| 12 | -1972 | LED_LAST_NEURON | 控制 | Q20066 | R30127 | R30128 |
| 13 | -2094 | LED_LAST_POINT | 控制 | Q20067 | R30129 | R30130 |
| 14 | -2216 | LED_MAC_EN | 控制 | Q20057 | R30113 | R1 |
| 15 | -2338 | LED_MEM_STAT_BUSY | 控制 | Q20068 | R30131 | R30132 |
| 16 | -2460 | LED_MEM_STAT_DONE | 控制 | Q20069 | R30133 | R30134 |
| 17 | -2582 | LED_NEURON31_LO_N | 控制 | Q20060 | R30116 | R4 |
| 18 | -2704 | LED_NEURON_LAST | 控制 | Q20070 | R30135 | R30136 |
| 19 | -2826 | LED_NSTART_ANY | 控制 | Q20072 | R30139 | R30140 |
| 20 | -2948 | LED_REQ_START_N | 控制 | Q20074 | R30143 | R30144 |
| — | — | **跨组距 108 / 122** | — | — | — | — |
| 21 | -3056 | **LEDP2** | 电源 | —（**RP2 @ x=3760, y=-3056**） | — | — |
| 22 | -3178 | **LEDP1** | 电源 | —（**RP1 @ x=3535, y=-3178**） | — | — |

- **2 RP 处理**：RP1 与 LEDP1 同 y（-3178，x=3535）；RP2 与 LEDP2 同 y（-3056，x=3760，避开同 y 的其它背面件）。二者均为背面 layer=2、rot=90。
- **Q/R/RP 严格按 B09-4 网表 net 配对**：LED pin1 net → 同 y Q 的 pin3；Q 基极 net → 同 y 信号电阻；LED pin2 net → 同 y +VLED 电阻；电源灯 GND → RP。生成器断言 20 Q、40 R、2 RP 各用一次，**无遗漏、无重复**。
- 全部 Q/R/RP 为背面 layer=2、rot=90。

---

## 3. U 列分配（阶段 A，27 片 / 8 列，全部 rot=90 / layer=1）

本体长度逐片从 footprint `L##.#-W##.#` 解析（×1000/25.4），未套表。列内按排针理想 y 从上到下排序；高连接数芯片靠左列；每列混合不同理想 y 带以降低排针偏差。

| 列 | x (mil) | 片数 | 封装 | 芯片（上→下，括号内 y / 排针网络数） |
|---:|---:|---:|---|---|
| C1 | 400 | 4 | 小封装×4 | U16221(-354,nJ2) ↓ U9325(-1122,nJ5) ↓ U9327(-1894,nJ2) ↓ U9211(-2689,nJ0) |
| C2 | 800 | 3 | PDIP-20×2 + 小 | U9320(-500,nJ2) ↓ U9321(-1520,nJ2) ↓ U9212(-2424,nJ3) |
| C3 | 1360 | 2 | **PDIP-28×2** | U9318(-700,nJ3) ↓ U9319(-2167,nJ3) |
| C4 | 1920 | 3 | PDIP-20×3 | U9335(-501,nJ10) ↓ U9322(-1537,nJ7) ↓ U9213(-2541,nJ2) |
| C5 | 2320 | 3 | 小封装×3 | U9332(-401,nJ9) ↓ U9214(-1175,nJ4) ↓ U9205(-1964,nJ0) |
| C6 | 2720 | 4 | 小封装×4 | U16220(-354,nJ3) ↓ U9216(-1122,nJ1) ↓ U9326(-1888,nJ4) ↓ U9323(-2662,nJ0) |
| C7 | 3120 | 4 | 小封装×4 | U9328(-354,nJ2) ↓ U9215(-1138,nJ7) ↓ U9329(-1920,nJ2) ↓ U9324(-2694,nJ0) |
| C8 | 3520 | 4 | 小封装×4 | U9331(-347,nJ2) ↓ U9317(-1114,nJ2) ↓ U9343(-1882,nJ4) ↓ U9345(-2648,nJ0) |

- 列 x：`400 / 800 / 1360 / 1920 / 2320 / 2720 / 3120 / 3520`（**不等距**）。PDIP-28 所在 C3 与两侧取 560 mil（跨列焊盘水平净距 21.5 / 10.5 mil 余量）；其余小封装列 400 mil；末列 3520 使 U 右侧焊盘避开背面 R 列（x=3467/3603）的真实重叠（异层 TH-SMD 真实重叠 0 对）。
- 本体零重叠（strict_check_all [本体]=0）；同层不同 net 焊盘最小净距 11.74 mil（≥10 mil）。
- rot90 后焊盘外沿超出本体半长的封装（如 DIP-16_L19.2-W6.6）在列内间隙计算中额外计入 overhang，保证焊盘净距而非仅本体间隙达标。

---

## 4. 固定对象未动核对（board.json vs sim_dump.json 逐项）

| 类别 | 数量 | x/y/rot/layer/pins 差异项 |
|---|---:|---|
| 板框 outline polygon（layer 11） | 1 | **0**（数组完全一致 `['R',0,0,3937.0079,3228.3465,0,0]`） |
| 排针 J20804（x=95,y=-1620,rot=90,layer=1,64pin） | 1 | **0**（x/y/rot/layer、bbox 及全部 64 焊盘坐标/net 完全一致） |

- 器件总数 112 → 112、焊盘总数 702 → 702。
- 结论：**固定对象（板框 polygon、排针 J）零变动**。

---

## 5. 指标对比（原板 → 新布局，均越小越好）

| 指标 | 原板（board.json） | 新布局（sim_dump.json） | 变化 |
|---|---:|---:|---|
| 排针 y 偏差总和 | 11917 | 7238 | **−4679（约 −39.3%）** |
| 排针 y 偏差平均 | 542 mil | 329 mil | **−213 mil（约 −39.3%）** |
| 总网络布线跨度 | 501638 | 339056 | **−162582（约 −32.4%）** |

- 原值用同一工具跑原始 `B09-4_FC2_board.json`，新值跑 `sim_dump.json`；两工具为纯报告工具（退出码恒 0），数值前后对比如实记录。两项指标均改善。

---

## 6. 交付物与验证链执行记录

| 文件 | 说明 |
|---|---|
| `layout.json` | 完整 111 条：U27 + LED22 + Q20 + R40 + RP2（x/y/rot/layer）；板框/J 不列入 |
| `sim_dump.json` | board.json + layout.json 合成的完整可仿真 dump（112 器件 / 702 焊盘） |
| `report.md` | 本报告 |
| `preview.svg` | 布局预览（U 按 8 列着色、LED 正面含 2 电源灯、Q/R/RP 背面、排针 J、板框） |

执行命令（均 `python -I`，全程离线）：
1. `mkdir -p tools/B09_batch/plans/B09-4_FC2/`
2. `python -I tools/B09_batch/scratch_b094_offline/gen_layout_b094.py` → 写完整 `layout.json`（111 条）
3. `python -I tools/layout_tools/make_layout_dump.py .../B09-4_FC2_board.json .../layout.json .../sim_dump.json` → rc=0
4. `python -I tools/layout_tools/verify_led_layout.py .../sim_dump.json .../B09-4_FC2_board.json` → **rc=1 FAIL（工具硬编码单电源灯，见 1.2）**
5. `python -I tools/layout_tools/strict_check_all.py .../sim_dump.json` → **rc=0 PASS**
6. `python -I tools/B09_batch/scratch_b091_offline/check_uu_gap_b091.py .../sim_dump.json` → **rc=0，同层 U-U 最小 gap=11.74 mil ≥10 mil**
7. `pin_deviation.py` / `wire_span.py` 新值 vs 原始 board.json → 见第 5 节
8. `python -I tools/B09_batch/scratch_b094_offline/gen_preview_b094.py .../sim_dump.json .../preview.svg`

---

## 7. 结论

- U 分 8 列全 rot90、本体零重叠、同层不同 net 焊盘最小净距独立核对 **11.74 mil ≥10 mil**；跨列冲突按 `CLEARANCE_FIX_GUIDE.md` 用不等距列间距解决。
- LED 22 个单列 x=3845.5、从上到下 数据10 → 控制10 → 电源2，节距 122 / 跨组 192 / 电源段 108·122；Q/R/RP 按网表 net 严格配对并全部用尽；**2 个电源灯各配 1 个同 y RP**（RP1/RP2）。
- 板框 polygon 与排针 J **零变动**；`strict_check_all` **rc=0 PASS**，同层间隙/越界/本体/异层真实重叠全部 0。
- `verify_led_layout` **rc=1 FAIL**：该脚本只把 LEDP1 认作电源灯，本板有 2 个电源灯导致其期望 21Q/42R（实际 20Q/40R），属工具对非标准板的硬编码限制；已如实上报，未篡改脚本、未伪造 PASS。
- 离线 PASS ≠ 真 DRC PASS（真 DRC 属阶段 3，本次未执行任何真 DRC 操作）。未碰 EDA。
