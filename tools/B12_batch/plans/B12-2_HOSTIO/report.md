# B12-2_HOSTIO 完整阶段 A+B 离线布局规划报告

- 板名：B12-2_HOSTIO，uuid=`0a492c0aa955e7cc`
- 规划目录：`tools/B12_batch/plans/B12-2_HOSTIO/`
- 几何唯一依据：`tools/B12_batch/data/B12-2_HOSTIO_board.json`（阶段 1 实测导出）+ 同目录 `B12-2_HOSTIO_netlist/`
- 坐标系：y 向下为负；板框实测 `['R',0,0,3937.0079,3228.3465,0,0]` → x[0,3937] y[-3228,0]
- 元件统计：**2 U（PDIP-20）+ 21 LED（20 非电源 + LEDP1）+ 20 Q + 44 R + 1 RP + 1 J + 4 TH 指示灯 D + 板框**
- **全程离线**：未访问 `localhost:49620`；未运行 `bridge_run.py` / 任何 `eda_*.py` / `export_board.py` / `apply_xy.py` / `eda_drc.py`；未 kill/启动 lceda-pro
- 固定对象：仅板框 polygon 与排针 J21102（绝对不动，未列入 layout.json）

---

## 0. 本板非标准点与实测网表分析（多余 4R）

标准 21LED 板为 40R（每非电源 LED 2R），本板 **44R，多 4 个**。逐 net 实测（board.json 焊盘 net 连通 + .net 网表交叉核对）结论：

- **标准 40R**：每个非电源 LED 配 2R —— 1 个 `+VLED` 限流电阻（接 LED 阳极 net，如 `R12019` 的 `$4N1889 {LED_LOAD_DATA0,R12019}` ↔ `+VLED`）+ 1 个信号/基极电阻（接 Q 基极 net，如 `R12020` 的 `LOAD_DATA0` ↔ `$4N1885 {Q12010,R12020}`）。
- **多余 4R = R10017 / R10018 / R10019 / R10020**：跨接在 IO 状态指示灯 D 与 ST 状态信号之间，属上拉/限流冗余，非标准 2R 成员：

| 多余 R | 一端 net（同 D/LED_LED_* 基极 R） | 另一端 net（同 ST_* 信号 R） | 同 y 归属（按连通） |
|---|---|---|---|
| R10017 | `/B12_S10_TOP_IO/LED_BUSY` {D10002, R10017, **R30140**} | `/B12_S10_TOP_IO/ST_BUSY` {J, R10017, R30148, U10008} | LED_LED_BUSY (y=-2094) |
| R10018 | `/B12_S10_TOP_IO/LED_DONE` {D10003, R10018, **R30142**} | `ST_DONE` {J, R10018, R30150, U10008} | LED_LED_DONE (y=-2216) |
| R10019 | `/B12_S10_TOP_IO/LED_RESULT_VALID` {D10004, R10019, **R30146**} | `ST_RESULT_VALID` {J, R10019, R30154, U10008} | LED_LED_RESULT_VALID (y=-2460) |
| R10020 | `/B12_S10_TOP_IO/LED_ERROR` {D10005, R10020, **R30144**} | `ST_ERROR` {J, R10020, R30152, U10008} | LED_LED_ERROR (y=-2338) |

- 关键判据：R10017 与 `R30140`（LED_LED_BUSY 的基极 R）共享 `/B12_S10_TOP_IO/LED_BUSY` net，且 D10002 同挂该 net → 多余 R 按连通关系放 LED_LED_* 同 y（x=3380，避开 3467/3603 标准 R 与 Q3535）。
- **4 个 TH 指示灯 D10002-D10005**（LED-TH，layer1）是 IO 状态指示灯，原在板外默认位置（x 为负）。二者既非固定对象（非 J/板框）也不摆入会越界 → 必须搬入板内。按连通与多余 R/LED_LED_* 同 y 摆放（x=1200 空白区，远离 U 与 LED 列）。

---

## 1. 验证链执行结果（退出码与原文，均 `python -I`，全程离线）

### 1.1 `make_layout_dump.py` —— rc=0
```
wrote tools/B12_batch/plans/B12-2_HOSTIO/sim_dump.json: comps=93, layout_entries=92 (未列出的器件保持原坐标)
```
（layout 92 条 = 2U+21LED+20Q+44R+1RP+4D；板框/J 不列入；rot 变化器件焊盘已按 R(Δ) 旋转同步。）

### 1.2 `verify_led_layout.py` —— **rc=1 FAIL（工具硬编码限制，如实报）**
```
LED数=21 x列={3846: 21} 节距分布={192.0: 2, 122.0: 18} y范围[-3140,-560]
  电源灯(1个): ['LEDP1']
  电源灯在最下 OK y=[-3140]
Q: 20个 每非电源LED同y1个=OK; R:44个 每非电源LED同y2个=FAIL
固定对象(板框/J): OK
结论: FAIL
  - R与LED同y对应不符(应每非电源LED 2个R同y)
```
**FAIL 分析（确认为工具限制，非布局错误）**：`verify_led_layout.py` 第 55 行硬编码 `rok = all(ry.get(y,0)==2 for y in nonpwr_ys) and len(ry)==len(nonpwr_ys)`，即强制「每个非电源 LED 同 y 恰好 2 个 R、且 R 总数=非电源 LED 数×2=40」。本板为非标准 44R，4 个多余 R 按连通放到了 4 个 LED_LED_* 的 y 行，使这些行同 y 有 3 个 R → 该判据必然判 FAIL。**除 R 计数外，该工具其余全部检查项均 PASS**：LED 21 个单列 x=3846、节距 122×18+192×2、电源灯在最下 (y=-3140)、Q 20 个每非电源 LED 同 y 1 个、固定对象（板框/J）OK。故 FAIL 仅由「每 LED 恰好 2R」这一针对标准 40R 板的硬编码假设触发，与本板实际连通布局无关。

### 1.3 `strict_check_all.py` —— rc=0 PASS
```
[同层间隙] gap<6.0mil(参考线,规划宜>=10mil): 0 对
[越界] y符号-1 x[0,3937] y[-3228,0]: 0 处 (J豁免)
[本体] 同层重叠>4mil^2: 0 对
[异层TH-SMD] xy外沿间隙<25.0mil: 0 对, 真实重叠(gap<0): 0 对 (仅真实重叠判FAIL;接近项gap>=0仅供参考,原板可能存在且DRC=0)
结论: PASS — 全部合规(y符号-1)
```

### 1.4 附加 `check_all_overlap.py` —— rc=0 PASS
```
=== 全器件重合仿真 (覆盖 U/LED/Q/R/J/RP 全部器件, 逐焊盘判断) ===
器件总数: 93
器件两两重合冲突: 0 处 PASS
焊盘越出板框(<11.8mil边距): 0 处 PASS
结论: PASS — 无任何器件重合、无焊盘重合、无越界
```

### 1.5 同层 U-U 最小焊盘净距独立核对 —— ≥10 mil
从 `sim_dump.json` 读 U 实测焊盘坐标（make_layout_dump 已按 rot=90 旋转），遍历 2 片 U 全部不同 net 焊盘对（396 对），按 `gap=中心距−r1−r2`（r=max(pad[1],pad[2])/2=35.95）计算：
```
同层U-U不同net焊盘对总数: 396
最小净距 = 29.9348 mil (U10003 <-> U10008)
```
**同层 U-U 最小焊盘 gap = 29.93 mil ≥ 10 mil**。两片 U 分列 x=420/820，跨列焊盘天然水平净距充足，不依赖 y 错开。

---

## 2. LED 分组顺序表（阶段 B，从上 y 大 → 下 y 小）

21 个 LED 全部正面 layer=1、rot=0、单列 **x=3845.5**；组内节距 **122 mil**、跨组距 **192 mil**（节距分布 122×18 + 192×2，与 21LED 模板一致）。从上往下 **数据 8 → 控制 12 → 电源 1（LEDP1）**。

| # | y (mil) | LED | 分组 | 同 y 背面 Q (x3535) | R+VLED (x3603) | R信号 (x3467) |
|---:|---:|---|---|---|---|---|
| 1 | -560 | LED_LOAD_DATA0 | 数据 | Q12010 | R12019 | R12020 |
| 2 | -682 | LED_LOAD_DATA1 | 数据 | Q12011 | R12021 | R12022 |
| 3 | -804 | LED_LOAD_DATA2 | 数据 | Q12012 | R12023 | R12024 |
| 4 | -926 | LED_LOAD_DATA3 | 数据 | Q12013 | R12025 | R12026 |
| 5 | -1048 | LED_LOAD_DATA4 | 数据 | Q12014 | R12027 | R12028 |
| 6 | -1170 | LED_LOAD_DATA5 | 数据 | Q12015 | R12029 | R12030 |
| 7 | -1292 | LED_LOAD_DATA6 | 数据 | Q12016 | R12031 | R12032 |
| 8 | -1414 | LED_LOAD_DATA7 | 数据 | Q20057 | R30113 | R30114 |
| — | — | **跨组距 192** | — | — | — | — |
| 9 | -1606 | LED_BUSY | 控制 | Q20063 | R30125 | R30126 |
| 10 | -1728 | LED_DONE | 控制 | Q20064 | R30127 | R30128 |
| 11 | -1850 | LED_ERROR | 控制 | Q20065 | R30129 | R30130 |
| 12 | -1972 | LED_RESULT_VALID | 控制 | Q20069 | R30137 | R30138 |
| 13 | -2094 | LED_LED_BUSY | 控制 | Q20070 | R30139 | R30140 + **R10017**(x3380) + **D10002**(x1200,layer1) |
| 14 | -2216 | LED_LED_DONE | 控制 | Q20071 | R30141 | R30142 + **R10018**(x3380) + **D10003**(x1200,layer1) |
| 15 | -2338 | LED_LED_ERROR | 控制 | Q20072 | R30143 | R30144 + **R10020**(x3380) + **D10005**(x1200,layer1) |
| 16 | -2460 | LED_LED_RESULT_VALID | 控制 | Q20073 | R30145 | R30146 + **R10019**(x3380) + **D10004**(x1200,layer1) |
| 17 | -2582 | LED_ST_BUSY | 控制 | Q20074 | R30147 | R30148 |
| 18 | -2704 | LED_ST_DONE | 控制 | Q20075 | R30149 | R30150 |
| 19 | -2826 | LED_ST_ERROR | 控制 | Q20076 | R30151 | R30152 |
| 20 | -2948 | LED_ST_RESULT_VALID | 控制 | Q20077 | R30153 | R30154 |
| — | — | **跨组距 192** | — | — | — | — |
| 21 | -3140 | LEDP1 | 电源 | — (RP1@3535,x=3535 同 y) | — | — |

- Q/R 严格按网表 net 连通配对：LED pin 的 `$4N` net → 同 y Q 的 pin；LED 阳极 net → 同 y +VLED R；Q 基极 net → 同 y 信号 R；LEDP1 的 LEDPWR_A → RP1。20 Q、40 标准 R 各用一次，无遗漏无重复；多余 4R 与 4 个 D 按连通放同 y（见第 0 节）。
- RP1 放 x=3535（**远离 LED 列 x3845 至少 300 mil**），与 LEDP1 同 y=-3140，规避 B09-4 的 RP(SMD+5V)↔LEDP(TH GND) 0 间隙教训。

---

## 3. U 列分配（阶段 A，2 片 / 2 列）

2 片 U 全部正面 layer=1、**rot=90**；本体长度逐片从 footprint `L##.#-W##.#` 解析（×1000/25.4），未套表。列内仅 1 片，无重叠；列距 400 mil。

| 列 | x (mil) | 芯片 | 排针理想 y | 实际 y | 排针连接网数 |
|---:|---:|---|---:|---:|---:|
| C1 | 420 | U10003 | -1992 | -1992 | 18（连接多，靠左） |
| C2 | 820 | U10008 | -1732 | -1732 | 16 |

- U10003 焊盘局部 x 偏移 ±156.3、U10008 ±150，pad r=35.95；跨列最近焊盘中心距 93.7 mil → 水平净距约 21.8 mil。两片 U 的 y 也错开 260 mil，实测同层 U-U 最小 gap 29.93 mil（见 1.5）。
- U 本体零重叠；U 与 J 最右焊盘水平净距 >50 mil。

---

## 4. 固定对象未动核对（board.json vs sim_dump.json 逐项）

| 类别 | 数量 | x/y/rot/layer/pins 差异项 |
|---|---:|---:|
| 板框 outline polygon（layer 11） | 1 | **0**（数组完全一致 `['R',0,0,3937.0079,3228.3465,0,0]`） |
| 排针 J21102（x=95,y=-1620,rot=90,64pin） | 1 | **0**（x/y/rot/layer 及全部 64 焊盘坐标/net 完全一致） |

- 板框 polygon 与 J 均未列入 layout.json（保持原坐标）；`verify_led_layout.py` 固定对象检查 = OK。
- 结论：**固定对象（板框 polygon、排针 J）零变动**。
- 其余 92 个为本次授权的重排对象：2U + 21LED + 20Q + 44R + 1RP + 4D（D 为非固定 TH 件，不摆入会越界，故列入）。

---

## 5. 指标对比（原板 → 新布局，均越小越好）

| 指标 | 原板（board.json） | 新布局（sim_dump.json） | 变化 |
|---|---:|---:|---|
| 排针 y 偏差总和 | 3227 | 1 | **−3226（约 −99.97%）** |
| 排针 y 偏差平均 | 1613 mil | 0 mil | **−1613 mil** |
| 总网络布线跨度 | 242149 | 111037 | **−131112（约 −54.2%）** |

- 两片 U 的 y 精确落在其排针理想 y（U10003 -1992、U10008 -1732），偏差≈0；原板 U 在板外默认位置（y≈-252/-246），偏差 1740/1487 mil。
- 原值基线用同一工具跑原始 `B12-2_HOSTIO_board.json`，新值跑 `sim_dump.json`；两工具为纯报告工具（退出码恒 0）。

---

## 6. 交付物与验证链执行记录

| 文件 | 说明 |
|---|---|
| `layout.json` | 完整 92 条：2U+21LED+20Q+44R+1RP+4D（x/y/rot/layer）；板框/J 不列入 |
| `sim_dump.json` | board.json + layout.json 合成的完整可仿真 dump（93 器件） |
| `report.md` | 本报告 |
| `preview.svg` | 完整布局预览（U 两列、LED 正面分组、Q/R/RP 背面、D 指示灯、排针 J、板框） |

执行命令（均 `python -I`，全程离线）：
1. `mkdir -p tools/B12_batch/plans/B12-2_HOSTIO/`
2. 写完整 `layout.json`
3. `python -I tools/layout_tools/make_layout_dump.py .../B12-2_HOSTIO_board.json .../layout.json .../sim_dump.json` → rc=0
4. `python -I tools/layout_tools/verify_led_layout.py .../sim_dump.json .../B12-2_HOSTIO_board.json` → **rc=1 FAIL（仅因 44R≠40R 的工具硬编码限制，其余全 PASS，见 1.2）**
5. `python -I tools/layout_tools/strict_check_all.py .../sim_dump.json` → **rc=0 PASS**
6. 同层 U-U gap 独立核对 → **29.93 mil ≥10 mil**
7. `python -I tools/layout_tools/check_all_overlap.py .../sim_dump.json` → rc=0 PASS
8. `pin_deviation.py` / `wire_span.py` 新值 vs 原始 board.json → 见第 5 节
9. `gen_preview_b122.py`（`tools/B12_batch/_work/`）→ `preview.svg`

**结论**：U 2 片分 2 列全 rot90、本体零重叠、同层 U-U 最小焊盘 gap **29.93 mil ≥10 mil**；LED 21 个单列分组顺序正确（122/192 节距）；20Q + 40 标准 R 按网表严格配对背面布置；多余 4R 与 4 个 TH 指示灯 D 按实测连通关系放对应 LED_LED_* 同 y；RP1 与 LEDP1 同 y 且远离 LED 列；板框与排针零变动。`strict_check_all`、`check_all_overlap` 均 rc=0 PASS，`verify_led_layout` **因本板非标准 44R 触发工具硬编码判据而 FAIL（如实报，非布局错误）**。全程未碰 EDA。
