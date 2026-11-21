# B07-1_POOL2 完整阶段A+B 离线布局规划报告

- 板名：B07-1_POOL2，uuid=`d16eb9f60c215e55`
- 规划目录：`tools/B07_batch/plans/B07-1_POOL2/`
- 几何唯一依据：`tools/B07_batch/data/B07-1_POOL2_board.json`（阶段1重新导出）
- 样板依据：`tools/B05_batch/plans/B05-1_POOL1/layout.json` + `tools/B05_batch/data/B05-1_POOL1_board.json`（同类 31U / 32LED POOL 板）
- 坐标系：y 向下为负；板框实测 x[0, 3937.0079] y[-3228.3465, 0]（outline polygon）
- **全程离线**：未访问 localhost:49620；未运行 bridge_run.py / 任何 eda_*.py / export_board.py / apply_xy.py / eda_drc.py；未 kill/启动 lceda-pro
- 本板为未预处理板：全部 U/LED/Q/R/RP 原在板外（负 x、rot=0），本次**全部搬入板内并摆正**

---

## 1. 硬判据校验 PASS 原文（退出码 0）

### 1.1 `verify_led_layout.py`（LED/Q/R/RP 布局规范）—— rc=0 PASS

```
LED数=32 x列={3845: 32} 节距分布={165.0: 2, 95.0: 29} y范围[-3162,-77]
  LEDP1在最下 y=-3162 OK
Q: 31个 每非电源LED同y1个=OK; R:62个 每非电源LED同y2个=OK
  RP与LEDP1同y OK
固定对象(板框/J): OK
结论: PASS — LED/Q/R/RP布局全部符合规范
```

### 1.2 `strict_check_all.py`（几何：同层间隙 / 越界 / 本体 / 异层TH-SMD）—— rc=0 PASS

```
[同层间隙] gap<6.0mil(参考线,规划宜>=10mil): 0 对
[越界] y符号-1 x[0,3937] y[-3228,0]: 0 处 (J豁免)
[本体] 同层重叠>4mil^2: 0 对
[异层TH-SMD] xy外沿间隙<25.0mil: 0 对, 真实重叠(gap<0): 0 对 (仅真实重叠判FAIL;接近项gap>=0仅供参考,原板可能存在且DRC=0)
结论: PASS — 全部合规(y符号-1)
```

### 1.3 `check_all_overlap.py`（全器件逐焊盘仿真，附加复核）—— rc=0 PASS

```
=== 全器件重合仿真 (覆盖 U/LED/Q/R/J/RP 全部器件, 逐焊盘判断) ===
器件总数: 158

器件两两重合冲突: 0 处 PASS
焊盘越出板框(<11.8mil边距): 0 处 PASS

结论: PASS — 无任何器件重合、无焊盘重合、无越界
```

### 1.4 `simulate.py`（芯片级辅助，rc=0 PASS，文章见 `sim_report.md`）

```
芯片数: 31 ; 板框(实测) x[0,3937] y[-3228,0]
## 1. 约束矩形(焊盘外沿×本体长)重叠: 0 处重叠 PASS
## 2. 焊盘外沿间隙 <6mil: 0 处 PASS
## 3. 塑料本体(Body)重叠: 0 处 PASS
## 4. 板框越界: 0 处 PASS
## 5. 排针J / LED 避让: 0 处冲突 PASS
## 6. 丝印外框重叠统计: 34 对（仅提示，按铁律6忽略）
## 结论: PASS — 可安全应用到 EDA
```

> simulate.py 按 B05-1 先例只喂 U 坐标（`_sim_layout_u.json`）做芯片级辅助；丝印重叠 34 对为跨列 bbox 假象，用户明确不用管。完整 158 器件预览另由 `preview.svg` 给出。

---

## 2. LED 分组顺序表（从上 y 大 → 下 y 小）

32 个 LED 全部正面 layer=1、rot=0、单列 **x=3845**；组内节距 **95 mil**，跨组距 **165 mil**（与样板 B05-1 顺序一一对应，POOL1→POOL2、P1_START→P2_START）。

| # | y (mil) | LED | 分组 | 同 y 背面 Q (x) | 同 y 背面 R(+VLED) | 同 y 背面 R(信号) |
|---:|---:|---|---|---|---|---|
| 1 | -77 | LED_POOL2_OUT_DATA7 | 数据 | Q20016 (3624) | R30031 | R30032 |
| 2 | -172 | LED_POOL2_OUT_DATA6 | 数据 | Q20015 (3572) | R30029 | R30030 |
| 3 | -267 | LED_POOL2_OUT_DATA4 | 数据 | Q7041 (3624) | R7081 | R7082 |
| 4 | -362 | LED_POOL2_OUT_DATA2 | 数据 | Q7039 (3572) | R7077 | R7078 |
| 5 | -457 | LED_POOL2_OUT_DATA1 | 数据 | Q7038 (3624) | R7075 | R7076 |
| 6 | -552 | LED_POOL2_OUT_ADDR5 | 数据 | Q7032 (3572) | R7063 | R7064 |
| 7 | -647 | LED_POOL2_OUT_ADDR4 | 数据 | Q7031 (3624) | R7061 | R7062 |
| 8 | -742 | LED_POOL2_OUT_ADDR3 | 数据 | Q7030 (3572) | R7059 | R7060 |
| 9 | -837 | LED_POOL2_OUT_ADDR2 | 数据 | Q7029 (3624) | R7057 | R7058 |
| 10 | -932 | LED_POOL2_OUT_ADDR10 | 数据 | Q7027 (3572) | R7053 | R7054 |
| 11 | -1027 | LED_POOL2_OUT_ADDR1 | 数据 | Q7026 (3624) | R7051 | R7052 |
| 12 | -1122 | LED_POOL2_IN_ADDR9 | 数据 | Q7024 (3572) | R7047 | R7048 |
| 13 | -1217 | LED_POOL2_IN_ADDR8 | 数据 | Q7023 (3624) | R7045 | R7046 |
| 14 | -1312 | LED_POOL2_IN_ADDR7 | 数据 | Q7022 (3572) | R7043 | R7044 |
| 15 | -1407 | LED_POOL2_IN_ADDR6 | 数据 | Q7021 (3624) | R7041 | R7042 |
| 16 | -1502 | LED_POOL2_IN_ADDR5 | 数据 | Q7020 (3572) | R7039 | R7040 |
| 17 | -1597 | LED_POOL2_IN_ADDR3 | 数据 | Q7018 (3624) | R7035 | R7036 |
| 18 | -1692 | LED_POOL2_IN_ADDR2 | 数据 | Q7017 (3572) | R7033 | R7034 |
| 19 | -1787 | LED_POOL2_IN_ADDR11 | 数据 | Q7015 (3624) | R7029 | R7030 |
| 20 | -1882 | LED_POOL2_IN_ADDR1 | 数据 | Q7013 (3572) | R7025 | R7026 |
| 21 | -1977 | LED_POOL2_IN_ADDR0 | 数据 | Q7012 (3624) | R7023 | R7024 |
| 22 | -2072 | LED_DATA4 | 数据 | Q7047 (3572) | R7093 | R7094 |
| 23 | -2167 | LED_ADC1 | 数据 | Q20026 (3624) | R30051 | R30052 |
| — | — | **跨组距 165** | — | — | — | — |
| 24 | -2332 | LED_POOL2_MEM_NCE_OUT | 控制 | Q20024 (3572) | R30047 | R30048 |
| 25 | -2427 | LED_POOL2_MEM_NCE_IN | 控制 | Q20023 (3624) | R30045 | R30046 |
| 26 | -2522 | LED_POOL2_BUSY_N | 控制 | Q20021 (3572) | R30041 | R30042 |
| 27 | -2617 | LED_POOL2_BUSY | 控制 | Q20020 (3624) | R30039 | R30040 |
| 28 | -2712 | LED_P2_START | 控制 | Q20019 (3572) | R30037 | R30038 |
| 29 | -2807 | LED_MEM_DONE | 控制 | Q7010 (3624) | R7019 | R7020 |
| 30 | -2902 | LED_MEM_ACK | 控制 | Q7011 (3572) | R7021 | R7022 |
| 31 | -2997 | LED_C1 | 控制 | Q20028 (3624) | R30055 | R30056 |
| — | — | **跨组距 165** | — | — | — | — |
| 32 | -3162 | LEDP1 | 电源 | — (RP1@3572) | — | — |

- 数据指示组 23 个、控制线组 8 个、电源指示 1 个，合计 32。
- 全部非电源 LED：同 y 1 个 Q + 2 个 R（+VLED 电阻 x=3704、信号电阻 x=3492）；Q 两列按排布顺序 x=3624/3572 交替（16/15），避免相邻 Q 焊盘同层重叠。
- **Q/R/RP 配对完全按 B07-1 网表 net 连通关系计算**：31 Q、62 R 各用一次，无遗漏、无重复；Q rot=0、R/RP rot=90（与 B05-1 样板一致）、全部 layer=2（背面）。
- RP1 与 LEDP1 同 y=-3162、x=3572、layer=2。
- 说明：样板 B05-1 顶行 y=-65，其 Q20002 焊盘外沿 y=-7.9 越过板框上沿 11.8mil 禁布边（样板中 Q 为固定件无法修）。本板 Q 为可移动对象，故将 LED/Q/R/RP **整列下移 12 mil**（顶行 -65→-77、LEDP1 -3150→-3162），节距/跨组距/同 y 配对完全不变，越界项清零。

---

## 3. U 列分配（阶段A，31 片 / 8 列）

- 31 片 U 全部正面 layer=1、rot=90。8 条列 x 与样板 B05-1 一致：375 / 770 / 1184.3 / 1592.3 / 1989.3 / 2400 / 2817.8 / 3235.7。
- 本板与样板经核对**结构完全同构**：U 名称 U50xx→U51xx 一一对应（+100），31 片 footprint 组成逐片相同，网络拓扑仅 POOL1→POOL2 / 模块号 B05→B07 之差；故直接复用样板已验证的 8 列坐标（保留其"列内按排针理想 y 排序、连接多的靠左、强连接相邻"优化成果）。
- 本体长度逐片从 footprint `L##.#-W##.#` 解析（×1000/25.4），未套表。

| 列 x (mil) | 片数 | 相邻本体间隙 (mil，上↓下) | 列内顺序（上→下） |
|---:|---:|---|---|
| 375 | 4 | 10.99 / 11.00 / 11.00 | U5130 ↓ U5123 ↓ U5122 ↓ U5119 |
| 770 | 4 | 10.99 / 11.00 / 11.00 | U5140 ↓ U5106 ↓ U5118 ↓ U5135 |
| 1184.3 | 4 | 5.55 / 5.56 / 5.56 | U5134 ↓ U5133 ↓ U5116 ↓ U5131 |
| 1592.3 | 3 | 11.00 / 11.00 | U5105 ↓ U5139 ↓ U5107 |
| 1989.3 | 4 | 13.66 / 13.66 / 13.66 | U5101 ↓ U5102 ↓ U5103 ↓ U5104 |
| 2400 | 4 | 11.00 / 10.99 / 11.00 | U5108 ↓ U5138 ↓ U5137 ↓ U5145 |
| 2817.8 | 4 | 7.54 / 7.53 / 7.54 | U5109 ↓ U5129 ↓ U5142 ↓ U5141 |
| 3235.7 | 4 | 11.01 / 10.99 / 11.01 | U5144 ↓ U5143 ↓ U5136 ↓ U5132 |

- 相邻对共 23 对；**最小 5.55 mil（1184.3 满员列物理极限，落在允许的 4~6mil 区间）、最大 13.66 mil、0 紧贴（≤0.5mil）**。
- U 最大焊盘外沿 x≈3423.5，背面 SMD 带最左 R 列 x=3492，异层净距约 57mil（≥25mil 保守要求），异层 TH-SMD 真实重叠 0 对。

---

## 4. 固定对象未动核对（board.json vs sim_dump.json 逐项）

| 类别 | 数量 | x/y/rot/layer/fp 差异项 |
|---|---:|---:|
| 板框 outline polygon（layer 11） | 1 | **0**（数组完全一致：`['R',0,0,3937.0079,3228.3465,0,0]`） |
| 排针 J20601（x=95,y=-1620,64pin） | 1 | **0** |

- 板框 polygon 与 J 均未列入 layout.json（保持原坐标）；`verify_led_layout.py` 固定对象检查 = OK。
- 结论：**固定对象（板框 polygon、排针 J）零变动**。
- 其余 U/LED/Q/R/RP 共 157 个为用户已授权的重排对象，全部在 layout.json 中。

---

## 5. 交付物与验证链执行记录

| 文件 | 说明 |
|---|---|
| `layout.json` | 完整 157 条：U31 + LED32 + Q31 + R62 + RP1（x/y/rot/layer） |
| `sim_dump.json` | board.json + layout.json 合成的完整可仿真 dump（158 器件 / 833 焊盘） |
| `report.md` | 本报告 |
| `preview.svg` | 完整布局预览（U/LED/Q/R/RP/J + 板框，按层与类型着色） |
| `sim_report.md` / `sim_preview_u.svg` | simulate.py 原始输出（芯片级辅助） |
| `_sim_layout_u.json` | simulate.py 用的 U-only 辅助输入（不属交付主体） |

执行命令（均 `python -I`，全程离线）：
1. `mkdir -p tools/B07_batch/plans/B07-1_POOL2/`
2. 生成完整 `layout.json`（含全部 U+LED+Q/R/RP；板框/J 不列入）
3. `make_layout_dump.py …/B07-1_POOL2_board.json …/layout.json …/sim_dump.json` → rc=0
4. `verify_led_layout.py …/sim_dump.json …/B07-1_POOL2_board.json` → **rc=0 PASS**
5. `strict_check_all.py …/sim_dump.json` → **rc=0 PASS**
6. `simulate.py …/sim_dump.json …/_sim_layout_u.json …/sim_report.md …/sim_preview_u.svg` → rc=0 PASS
7. 固定对象核对：板框 polygon 与 J 逐项 0 变动（另见 `verify_led_layout.py` 固定对象 OK）；附加 `check_all_overlap.py` → rc=0 PASS

**结论**：U 分列本体零重叠、焊盘真实间隙全部合规、相邻本体最小 5.55mil 无紧贴；LED 32 个单列分组顺序正确、节距 95/跨组 165；Q/R/RP 按网表配对背面布置；板框与排针零变动；两个硬判据 verify_led_layout 与 strict_check_all 均 rc=0 PASS。全部如实汇报，未伪造。
