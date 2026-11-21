# B13_LUT_REF 完整阶段A+B布局报告（纯离线，未碰 EDA）

- 板名 / uuid：B13_LUT_REF / `af41eacfd0e7736e`
- 工程：`D:\Document\tempPrj\74Series-CNN`
- 对象：6U + 25LED（24信号 + 电源LEDP1）+ 24Q + 48R + 1RP = **104 个全部重排**；**无排针 J**，仅板框 polygon 固定（未列入 layout.json）。
- 板框：`['R', 0, 0, 3937.0079, 3228.3465, 0, 0]`（layer 11），x∈[0,3937]，y∈[-3228,0]（y 向下为负）。

---

## 1. 阶段A：U 分列（6 片，全部 rot=90 / layer1）

无 J，按“紧凑排列 + 信号流强连接相邻”分 3 列；每片本体从 footprint 的 `L##.#-W##.#` 换算（DIP-28: L37.0mm≈1456.7mil / W13.5mm；DIP-20: L25.9mm≈1019.7mil / W6.6mm）。

| 列 | x (mil) | U（器件 / 功能） | y (mil) | 备注 |
|---|---:|---|---:|---|
| C1 | 400 | U11001 AT27C512R ROM-L（LUT_A/ROM_L） | -820 | DIP-28 |
| C1 | 400 | U11002 AT27C512R ROM-H（LUT_A/ROM_H） | -2350 | DIP-28 |
| C2 | 1000 | U11003 HCT574 A 地址锁存（A0-A7 / LUT_A） | -700 | DIP-20 |
| C2 | 1000 | U11004 HCT574 B 地址锁存（B0-B7 / LUT_A） | -1900 | DIP-20 |
| C3 | 1600 | U11005 HCT574 PROD 低字节锁存 | -700 | DIP-20 |
| C3 | 1600 | U11006 HCT574 PROD 高字节锁存 | -1900 | DIP-20 |

- ROM 对（U11001/U11002）同列相邻；A/B 锁存对（U11003/U11004）同列相邻；PROD 锁存对（U11005/U11006）同列相邻；三列按 ROM→A/B→PROD 信号流排列。
- 同层相邻列焊盘横向净距：C1↔C2 = 66.66 mil、C2↔C3 = 178.1 mil；同列相邻 U 纵向本体间隙：C1 159.1 mil、C2/C3 229.1 mil；本体零重叠。

### 同层 U-U 最小焊盘净距（独立脚本 `check_uu_gap.py` 实测）

从 `sim_dump.json` 读取 rot 变换后的真实焊盘坐标，遍历全部 layer1 不同网络 U-U 焊盘对，`gap = 中心距 − r1 − r2`：

```
同层(layer1) 不同net U-U 焊盘对数 = 7540
最小净距 = 66.6564 mil  (U11001(/LUT_A0) <-> U11003(/LUT_A5))
最小净距 = 66.6564 mil (>=10 即 PASS): PASS
```

**同层 U-U 最小焊盘 gap = 66.66 mil ≥ 10 mil，rc=0**（远超 10mil 规划目标，给真 DRC 留足余量）。

---

## 2. 阶段B：LED 正面单列 + Q/R/RP 背面按网表严格配对

- **LED**：全部 layer1 / rot0 / 单列 x=3845.5；24 信号灯节距 **120 mil**（y=-200 至 -2960），电源灯 LEDP1 y=-3140（跨组距 180 mil），y 总范围 [-3140, -200]。25 灯非标准数量，`verify_led_layout` 对 25 灯跳过精确节距分布检查，仅验结构（单列/rot/layer/电源灯最下/Q-R 同 y/RP 同 y/固定对象）。
- **从上往下 = 数据 → 控制 → 电源**：数据组 A0-A5（6）→ 数据组 LUT_A0-A15（16）→ 控制组 LUT_AB_LATCH / LUT_PROD_LATCH（2）→ 电源 LEDP1（1）。
- **Q**：24 个，每非电源 LED 同 y 1 个，背面 layer2 / rot90 / x=3535。
- **R**：48 个，每非电源 LED 同 y 2 个，背面 layer2 / rot90 / x=3467（基极限流）与 x=3603（LED 限流）。
- **RP**：RP1 与 LEDP1 同 y=-3140，背面 layer2 / rot90 / x=3535（距 LED 列 x3845 为 310 mil > 300 mil，规避 B09-4 的 RP(+5V)↔LEDP(GND) Clearance=0 风险）。

### 配对依据（由 board.json 网表 net 连通唯一确定，24Q+48R 无重复无遗漏）

`LED pin1 → Q pin3（集电极）`；`Q pin1（基极）→ 基极电阻 pin1（其 pin2 接信号 net）`；`LED pin2 → LED 限流电阻 pin2（其 pin1 接 +VLED）`。程序校验 72 个 Q/R 器件全部唯一映射，无剩余。

### LED 分组顺序表（top → bottom）

| # | LED | y (mil) | 信号 net | Q | R(基极) | R(LED) | 分组 |
|---:|---|---:|---|---|---|---|---|
| 0 | LED_A0 | -200 | A0 | Q19 | R38 | R37 | 数据 A 总线 |
| 1 | LED_A1 | -320 | A1 | Q20 | R40 | R39 | 数据 A 总线 |
| 2 | LED_A2 | -440 | A2 | Q21 | R42 | R41 | 数据 A 总线 |
| 3 | LED_A3 | -560 | A3 | Q22 | R44 | R43 | 数据 A 总线 |
| 4 | LED_A4 | -680 | A4 | Q23 | R46 | R45 | 数据 A 总线 |
| 5 | LED_A5 | -800 | A5 | Q24 | R48 | R47 | 数据 A 总线 |
| 6 | LED_LUT_A0 | -920 | /LUT_A0 | Q7 | R14 | R13 | 数据 LUT 地址 |
| 7 | LED_LUT_A1 | -1040 | /LUT_A1 | Q8 | R16 | R15 | 数据 LUT 地址 |
| 8 | LED_LUT_A2 | -1160 | /LUT_A2 | Q11 | R22 | R21 | 数据 LUT 地址 |
| 9 | LED_LUT_A3 | -1280 | /LUT_A3 | Q12 | R24 | R23 | 数据 LUT 地址 |
| 10 | LED_LUT_A4 | -1400 | /LUT_A4 | Q13 | R26 | R25 | 数据 LUT 地址 |
| 11 | LED_LUT_A5 | -1520 | /LUT_A5 | Q14 | R28 | R27 | 数据 LUT 地址 |
| 12 | LED_LUT_A6 | -1640 | /LUT_A6 | Q15 | R30 | R29 | 数据 LUT 地址 |
| 13 | LED_LUT_A7 | -1760 | /LUT_A7 | Q16 | R32 | R31 | 数据 LUT 地址 |
| 14 | LED_LUT_A8 | -1880 | /LUT_A8 | Q17 | R34 | R33 | 数据 LUT 地址 |
| 15 | LED_LUT_A9 | -2000 | /LUT_A9 | Q18 | R36 | R35 | 数据 LUT 地址 |
| 16 | LED_LUT_A10 | -2120 | /LUT_A10 | Q3 | R9 | R3 | 数据 LUT 地址 |
| 17 | LED_LUT_A11 | -2240 | /LUT_A11 | Q4 | R10 | R4 | 数据 LUT 地址 |
| 18 | LED_LUT_A12 | -2360 | /LUT_A12 | Q5 | R11 | R5 | 数据 LUT 地址 |
| 19 | LED_LUT_A13 | -2480 | /LUT_A13 | Q6 | R12 | R6 | 数据 LUT 地址 |
| 20 | LED_LUT_A14 | -2600 | /LUT_A14 | Q9 | R18 | R17 | 数据 LUT 地址 |
| 21 | LED_LUT_A15 | -2720 | /LUT_A15 | Q10 | R20 | R19 | 数据 LUT 地址 |
| 22 | LED_LUT_AB_LATCH | -2840 | LUT_AB_LATCH | Q1 | R7 | R1 | 控制 |
| 23 | LED_LUT_PROD_LATCH | -2960 | LUT_PROD_LATCH | Q2 | R8 | R2 | 控制 |
| 24 | LEDP1 | -3140 | PWR(GND/$1N392) | — | — | RP1 | 电源 |

---

## 3. 硬判据 PASS 原文（均 `python -I`，rc=0）

### 3.1 `verify_led_layout.py`（rc=0）

```
LED数=25 x列={3846: 25} 节距分布={180.0: 1, 120.0: 23} y范围[-3140,-200]
  电源灯(1个): ['LEDP1']
  电源灯在最下 OK y=[-3140]
Q: 24个 每非电源LED同y1个=OK; R:48个 每非电源LED同y2个=OK
  每个电源灯都有同y RP OK
固定对象(板框/J): OK
结论: PASS — LED/Q/R/RP布局全部符合规范
```

### 3.2 `strict_check_all.py`（rc=0）

```
[同层间隙] gap<6.0mil(参考线,规划宜>=10mil): 0 对
[越界] y符号-1 x[0,3937] y[-3228,0]: 0 处 (J豁免)
[本体] 同层重叠>4mil^2: 0 对
[异层TH-SMD] xy外沿间隙<25.0mil: 0 对, 真实重叠(gap<0): 0 对 (仅真实重叠判FAIL;接近项gap>=0仅供参考,原板可能存在且DRC=0)
结论: PASS — 全部合规(y符号-1)
```

### 3.3 附加离线校验

- `check_uu_gap.py`：同层 U-U 最小焊盘 gap = **66.6564 mil ≥10**，rc=0。
- `check_all_overlap.py`：器件两两重合 0 / 焊盘重合 0 / 越界 0，rc=0 PASS。

---

## 4. 固定对象未动确认

| 类别 | 数量 | board.json vs sim_dump.json 差异 |
|---|---:|---|
| 板框 outline polygon（layer11） | 1 | **0**（数组完全一致，未列入 layout.json） |
| 排针 J | 0 | **0**（本板无 J，校验器 J 检查自动跳过） |

- `verify_led_layout.py` 固定对象检查 = OK。结论：**固定对象零变动**。
- 其余 104 个 U/LED/Q/R/RP 全部在 layout.json 中（6U + 25LED + 24Q + 48R + 1RP）。

---

## 5. 指标对比（原板 → 新布局，越小越好）

| 指标 | 原板 board.json | 新布局 sim_dump.json | 变化 |
|---|---:|---:|---|
| 总网络布线跨度 wire_span | 199405 | 151193 | **−48212（约 −24.2%）** |
| 排针对齐偏差 pin_deviation | 不适用（无 J，工具输出“无排针/芯片连接，无法计算偏差”） | 同左 | 排针对齐目标改为紧凑排列（见第1节） |

- 原值/新值均用 `tools/layout_tools/wire_span.py`、`pin_deviation.py` 对原始 board.json 与 sim_dump.json 分别跑出（纯报告工具，退出码恒 0）。

---

## 6. 交付物与执行记录

目录：`tools/B13_batch/plans/B13_LUT_REF/`

| 文件 | 说明 |
|---|---|
| `layout.json` | 完整 104 条（6U + 25LED + 24Q + 48R + 1RP，x/y/rot/layer）；板框/J 不列入 |
| `sim_dump.json` | board.json + layout.json 合成的完整 dump（104 器件 / 356 焊盘） |
| `report.md` | 本报告 |
| `preview.svg` | 布局预览（U 三列蓝、LED 单列粉、Q/R/RP 背面紫/绿、板框） |

执行链（全程离线、`python -I`，未访问 localhost:49620、未用任何 eda_*/bridge/export/apply/drc、未 kill/启动 lceda-pro）：

1. `mkdir -p tools/B13_batch/plans/B13_LUT_REF/`
2. `python -I tools/B13_batch/plan_work/gen_layout.py .../B13_LUT_REF_board.json .../layout.json` → rc=0（104 条）
3. `python -I tools/layout_tools/make_layout_dump.py .../board.json .../layout.json .../sim_dump.json` → rc=0
4. `python -I tools/layout_tools/verify_led_layout.py .../sim_dump.json .../board.json` → **rc=0 PASS**
5. `python -I tools/layout_tools/strict_check_all.py .../sim_dump.json` → **rc=0 PASS**
6. `python -I tools/B13_batch/plan_work/check_uu_gap.py .../sim_dump.json` → rc=0，最小 gap 66.66 mil
7. `python -I tools/layout_tools/check_all_overlap.py .../sim_dump.json` → rc=0 PASS
8. `python -I tools/layout_tools/wire_span.py` / `pin_deviation.py` 对比 → 见第 5 节
9. `python -I tools/B13_batch/plan_work/gen_preview.py .../sim_dump.json .../preview.svg` → rc=0

**结论**：6 片 U 分 3 列全 rot90、本体零重叠、同层 U-U 最小焊盘净距 66.66 mil ≥10；25 灯单列按“数据(A/LUT_A)→控制(LATCH)→电源(LEDP1)”分组、节距 120/跨组 180；24Q/48R/1RP 按网表 net 严格配对背面布置，RP 远离 LED 列 310 mil；板框 polygon 零变动、无 J；两个硬判据 `verify_led_layout`、`strict_check_all` 均 rc=0 PASS。全部如实汇报，未伪造。未碰 EDA。注意：离线 PASS ≠ 真 DRC PASS，真 DRC 仍为最终判据（本阶段未做真 DRC）。
