# B09-2_FC2 完整阶段 A+B 离线布局规划报告

- 板名：B09-2_FC2，uuid=`4712cbb3e3f11a83`
- 规划目录：`tools/B09_batch/plans/B09-2_FC2/`
- 几何唯一依据：`tools/B09_batch/data/B09-2_FC2_board.json` + 同目录 `B09-2_FC2_netlist/`；规范 `tools/layout_tools/FULL_AB_SPEC.md`、`CLEARANCE_FIX_GUIDE.md`；样板 `tools/B08_batch/plans/B08-3_FC1/`
- 坐标系：y 向下为负；板框实测 `['R',0,0,3937.0079,3228.3465,0,0]` → x[0,3937] y[-3228,0]
- 本板：**26 U + 21 LED + 20 Q + 40 R + 1 RP + 1 J**（U 分 8 列全 rot90；LED 正面单列；Q/R/RP 背面 layer2）
- **全程离线**：未访问 localhost:49620；未运行 bridge_run.py / 任何 eda_*.py / export_board.py / apply_xy.py / eda_drc.py；未 kill/启动 lceda-pro
- 固定对象：仅板框 polygon 与排针 J20802，二者绝对未动且**未列入 layout.json**

---

## 1. 硬判据校验 PASS 原文（退出码 0）

### 1.1 `verify_led_layout.py`（LED/Q/R/RP 布局规范）—— rc=0 PASS

```
LED数=21 x列={3846: 21} 节距分布={192.0: 2, 122.0: 18} y范围[-3140,-560]
  LEDP1在最下 y=-3140 OK
Q: 20个 每非电源LED同y1个=OK; R:40个 每非电源LED同y2个=OK
  RP与LEDP1同y OK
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

> 本板异层 TH-SMD 接近项为 **0 对**（样板 B08-3 为 24 对），裕量更充足。

---

## 2. 同层 U-U 最小焊盘净距（独立脚本核对，≥10 mil）

用 `check_uu_gap.py` 直接从 `sim_dump.json` 读取全部 U 经 rot90 旋转后的**实测焊盘坐标**，遍历全部同层（layer1）不同 net 的 U-U 焊盘对，按 `gap = 中心距 − r1 − r2`（r = max(pad[1],pad[2])/2）计算：

```
U-U 同层不同net焊盘对总数: 107248
最小净距 = 10.9600 mil  (U9278 <-> U9280)
```

**同层 U-U 最小焊盘 gap = 10.96 mil ≥ 10 mil，rc=0**。跨列冲突按 `CLEARANCE_FIX_GUIDE.md` 用**不等距列间距**解决：PDIP-28 相邻列取 532 mil（跨列焊盘交叉净距 ≈11 mil），PDIP-28 与非 P28 邻列拉到 ≥536 mil 进入"未交叉"区间（水平净距天然 >10 mil），其余列 374~396 mil，逐列两侧余量均 >10 mil，本体零重叠。

---

## 3. LED 分组与 Q/R/RP 网表配对（阶段 B，从上 y 大 → 下 y 小）

21 个 LED 全部正面 layer=1、rot=0、单列 **x=3845.5**；组内节距 **122 mil**，跨组距 **192 mil**（节距分布 122×18 + 192×2，与 21LED 模板一致）。从上往下 **数据 18 → 控制 2 → 电源 1（LEDP1=-3140）**。分组按名称语义（PSUM/ACC/SAT/S12/S34→数据；CLK/SHIFT_EN→控制；LEDP1→电源）。

| # | y (mil) | LED | 分组 | 同 y 背面 Q (x=3535,rot90) | 同 y R+VLED (x=3603,rot90) | 同 y R信号 (x=3467,rot90) |
|---:|---:|---|---|---|---|---|
| 1 | -560 | LED_FC2_SAT_FLAG | 数据 | Q9018 | R9030 | R9031 |
| 2 | -682 | LED_FC2_ACC19 | 数据 | Q9012 | R9023 | R9024 |
| 3 | -804 | LED_PSUM0 | 数据 | Q9026 | R9046 | R9047 |
| 4 | -926 | LED_PSUM1 | 数据 | Q9027 | R9048 | R9049 |
| 5 | -1048 | LED_PSUM4 | 数据 | Q9019 | R9032 | R9033 |
| 6 | -1170 | LED_PSUM5 | 数据 | Q9020 | R9034 | R9035 |
| 7 | -1292 | LED_PSUM6 | 数据 | Q9021 | R9036 | R9037 |
| 8 | -1414 | LED_PSUM7 | 数据 | Q9022 | R9038 | R9039 |
| 9 | -1536 | LED_PSUM10 | 数据 | Q9028 | R9050 | R9051 |
| 10 | -1658 | LED_PSUM11 | 数据 | Q9029 | R9052 | R9053 |
| 11 | -1780 | LED_PSUM16 | 数据 | Q9030 | R9054 | R9055 |
| 12 | -1902 | LED_PSUM17 | 数据 | Q9031 | R9056 | R9057 |
| 13 | -2024 | LED_PSUM_C0 | 数据 | Q9023 | R9040 | R9041 |
| 14 | -2146 | LED_PSUM_C1 | 数据 | Q9024 | R9042 | R9043 |
| 15 | -2268 | LED_S12_10 | 数据 | Q9014 | R9026 | R2 |
| 16 | -2390 | LED_S12_11 | 数据 | Q9015 | R9027 | R3 |
| 17 | -2512 | LED_S12_16 | 数据 | Q9016 | R9028 | R4 |
| 18 | -2634 | LED_S34_10 | 数据 | Q9017 | R9029 | R5 |
| — | — | **跨组距 192** | — | — | — | — |
| 19 | -2826 | LED_CLK | 控制 | Q9025 | R9044 | R9045 |
| 20 | -2948 | LED_SHIFT_EN | 控制 | Q9013 | R9025 | R1 |
| — | — | **跨组距 192** | — | — | — | — |
| 21 | -3140 | LEDP1 | 电源 | — (RP1@3535,rot90) | — | — |

- **Q/R/RP 严格按 B09-2 网表 net 连通配对**：LED pin1 net → 同 y Q 的 pin3；LED pin2 net → 同 y +VLED 电阻 pin2；Q 的基极 net → 同 y 信号电阻 pin1；LEDP1 的 GND net → RP1。20 Q、40 R 各用一次，无遗漏无重复（生成器内含断言）。

---

## 4. U 列分配（阶段 A，26 片 / 8 列，全部 rot=90 / layer=1）

本体长度逐片从 footprint `L##.#-W##.#` 解析（×1000/25.4），未套表；同封装列内按排针理想 y 从上到下排序；排针连接多的芯片靠左列，强连接相邻（输入 DIP-16 → 锁存 PDIP-20 → FC 核心 PDIP-28 → 输出 DIP-16）。

| 列 | x (mil) | 片数 | 芯片（上→下，括号内 y） | 列内本体间隙 (mil) |
|---:|---:|---:|---|---|
| C1 | 380 | 4 | U9256(-394.3) ↓ U9255(-1203.3) ↓ U9254(-2015.4) ↓ U9253(-2826.1) | 5.89 / 8.89 / 7.61 |
| C2 | 754 | 4 | U9259(-394.3) ↓ U9260(-1206.9) ↓ U9261(-2019.7) ↓ U9262(-2829.2) | 9.43 / 9.68 / 6.28 |
| C3 | 1139 | 3 | U9251(-734.4) ↓ U9252(-1763.3) ↓ U9341(-2675.0) | 9.19 / 8.17 |
| C4 | 1535 | 3 | U9257(-498.8) ↓ U9258(-1529.6) ↓ U9285(-2449.0) | 11.18 / 7.99 |
| C5 | 2081 | 2 | U9267(-705.9) ↓ U9268(-2171.0) | 8.39 |
| C6 | 2613 | 2 | U9269(-834.5) ↓ U9270(-2302.9) | 11.69 |
| C7 | 3149 | 4 | U9278(-394.3) ↓ U9275(-1185.8) ↓ U9276(-1975.2) ↓ U9277(-2764.2) | 12.0 / 9.86 / 9.43 |
| C8 | 3523 | 4 | U9280(-394.3) ↓ U9281(-1183.4) ↓ U9279(-1969.3) ↓ U9283(-2757.6) | 9.58 / 6.32 / 8.76 |

- 相邻本体间隙 5.89~12.0 mil，满员 4 片列用 4~6 mil 档，**0 紧贴**、本体零重叠（`strict_check_all` 本体判据 0 对）。
- 列 x 不等距：C5↔C6（两 PDIP-28 列）532 mil；C4↔C5 546 mil、C6↔C7 536 mil（跨列焊盘水平净距天然 >10 mil）；其余 374~396 mil。平移前逐列核对两侧邻列余量均 >10 mil。
- 无排针网络的 4 片 PDIP-28（U9267~U9270）成对置于 C5/C6；U9341（DIP-14，本体最宽）置于 C3，避免紧邻 PDIP-28 列造成本体冲突。

---

## 5. 固定对象未动核对（board.json vs sim_dump.json 逐项）

| 类别 | 数量 | x/y/rot/layer/pins 差异项 |
|---|---:|---|
| 板框 outline polygon（layer 11） | 1 | **0**（数组完全一致：`['R',0,0,3937.0079,3228.3465,0,0]`） |
| 排针 J20802（x=95,y=-1620,rot=90,layer=1,64pin） | 1 | **0**（x/y/rot/layer 及全部 64 焊盘坐标/net 完全一致） |

- 板框 polygon 与 J 均未列入 layout.json（保持原坐标）；`verify_led_layout.py` 固定对象检查 = OK。
- 器件总数 109、allPads 726 前后一致。其余 U/LED/Q/R/RP 共 108 个为本次授权重排对象，全部列入 layout.json。

---

## 6. 指标对比（原板 → 新布局，均越小越好）

| 指标 | 原板（board.json） | 新布局（sim_dump.json） | 变化 |
|---|---:|---:|---|
| 排针 y 偏差总和 | 33367 | 15502 | **−17865（约 −53.5%）** |
| 排针 y 偏差平均 | 1854 mil | 861 mil | **−993 mil（约 −53.6%）** |
| 总网络布线跨度 | 683215 | 496626 | **−186589（约 −27.3%）** |

- 原值基线用同一工具跑原始 `B09-2_FC2_board.json`，新值跑 `sim_dump.json`；两工具为纯报告工具（退出码恒 0），数值前后对比供主代理裁决。
- 两项指标均改善。

---

## 7. 交付物与验证链执行记录

| 文件 | 说明 |
|---|---|
| `layout.json` | 完整 108 条：U26 + LED21 + Q20 + R40 + RP1（x/y/rot/layer）；板框/J 不列入 |
| `sim_dump.json` | board.json + layout.json 合成的完整可仿真 dump（109 器件 / 726 焊盘） |
| `report.md` | 本报告 |
| `preview.svg` | 完整布局预览（U 按 8 列着色、LED 正面、Q/R/RP 背面、排针 J、板框） |

执行命令（均 `python -I`，全程离线）：
1. `mkdir -p tools/B09_batch/plans/B09-2_FC2/`
2. 写完整 `layout.json`
3. `python -I tools/layout_tools/make_layout_dump.py .../B09-2_FC2_board.json .../layout.json .../sim_dump.json` → rc=0
4. `python -I tools/layout_tools/verify_led_layout.py .../sim_dump.json .../B09-2_FC2_board.json` → **rc=0 PASS**
5. `python -I tools/layout_tools/strict_check_all.py .../sim_dump.json` → **rc=0 PASS**
6. `python -I scratch_b083_offline/check_uu_gap.py .../sim_dump.json` → **rc=0，同层 U-U 最小 gap=10.96 mil ≥10 mil**
7. `pin_deviation.py` / `wire_span.py` 新值 vs 原始 board.json → 见第 6 节
8. `gen_preview.py` → `preview.svg`

**结论**：U 分 8 列全 rot90、本体零重叠、同层不同 net 焊盘最小净距独立核对 **10.96 mil ≥10 mil**；LED 21 个单列分组顺序正确、节距 122/跨组 192；Q/R/RP 严格按网表配对背面布置；板框与排针零变动；两个硬判据 `verify_led_layout` 与 `strict_check_all` 均 **rc=0 PASS**。全部如实汇报，未伪造。离线 PASS ≠ 真 DRC PASS（真 DRC 属阶段 3），但已按规范把间隙目标设到 ≥10 mil 留余量。**未碰 EDA**。
