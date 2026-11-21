# B06-7_CONV2 完整阶段 A+B 离线布局规划报告

- 板名：B06-7_CONV2，uuid=`a2e6de1206f77143`
- 规划目录：`tools/B06_batch/plans/B06-7_CONV2/`
- 几何唯一依据：`tools/B06_batch/data/B06-7_CONV2_board.json`（阶段1实测导出）+ 同目录 `B06-7_CONV2_netlist/`
- 坐标系：y 向下为负；板框实测 `['R',0,0,3937.0079,3228.3465,0,0]` → x[0,3937] y[-3228,0]
- 本板：**13 U + 21 LED**（20 信号 LED + LEDP1）+ 20 Q + 40 R + 1 RP + 1 J（共 96 器件 / 468 焊盘）
- **全程离线**：未访问 localhost:49620；未运行任何 eda_* / bridge / export / apply / drc 脚本；未 kill/启动 lceda-pro
- 固定对象仅板框 polygon 与排针 J20507，绝对未动，且不列入 layout.json

---

## 1. 硬判据校验 PASS 原文（退出码 0）

### 1.1 `verify_led_layout.py` —— rc=0 PASS

```
LED数=21 x列={3846: 21} 节距分布={192.0: 2, 122.0: 18} y范围[-3140,-560]
  电源灯(1个): ['LEDP1']
  电源灯在最下 OK y=[-3140]
Q:20个(每信号LED≥1同y;冗余0)=OK; R:40个(每信号LED≥2同y;冗余0)=OK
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

---

## 2. 同层 U-U 最小焊盘净距（独立脚本实测，≥10 mil）

从 `sim_dump.json` 直接读取 13 片 U 的**实测焊盘坐标**（make_layout_dump 已按 rot 90 旋转焊盘），遍历全部同层（layer1）不同 net 的 U-U 焊盘对，按 `gap = 中心距 − r1 − r2`（r = max(pad[1],pad[2])/2）计算：

```
U-U 同层不同net焊盘对总数: 20333
U-U 同层最小焊盘净距 = 16.2782 mil   (U8012 <-> U8027)
次小: 16.3167 / 16.3181 (U8012 <-> U8036)，其余均 ≥ 26.5 mil
```

**同层 U-U 最小焊盘 gap = 16.28 mil ≥ 10 mil，满足铁律要求。**

> 附注（据实）：全局同层最小净距为 6.98 mil，出现在背面 Q21022↔R31043（x=3535/3603 同 y）。该 Q-R 近距是 21LED 标准布局的固定模式，与真 DRC=0 的样板 B08-3_FC1（6.92 mil，Q8020↔R8035）几乎一致且略大；样板真 DRC 已验证不报此对。U-U（用户硬约束对象）最小 16.28 mil，余量充足。

---

## 3. LED 分组（阶段 B，从上 y 大 → 下 y 小）

21 个 LED 全部正面 layer=1、rot=0、单列 **x=3845.5**；组内节距 **122 mil**，跨组距 **192 mil**（节距分布 122×18 + 192×2，与 21LED 模板一致）。从上往下 **数据 14 → 控制 6 → 电源 1（LEDP1）**。

| # | y (mil) | LED | 分组 | 同 y 背面 Q (x=3535,rot90) | 同 y R+VLED (x=3603,rot90) | 同 y R信号 (x=3467,rot90) |
|---:|---:|---|---|---|---|---|
| 1 | -560 | LED_DATA4 | 数据 | Q21021 | R31041 | R31042 |
| 2 | -682 | LED_DATA5 | 数据 | Q21022 | R31043 | R31044 |
| 3 | -804 | LED_ACC23 | 数据 | Q21039 | R31077 | R31078 |
| 4 | -926 | LED_IN_ADDR0 | 数据 | Q21046 | R31088 | R31089 |
| 5 | -1048 | LED_IN_ADDR1 | 数据 | Q21047 | R31090 | R31091 |
| 6 | -1170 | LED_IN_ADDR2 | 数据 | Q21048 | R31092 | R31093 |
| 7 | -1292 | LED_IN_ADDR3 | 数据 | Q21049 | R31094 | R31095 |
| 8 | -1414 | LED_W_ADDR0 | 数据 | Q21050 | R31096 | R31097 |
| 9 | -1536 | LED_W_ADDR1 | 数据 | Q21051 | R31098 | R31099 |
| 10 | -1658 | LED_W_ADDR2 | 数据 | Q21052 | R31100 | R31101 |
| 11 | -1780 | LED_W_ADDR3 | 数据 | Q21053 | R31102 | R31103 |
| 12 | -1902 | LED_OUT_ADDR0 | 数据 | Q21054 | R31104 | R31105 |
| 13 | -2024 | LED_OUT_ADDR1 | 数据 | Q21055 | R31106 | R31107 |
| 14 | -2146 | LED_OUT_ADDR2 | 数据 | Q21056 | R31108 | R31109 |
| — | — | **跨组距 192** | — | — | — | — |
| 15 | -2338 | LED_SY12_C0 | 控制 | Q21041 | R31080 | R2 |
| 16 | -2460 | LED_INA_C0 | 控制 | Q21042 | R31081 | R3 |
| 17 | -2582 | LED_KX_LAST_LO_N | 控制 | Q21040 | R31079 | R1 |
| 18 | -2704 | LED_BUSY_N | 控制 | Q21043 | R31082 | R31083 |
| 19 | -2826 | LED_ADD_SEL0 | 控制 | Q21044 | R31084 | R31085 |
| 20 | -2948 | LED_ADD_SEL1 | 控制 | Q21045 | R31086 | R31087 |
| — | — | **跨组距 192** | — | — | — | — |
| 21 | -3140 | LEDP1 | 电源 | —（RP1@x=3535,rot90,layer2） | — | — |

- **配对严格按网表 net 连通关系计算**：LED pin1 net → 同 y Q 的 pin3；LED pin2 net → 同 y +VLED 电阻 pin1；Q pin1（基极）net → 同 y 信号电阻 pin2；LEDP1（GND）→ RP1（+5V/GND）。20 Q、40 R 各用一次，无遗漏无重复（已脚本断言 unique Q=20、unique R=40、Rvled/Rsig 无交集）。
- Q/R/RP 全部背面 layer=2、rot=90；RP1 放 x=3535，与 LED 列 x=3845.5 相距 310.5 mil（≥300 mil，规避 B09-4 的 RP↔LEDP Clearance 教训）。

---

## 4. U 列分配（阶段 A，13 片 / 5 列）

13 片 U 全部正面 layer=1、rot=90；本体长度逐片从 footprint `L##.#-W##.#` 解析（×1000/25.4），未套表。列内按排针理想 y / 信号流排序（地址锁存 U8146/U8147 排针 14pin 靠最左，强连接对相邻）。列 x 统一 450 mil 间距，跨列焊盘水平净距约 74~87 mil（远 ≥10 mil）。

| 列 | x (mil) | 片数 | 芯片（上→下，y mil） | 本体间隙 |
|---:|---:|---:|---|---|
| C1 | 380 | 2 | U8146(-1093.42) ↓ U8147(-2134.92) | 10 |
| C2 | 830 | 3 | U8128(-801.02) ↓ U8124(-1614.17) ↓ U8131(-2427.32) | 10 / 10 |
| C3 | 1280 | 3 | U8040(-824.64) ↓ U8030(-1614.17) ↓ U8035(-2403.70) | 10 / 10 |
| C4 | 1730 | 3 | U8036(-732.12) ↓ U8012(-1614.17) ↓ U8027(-2496.22) | 10 / 10 |
| C5 | 2180 | 2 | U8023(-1207.60) ↓ U8127(-2008.93) | 10 |

- 封装：C1 为 PDIP-20(L26.2)，U8012 为 PDIP-20(L24.5)，其余为 DIP-16(L19.8/L20.4)；本体零重叠。
- 信号流：U8146↔U8128、U8147↔U8131（MX2 强连接）、U8124↔U8040/U8030（地址总线）、U8030↔U8027↔U8023（数据通路）均按相邻列排布。
- 首列焊盘最左边 x≈189.9，排针 J 焊盘最右 x=145，间隔 44.9 mil；末列 U 焊盘最右 x≈2370，与背面 Q/R 区（x≥3467）间隔 >1000 mil，异层 TH-SMD 真实重叠 0 对。

---

## 5. 固定对象未动核对（board.json vs sim_dump.json 逐项）

| 类别 | 数量 | x/y/rot/layer/pins/bbox 差异项 |
|---|---:|---:|
| 板框 outline polygon（layer 11） | 1 | **0**（数组完全一致：`['R',0,0,3937.0079,3228.3465,0,0]`） |
| 排针 J20507（x=95,y=-1620,rot=90,64pin） | 1 | **0**（x/y/rot/layer、全部 64 焊盘坐标/net、bbox 完全一致） |

- 板框与 J 均未列入 layout.json（保持原坐标）；`verify_led_layout.py` 固定对象检查 = OK。
- 器件总数 96→96、焊盘总数 468→468 不变。**结论：固定对象零变动。**
- 其余 U/LED/Q/R/RP 共 95 个为本次授权重排对象，全部在 layout.json 中（13U+21LED+20Q+40R+1RP）。

---

## 6. 指标对比（原板 → 新布局，均越小越好）

| 指标 | 原板（board.json） | 新布局（sim_dump.json） | 变化 |
|---|---:|---:|---|
| 排针 y 偏差总和 | 12895 | 8910 | **−3985（约 −30.9%）** |
| 排针 y 偏差平均 | 992 mil | 685 mil | **−307 mil（约 −30.9%）** |
| 总网络布线跨度 | 291346 | 192407 | **−98939（约 −34.0%）** |

- 原值用同一工具跑原始 `B06-7_CONV2_board.json`，新值跑 `sim_dump.json`；两工具为纯报告工具（退出码恒 0），数值前后对比由主代理裁决。
- 最大偏差芯片由 U8036(2223 mil) 降至 U8036(1788 mil)。

---

## 7. 交付物与验证链执行记录

| 文件 | 说明 |
|---|---|
| `layout.json` | 完整 95 条：U13 + LED21 + Q20 + R40 + RP1（x/y/rot/layer）；板框/J 不列入 |
| `sim_dump.json` | board.json + layout.json 合成的完整 dump（96 器件 / 468 焊盘） |
| `report.md` | 本报告 |
| `preview.svg` | 完整布局预览（U 按 5 列着色、LED 正面、Q/R/RP 背面、排针 J、板框） |

执行命令（均 `python -I`，全程离线）：
1. `mkdir -p tools/B06_batch/plans/B06-7_CONV2/`
2. 写完整 `layout.json`（95 条）
3. `python -I tools/layout_tools/make_layout_dump.py <board.json> <layout.json> <sim_dump.json>` → rc=0
4. `python -I tools/layout_tools/verify_led_layout.py <sim_dump.json> <board.json>` → **rc=0 PASS**
5. `python -I tools/layout_tools/strict_check_all.py <sim_dump.json>` → **rc=0 PASS**
6. 独立 U-U gap 脚本 → **rc=0，同层 U-U 最小 gap=16.28 mil ≥10 mil**
7. `pin_deviation.py` / `wire_span.py` 新值 vs 原始 board.json → 见第 6 节
8. `gen_preview_b067.py` → `preview.svg`

**结论**：U 分 5 列本体零重叠、跨列焊盘水平净距充足，独立核对同层 U-U 最小焊盘 gap **16.28 mil ≥10 mil**；LED 21 个单列分组顺序正确（数据14→控制6→电源1）、节距 122/跨组 192；Q/R/RP 按网表配对背面布置、RP1 远离 LED 列 310 mil；板框与排针零变动；两个硬判据 verify_led_layout 与 strict_check_all 均 rc=0 PASS。全部如实汇报，未伪造。**未碰 EDA。**
