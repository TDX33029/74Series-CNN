# B06-1_CONV2 完整阶段 A+B 离线布局规划报告

- 板名：B06-1_CONV2，uuid=`1065a48992fe514e`
- 规划目录：`tools/B06_batch/plans/B06-1_CONV2/`
- 几何与连通唯一依据：`tools/B06_batch/data/B06-1_CONV2_board.json`（阶段 1 导出实测数据包）+ 同目录 `B06-1_CONV2_netlist/`（两份 .net）
- 坐标系：y 向下为负；板框实测 `['R',0,0,3937.0079,3228.3465,0,0]` → x∈[0,3937] y∈[-3228,0]
- 本板器件：**26 U + 21 LED（20 信号灯 + LEDP1）+ 20 Q + 40 R + 1 RP + 1 J**；本次重排 108 个（J 与板框固定不动、不列入 layout.json）
- **全程离线**：未访问 localhost:49620；未运行任何 eda_* / bridge / export / apply / drc；未 kill 或启动 lceda-pro。全部命令 `python -I`。

---

## 1. 硬判据校验 PASS 原文（退出码 rc=0）

### 1.1 `verify_led_layout.py`（阶段 B LED/Q/R/RP 规范）—— rc=0 PASS

```
LED数=21 x列={3846: 21} 节距分布={192.0: 2, 122.0: 18} y范围[-3140,-560]
  电源灯(1个): ['LEDP1']
  电源灯在最下 OK y=[-3140]
Q:20个(每信号LED≥1同y;冗余0)=OK; R:40个(每信号LED≥2同y;冗余0)=OK
  每个电源灯都有同y RP OK
固定对象(板框/J): OK
结论: PASS — LED/Q/R/RP布局全部符合规范
```

### 1.2 `strict_check_all.py`（同层间隙 / 越界 / 本体 / 异层 TH-SMD）—— rc=0 PASS

```
[同层间隙] gap<6.0mil(参考线,规划宜>=10mil): 0 对
[越界] y符号-1 x[0,3937] y[-3228,0]: 0 处 (J豁免)
[本体] 同层重叠>4mil^2: 0 对
[异层TH-SMD] xy外沿间隙<25.0mil: 29 对, 真实重叠(gap<0): 0 对 (仅真实重叠判FAIL;接近项gap>=0仅供参考,原板可能存在且DRC=0)
   U8093<->R31085 gap=14.3
   U8093<->R31101 gap=14.3
   U8187<->R1 gap=14.4
   U8187<->R31076 gap=14.4
   U8091<->R31109 gap=14.4
   U8091<->R31091 gap=14.4
   U8098<->R5 gap=14.4
   U8093<->R31097 gap=14.8
结论: PASS — 全部合规(y符号-1)
```

> 异层 29 对均为「接近项」（gap≥0，最小 14.3 mil，与样板 B08-3_FC1 的 15.2 mil 同量级），真实铜箔重叠 0 对，不判 FAIL。

### 1.3 `make_layout_dump.py` —— rc=0

```
wrote .../sim_dump.json: comps=109, layout_entries=108 (未列出的器件保持原坐标)
注意: 以下器件 rot 变化(焊盘及其rot已按R(Δ)旋转): Q×20, R×40, RP1,
      U8084/U8085/U8095/U8096/U8097/U8098/U8144 (共7片U由270/0改90)
```

---

## 2. 同层 U-U 最小焊盘净距（独立脚本复核，≥10 mil）

用 `scratch_b061_offline/check_uu_gap.py` 直接从 `sim_dump.json` 读取全部 U 的**实测焊盘坐标**（make_layout_dump 已按 Δrot 旋转焊盘），遍历全部同层（layer1）**不同 net** 的 U-U 焊盘对，按 `gap = 中心距 − r1 − r2`（r = max(pad[1],pad[2])/2）计算：

```
U-U 同层不同net焊盘对总数: 106516
最小净距 = 11.3000 mil  (U8083 <-> U8085)
最差 10 对全部为 U8083<->U8085 的不同焊盘组合
```

**同层 U-U 最小焊盘 gap = 11.30 mil ≥ 10 mil（rc=0）**。该对位于相邻 PDIP-28 列 C5/C6（x=2112 / 2644，列距 532 mil，焊盘中心横向差 82.2 mil，焊盘半径和 70.9 mil → 净距 11.30 mil），与样板 B08-3_FC1 的 11.23 mil 同级。跨列净距逐列实测：C1→C2 30.05、C2→C3 29.36、C3→C4 13.50、C4→C5 13.23、C5→C6 11.30、C6→C7 21.06、C7→C8 18.15 mil，全部 ≥10 mil。

> 按 `CLEARANCE_FIX_GUIDE.md`，列距选在「焊盘水平净距天然 ≥10 mil」区间，不依赖 y 错开；U 保持 rot=90（仅 7 片由原 270/0 归正为 90，make_layout_dump 已按 -Δ 旋转焊盘），避免 B06-3 那种 rot 变更引发的离线漏检风险。

---

## 3. LED 分组顺序表（阶段 B，从上 y 大 → 下 y 小）

21 灯全部正面 layer=1、rot=0、单列 **x=3845.5**；组内节距 **122 mil**、跨组距 **192 mil**（节距分布 122×18 + 192×2，与 21LED 模板完全一致）。从上往下 **数据 14 → 控制 6 → 电源 1（LEDP1）**；语义分组参考本板既有规划 `tools/plan_work/B06-1_CONV2/plan.json` 的 ledGroups 与同构板 B06-3 标准分组（ACC* 归控制组）。

| # | y (mil) | LED | 分组 | 同 y 背面 Q (x=3535,rot90) | 同 y R信号 (x=3467,rot90) | 同 y R+VLED (x=3603,rot90) |
|---:|---:|---|---|---|---|---|
| 1 | -560 | LED_S12_13 | 数据 | Q21043 | R5 | R31081 |
| 2 | -682 | LED_S12_12 | 数据 | Q21042 | R4 | R31080 |
| 3 | -804 | LED_S12_11 | 数据 | Q21041 | R3 | R31079 |
| 4 | -926 | LED_S12_10 | 数据 | Q21040 | R2 | R31078 |
| 5 | -1048 | LED_PSUM_C3 | 数据 | Q21048 | R31091 | R31090 |
| 6 | -1170 | LED_PSUM_C2 | 数据 | Q21047 | R31089 | R31088 |
| 7 | -1292 | LED_PSUM_C1 | 数据 | Q21046 | R31087 | R31086 |
| 8 | -1414 | LED_PSUM16 | 数据 | Q21057 | R31109 | R31108 |
| 9 | -1536 | LED_PSUM15 | 数据 | Q21056 | R31107 | R31106 |
| 10 | -1658 | LED_PSUM14 | 数据 | Q21055 | R31105 | R31104 |
| 11 | -1780 | LED_PSUM13 | 数据 | Q21054 | R31103 | R31102 |
| 12 | -1902 | LED_PSUM12 | 数据 | Q21053 | R31101 | R31100 |
| 13 | -2024 | LED_PSUM11 | 数据 | Q21052 | R31099 | R31098 |
| 14 | -2146 | LED_PSUM10 | 数据 | Q21051 | R31097 | R31096 |
| — | — | **跨组距 192** | — | — | — | — |
| 15 | -2338 | LED_SHIFT_EN | 控制 | Q21045 | R31085 | R31084 |
| 16 | -2460 | LED_RESET_N | 控制 | Q21049 | R31093 | R31092 |
| 17 | -2582 | LED_POINT_LAST_C | 控制 | Q21039 | R1 | R31077 |
| 18 | -2704 | LED_POINT_LAST | 控制 | Q21044 | R31083 | R31082 |
| 19 | -2826 | LED_CLK | 控制 | Q21050 | R31095 | R31094 |
| 20 | -2948 | LED_ACC22 | 控制 | Q21038 | R31076 | R31075 |
| — | — | **跨组距 192** | — | — | — | — |
| 21 | -3140 | LEDP1 | 电源 | —（RP1@3535,rot90,layer2） | — | — |

**Q/R/RP 严格按 board.json 网表 net 连通配对**：LED.pin1 net → 同 y Q.pin3；LED.pin2 net → 同 y VLED 电阻 pin2（pin1=+VLED）；Q.pin1 net → 同 y 信号电阻 pin1。20 Q、40 R 各用一次（无冗余、无遗漏），RP1 对 LEDP1（pin1=GND / pin2=+5V）同 y，x=3535 距 LED 列 3845.5 达 310.5 mil（≫300 mil，避开 B09-4 的 SMD-+5V 与 TH-GND 零间隙教训）。

---

## 4. U 列分配（阶段 A，26 片 / 8 列，全部 rot=90 layer=1）

本体长度逐片从 footprint `L##.#-W##.#` 解析（×1000/25.4），未套表；列内按排针理想 y 从上到下排序，排针连接多的列居左（C1 含 11/10/10/6 J-net 芯片，C2 含 7×4 J-net，C7 为 3×4 J-net，最低连接的放在 C3/C4/C8）。列 x 非等距，按焊盘半宽错列以避开跨列同层间隙冲突。

| 列 | x (mil) | 片数 | 芯片（上→下，括号内 y / 本体长度 mil） | 列内本体间隙 (mil) |
|---:|---:|---:|---|---|
| C1 | 380 | 4 | U8090(-397,L780) ↓ U8095(-1184,L780) ↓ U8096(-1972,L780) ↓ U8097(-2759,L780) | 8 / 8 / 8 |
| C2 | 768 | 4 | U8071(-397,L803) ↓ U8070(-1208,L803) ↓ U8069(-2019,L803) ↓ U8068(-2830,L803) | 8 / 8 / 8 |
| C3 | 1166 | 3 | U8144(-354,L760) ↓ U8066(-1254,L1020) ↓ U8067(-2284,L1020) | 10 / 10 |
| C4 | 1564 | 3 | U8072(-501,L1020) ↓ U8073(-1531,L1020) ↓ U8092(-2440,L780) | 10 / 10 |
| C5 | 2112 | 2 | U8082(-700,L1457) ↓ U8083(-2167,L1457) | 10 |
| C6 | 2644 | 2 | U8084(-700,L1457) ↓ U8085(-2167,L1457) | 10 |
| C7 | 3184 | 4 | U8074(-396,L803) ↓ U8075(-1208,L803) ↓ U8076(-2019,L803) ↓ U8077(-2830,L803) | 8 / 8 / 8 |
| C8 | 3560 | 4 | U8098(-397,L780) ↓ U8091(-1184,L780) ↓ U8093(-1972,L780) ↓ U8187(-2763,L787) | 8 / 8 / 8 |

- 相邻本体间隙：4 片满员列 8 mil，非满员列 10 mil，**0 紧贴**；本体零重叠（strict_check [本体]=0 对）。
- PDIP-14（U8144，焊盘半径 39.35 mil，较宽）放 C3 而非最右列，避开背面 R 带；最右列 C8 焊盘（x=3560±150，r≈31.5）与 R@3467 的异层最小间隙 14.3 mil、与 LED 列左焊盘的间隙 26.45 mil，均留足余量。

---

## 5. 固定对象未动核对（board.json vs sim_dump.json 逐项）

| 类别 | 数量 | x/y/rot/layer/pins/bbox 差异项 |
|---|---:|---|
| 板框 outline polygon（layer 11） | 1 | **0**（数组完全一致：`['R',0,0,3937.0079,3228.3465,0,0]`） |
| 排针 J20501（x=95,y=-1620,rot=90,64pin） | 1 | **0**（x/y/rot/layer、64 焊盘坐标/net、bbox 完全一致） |

- 板框 polygon 与 J 均未列入 layout.json（保持原坐标）；`verify_led_layout.py` 固定对象检查 = OK。
- 焊盘总数原板 724 → 新布局 724（一致）；其余 108 个器件（26U+21LED+20Q+40R+1RP）为本次授权重排对象，全部列入 layout.json。
- 结论：**固定对象（板框 polygon、排针 J）零变动**。

---

## 6. 指标对比（原板 → 新布局，均越小越好）

| 指标 | 原板（board.json） | 新布局（sim_dump.json） | 变化 |
|---|---:|---:|---|
| 排针 y 偏差总和 | 18739 | 17780 | −959（约 −5.1%） |
| 排针 y 偏差平均 | 1041 mil | 988 mil | −53 mil（约 −5.1%） |
| 总网络布线跨度 | 677824 | 483354 | −194470（约 −28.7%） |

- 原值用同一工具跑原始 board.json，新值跑 sim_dump.json；两工具为纯报告工具（退出码恒 0）。
- 说明：原板 U 虽已在板内但位置乱（部分靠近 y=-419），新布局 8 列信号流排布使布线跨度大幅下降；排针偏差仅小幅改善是因该板多个 U 的“理想 y”本身就集中在 -2000~-3000 而 J 焊盘 y 分布较散（与样板 B08-3 同类现象）。

---

## 7. 交付物与验证链执行记录

| 文件 | 说明 |
|---|---|
| `layout.json` | 完整 108 条：U26 + LED21 + Q20 + R40 + RP1（x/y/rot/layer）；板框/J 不列入 |
| `sim_dump.json` | board.json + layout.json 合成的完整可仿真 dump（109 器件 / 724 焊盘） |
| `report.md` | 本报告 |
| `preview.svg` | 完整布局预览（8 列正面 U 分色、正面 LED 单列、背面 Q/R/RP 虚线、排针 J、板框） |

执行命令（均 `python -I`，全程离线）：
1. `mkdir -p tools/B06_batch/plans/B06-1_CONV2/`
2. `python -I scratch_b061_offline/build_layout.py` → 写 108 条 `layout.json`
3. `python -I tools/layout_tools/make_layout_dump.py .../B06-1_CONV2_board.json .../layout.json .../sim_dump.json` → rc=0
4. `python -I tools/layout_tools/verify_led_layout.py .../sim_dump.json .../B06-1_CONV2_board.json` → **rc=0 PASS**
5. `python -I tools/layout_tools/strict_check_all.py .../sim_dump.json` → **rc=0 PASS**
6. `python -I scratch_b061_offline/check_uu_gap.py .../sim_dump.json` → **rc=0，同层 U-U 最小 gap=11.30 mil ≥10 mil**
7. `python -I scratch_b061_offline/gen_preview.py .../sim_dump.json .../preview.svg` → rc=0
8. `pin_deviation.py` / `wire_span.py` 新值 vs 原始 board.json → 第 6 节

**结论**：U 分 8 列全部 rot90、本体零重叠、跨列焊盘水平净距全部 ≥11.30 mil（独立复核同层 U-U 最小 gap 11.30 mil ≥10 mil）；21 LED 单列分组顺序正确、节距 122/跨组 192；20 Q/40 R/RP1 按网表严格配对背面布置；板框与排针零变动；两个硬判据 `verify_led_layout` 与 `strict_check_all` 均 rc=0 PASS。全部如实汇报，未伪造。

> 提醒（如实说明）：按 `FULL_AB_SPEC.md`，离线 PASS ≠ 真 DRC PASS；本板尚未做阶段 3 应用与真 DRC 验证（按要求全程未碰 EDA）。若后续真 DRC 出现跨列 Clearance，按 `CLEARANCE_FIX_GUIDE.md` 微调对应列 x 并重新跑验证链。
