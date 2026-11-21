# B06-6_CONV2 完整阶段 A+B 离线布局规划报告

- 板名：B06-6_CONV2，uuid=`55d63dec0f1ca079`
- 规划目录：`tools/B06_batch/plans/B06-6_CONV2/`
- 几何唯一依据：`tools/B06_batch/data/B06-6_CONV2_board.json`（阶段 1 实测导出数据包）+ 同目录 `B06-6_CONV2_netlist/`
- 坐标系：y 向下为负；板框实测 `['R',0,0,3937.0079,3228.3465,0,0]` → x∈[0,3937] y∈[-3228,0]
- 本板：**13 U + 21 LED（20 信号 LED + LEDP1）+ 20 Q + 40 R + 1 RP + 1 J**
- **全程离线**：未访问 localhost:49620；未运行任何 bridge / eda_* / export / apply / drc 脚本；未 kill/启动 lceda-pro
- 固定对象只有板框 polygon 与排针 J（绝对不动、不列入 layout.json）；U/LED/Q/R/RP 全部为本次摆放对象

---

## 1. 硬判据校验 PASS 原文（退出码均为 0）

### 1.1 `verify_led_layout.py`（LED/Q/R/RP 布局规范）—— rc=0 PASS

命令：`python -I tools/layout_tools/verify_led_layout.py tools/B06_batch/plans/B06-6_CONV2/sim_dump.json tools/B06_batch/data/B06-6_CONV2_board.json`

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

命令：`python -I tools/layout_tools/strict_check_all.py tools/B06_batch/plans/B06-6_CONV2/sim_dump.json`

```
[同层间隙] gap<6.0mil(参考线,规划宜>=10mil): 0 对
[越界] y符号-1 x[0,3937] y[-3228,0]: 0 处 (J豁免)
[本体] 同层重叠>4mil^2: 0 对
[异层TH-SMD] xy外沿间隙<25.0mil: 0 对, 真实重叠(gap<0): 0 对 (仅真实重叠判FAIL;接近项gap>=0仅供参考,原板可能存在且DRC=0)
结论: PASS — 全部合规(y符号-1)
```

> 四项全部为 0；异层 TH-SMD 连「接近项」也为 0（U 全部位于 x≤1990，背面 SMD 带 x≥3456，水平隔离充足）。

---

## 2. 同层 U-U 最小焊盘净距（独立脚本复核，≥10 mil）

用 `tools/B06_batch/plans/B06-6_CONV2/_metrics.py` 直接从 `sim_dump.json` 读取全部 U 的**实测焊盘坐标**（make_layout_dump 已按 rot 变化旋转焊盘），遍历同层（layer1）**不同 net** 的 U-U 焊盘对，按 `gap = 中心距 − r1 − r2`（r = max(pad[1],pad[2])/2）计算：

```
[U-U same-layer different-net pad pairs] total=18676
MIN U-U pad gap = 12.0000 mil  (U8003 <-> U8005)
  12.000  U8003     <-> U8005      net1=+5V net2=/B06_S08_CONV2/C2_OX_P...
  12.000  U8003     <-> U8005      net1=/B06_S08_CONV2/C2_CNT_... net2=GND
  12.140  U8004     <-> U8006      net1=+5V net2=GND
  12.184  U8004     <-> U8145      net1=GND net2=/B06_S08_CONV2/C2_ADD_...
  12.189  U8004     <-> U8145      net1=GND net2=+5V
  13.082  U8005     <-> U8021      net1=+5V net2=UNCONNECTED-(U8021-C4-...
  13.088  U8005     <-> U8021      net1=/B06_S08_CONV2/C2_CNT_... net2=GND
  20.371  U8004     <-> U8005      ...
[J-U] min pad gap = 23.557 mil (J <-> U8006)
```

**同层 U-U 最小焊盘 gap = 12.00 mil ≥ 10 mil，rc=0**。该对位于同一列 C2（x=790）相邻两片 PDIP-16（U8003/U8005），列内按「相邻本体间隙≥8mil + 焊盘外沿净距≥12mil」逐对计算 y 间距得到；跨列相邻焊盘水平净距约 13.4 mil（列距 400 mil，最坏 DIP-14↔PDIP-16 焊盘半宽组合）。J-U 最小间隙 23.56 mil，无贴碰。

---

## 3. LED 分组（阶段 B，从上 y 大 → 下 y 小）

21 个 LED 全部正面 layer=1、rot=0、单列 **x=3845.5**；组内节距 **122 mil**，跨组距 **192 mil**（节距分布 122×18 + 192×2，与 21LED 模板一致）。从上往下 **数据 7 → 控制 13 → 电源 1（LEDP1）**；分组按名称语义（DATA/ACC/RQ/LAST_LO 为数据路径指示；PE/EN/REQ/CNT/MEM/STAT 为控制线指示）。

| # | y (mil) | LED | 分组 | 同 y 背面 Q (x=3535,rot90) | 同 y R+VLED (x=3467,rot90) | 同 y R信号 (x=3603,rot90) |
|---:|---:|---|---|---|---|---|
| 1 | -560 | LED_DATA7 | 数据 | Q21024 | R31047 | R31048 |
| 2 | -682 | LED_ACC19 | 数据 | Q21035 | R31069 | R31070 |
| 3 | -804 | LED_ACC20 | 数据 | Q21036 | R31071 | R31072 |
| 4 | -926 | LED_ACC21 | 数据 | Q21037 | R31073 | R31074 |
| 5 | -1048 | LED_RQ_NEG_N | 数据 | Q21038 | R31075 | R1 |
| 6 | -1170 | LED_OX_LAST_LO_N | 数据 | Q21040 | R31077 | R31078 |
| 7 | -1292 | LED_OY_LAST_LO_N | 数据 | Q21041 | R31079 | R31080 |
| — | — | **跨组距 192** | — | — | — | — |
| 8 | -1484 | LED_OX_PE_N | 控制 | Q21044 | R31085 | R31086 |
| 9 | -1606 | LED_OY_PE_N | 控制 | Q21046 | R31089 | R31090 |
| 10 | -1728 | LED_OX_EN | 控制 | Q21043 | R31083 | R31084 |
| 11 | -1850 | LED_OY_EN | 控制 | Q21045 | R31087 | R31088 |
| 12 | -1972 | LED_REQ_BUSY | 控制 | Q21042 | R31081 | R31082 |
| 13 | -2094 | LED_CNT_RESET_N | 控制 | Q21053 | R31103 | R31104 |
| 14 | -2216 | LED_MEM_STAT_NOE | 控制 | Q21039 | R31076 | R2 |
| 15 | -2338 | LED_MEM_NCE_W | 控制 | Q21052 | R31101 | R31102 |
| 16 | -2460 | LED_MEM_NCE_Q | 控制 | Q21051 | R31099 | R31100 |
| 17 | -2582 | LED_MEM_NCE_OUT | 控制 | Q21050 | R31097 | R31098 |
| 18 | -2704 | LED_MEM_NCE_MC | 控制 | Q21049 | R31095 | R31096 |
| 19 | -2826 | LED_MEM_NCE_IN | 控制 | Q21048 | R31093 | R31094 |
| 20 | -2948 | LED_MEM_NCE_B | 控制 | Q21047 | R31091 | R31092 |
| — | — | **跨组距 192** | — | — | — | — |
| 21 | -3140 | LEDP1 | 电源 | —（RP1@3535,rot90） | — | — |

- **Q/R/RP 严格按网表 net 连通配对**：LED pin1 net → 同 y Q 的 pin3；LED pin2 net → 同 y +VLED 电阻 R 的 pin2；Q 的 pin1 net → 同 y 信号电阻 R 的 pin1；LEDP1 的 GND/+5V → RP1。20 Q、40 R 各用一次，无遗漏无重复（脚本断言 `Q used=20/20, R used=40/40, leftover=[]`）。
- RP1 置于 **x=3535（远离 LED 列 x=3845 超过 300 mil）**，避免 B09-4 教训（RP 的 SMD +5V 与 LEDP 的 TH GND 焊盘 Clearance=0）。

---

## 4. U 列分配（阶段 A，13 片 / 5 列）

13 片 U 全部正面 layer=1、rot=90；本体长度逐片从 footprint `L##.#-W##.#` 解析（×1000/25.4），未套表。列内按排针理想 y 从上到下排序；J 连接数高的芯片靠左列，强连接相邻。

| 列 | x (mil) | 片数 | 芯片（上→下） | y 坐标 (mil) | 列内本体间隙 (mil) |
|---:|---:|---:|---|---|---|
| C1 | 390.0 | 3 | U8145 ↓ U8004 ↓ U8006 | -560.00 / -1442.48 / -2423.45 | 22.24 / 16.40 |
| C2 | 790.0 | 3 | U8003 ↓ U8005 ↓ U8021 | -560.00 / -1338.94 / -2116.63 | 19.10 / 8.00 |
| C3 | 1190.0 | 3 | U8028 ↓ U8022 ↓ U8025 | -560.00 / -1347.53 / -2135.06 | 8.00 / 8.00 |
| C4 | 1590.0 | 3 | U8037 ↓ U8024 ↓ U8045 | -560.00 / -1347.53 / -2135.06 | 8.00 / 8.00 |
| C5 | 1990.0 | 1 | U15005 | -560.00 | — |

- 列距统一 **400 mil**（390/790/1190/1590/1990），按焊盘半宽逐列核对：J 最右焊盘 x=176.5 → C1 最左焊盘 x≥190（间隙 23.56 mil）；相邻列最坏 facing-row 焊盘水平净距约 13.4 mil；C5 最右焊盘 x≈2187，距背面 SMD 带 x≥3456 有充足隔离。
- 高 J 连接数芯片靠左：U8145（11 网络，MEM_NCE 组）置于 C1 顶部；U8028/U8037（各 8 网络，T1/W1 组）置于 C3/C4 顶部；同组强连接相邻。
- 同列相邻本体间隙实测 8.00~22.24 mil（PDIP-20 因焊盘外沿更大取 16~22 mil），全部 >0，本体零重叠。

---

## 5. 固定对象未动核对（board.json vs sim_dump.json 逐项）

| 类别 | 数量 | x/y/rot/layer/pins 差异项 |
|---|---:|---:|
| 板框 outline polygon（layer 11） | 1 | **0**（数组完全一致：`['R',0,0,3937.0079,3228.3465,0,0]`） |
| 排针 J20506（x=95,y=-1620,rot=90,64pin） | 1 | **0**（x/y/rot/layer 及全部 64 焊盘坐标/net 完全一致） |

- 板框 polygon 与 J 均未列入 layout.json（保持原坐标）；`verify_led_layout.py` 固定对象检查 = OK。
- 结论：**固定对象（板框 polygon、排针 J）零变动**。
- 其余 95 个为本次授权的重排对象，全部在 layout.json 中（13U + 21LED + 20Q + 40R + 1RP）。

---

## 6. 指标对比（原板 → 新布局，均越小越好）

| 指标 | 原板（board.json） | 新布局（sim_dump.json） | 变化 |
|---|---:|---:|---|
| 排针 y 偏差总和 | 15307 | 4881 | **−10426（约 −68.1%）** |
| 排针 y 偏差平均 | 1177 mil | 375 mil | **−802 mil（约 −68.1%）** |
| 总网络布线跨度 | 671134 | 202777 | **−468357（约 −69.8%）** |

- 原值基线用同一工具跑原始 `B06-6_CONV2_board.json`，新值跑 `sim_dump.json`；两工具为纯报告工具（退出码恒 0），数值前后对比由主代理裁决。
- 两项指标均显著改善。

---

## 7. 交付物与验证链执行记录

| 文件 | 说明 |
|---|---|
| `layout.json` | 完整 95 条：U13 + LED21 + Q20 + R40 + RP1（x/y/rot/layer）；板框/J 不列入 |
| `sim_dump.json` | board.json + layout.json 合成的完整可仿真 dump（96 器件 / 462 焊盘） |
| `report.md` | 本报告 |
| `preview.svg` | 完整布局预览（U 按 5 列着色、LED 正面、Q/R/RP 背面、排针 J、板框） |

执行命令（均 `python -I`，全程离线）：
1. `mkdir -p tools/B06_batch/plans/B06-6_CONV2/`
2. 写完整 `layout.json`（95 条）
3. `python -I tools/layout_tools/make_layout_dump.py .../B06-6_CONV2_board.json .../layout.json .../sim_dump.json` → rc=0
4. `python -I tools/layout_tools/verify_led_layout.py .../sim_dump.json .../B06-6_CONV2_board.json` → **rc=0 PASS**
5. `python -I tools/layout_tools/strict_check_all.py .../sim_dump.json` → **rc=0 PASS**
6. `python -I tools/B06_batch/plans/B06-6_CONV2/_metrics.py .../B06-6_CONV2_board.json .../sim_dump.json` → **rc=0，同层 U-U 最小 gap=12.00 mil ≥10 mil**
7. `python -I tools/layout_tools/pin_deviation.py` / `wire_span.py` 新值 vs 原始 board.json → 见第 6 节
8. `python -I tools/B06_batch/plans/B06-6_CONV2/_gen_preview.py .../sim_dump.json .../preview.svg` → rc=0

**结论**：U 分 5 列本体零重叠、同层 U-U 最小焊盘净距独立复核 **12.00 mil ≥10 mil**；LED 21 个单列 x=3845.5、分组顺序与节距 122/跨组 192 正确；Q/R/RP 按网表配对背面布置且 RP 远离 LED 列；板框与排针零变动；两个硬判据 verify_led_layout 与 strict_check_all 均 rc=0 PASS，四项严格检查全部为 0。全部如实汇报，未伪造。未碰 EDA。
