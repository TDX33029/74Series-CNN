# B06-2_CONV2 完整阶段 A+B 离线布局规划报告

- 板名：B06-2_CONV2，uuid=`b4821cc3c9ac1c41`
- 规划目录：`tools/B06_batch/plans/B06-2_CONV2/`
- 几何/网络唯一依据：`tools/B06_batch/data/B06-2_CONV2_board.json`（阶段1 实测导出，718 焊盘 / 108 器件）、同目录 `B06-2_CONV2_netlist/`（`.net` 网表）+ 板内各器件引脚 net
- 坐标系：y 向下为负；板框实测 `['R',0,0,3937.0079,3228.3465,0,0]` → x[0,3937] y[-3228,0]
- 本板：**25 U + 21 LED（20 信号 LED + LEDP1）+ 20 Q + 40 R + 1 RP + 1 J**
- **全程纯离线**：未访问 localhost:49620；未运行任何 `eda_*` / `bridge` / `export` / `apply` / `drc` 工具；未 kill/启动 lceda-pro。所有命令均 `python -I`。
- 固定对象只有板框 polygon 与排针 J20502，二者绝对未动、且**未列入 layout.json**。

---

## 1. 硬判据校验 PASS 原文（退出码 0）

### 1.1 `verify_led_layout.py`（LED/Q/R/RP 布局规范）—— rc=0 PASS

命令：
`python -I tools/layout_tools/verify_led_layout.py tools/B06_batch/plans/B06-2_CONV2/sim_dump.json tools/B06_batch/data/B06-2_CONV2_board.json`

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

命令：
`python -I tools/layout_tools/strict_check_all.py tools/B06_batch/plans/B06-2_CONV2/sim_dump.json`

```
[同层间隙] gap<6.0mil(参考线,规划宜>=10mil): 0 对
[越界] y符号-1 x[0,3937] y[-3228,0]: 0 处 (J豁免)
[本体] 同层重叠>4mil^2: 0 对
[异层TH-SMD] xy外沿间隙<25.0mil: 0 对, 真实重叠(gap<0): 0 对 (仅真实重叠判FAIL;接近项gap>=0仅供参考,原板可能存在且DRC=0)
结论: PASS — 全部合规(y符号-1)
```

> 异层 TH-SMD 接近项 0 对，余量优于 B08-3 样板（样板为 24 对接近项、最小 15.2 mil）；本板 U 列与背面 Q/R 带完全分离。

### 1.3 附加复核

- `check_all_overlap.py`（全器件逐焊盘仿真）—— rc=0 PASS：器件 108，器件两两重合 0 处、焊盘越界 0 处。
- `scratch_b083_offline/check_uu_gap.py`（同层 U-U 焊盘净距独立核对）—— rc=0，见第 2 节。

---

## 2. 同层 U-U 最小焊盘净距（≥10 mil）

独立脚本从 `sim_dump.json` 直接读取 25 片 U 的**实测焊盘坐标**（`make_layout_dump.py` 已按 rot 0→90 的变化正确旋转焊盘，见该脚本 `-delta` 修正说明），遍历全部同层（layer1）不同 net 的 U-U 焊盘对，按 `gap = 中心距 − r1 − r2`（r = max(pad[1],pad[2])/2）计算：

```
U-U 同层不同net焊盘对总数: 103614
最小净距 = 11.2700 mil  (U8078 <-> U8080)
最差 10 对: 均为 U8078<->U8080（PDIP-28 相邻列 C3/C4 的 82.24 mil 内排焊盘列，边缘净距 82.24−71=11.27 mil）
```

**同层 U-U 最小焊盘 gap = 11.27 mil ≥ 10 mil，rc=0。**

针对 `CLEARANCE_FIX_GUIDE.md` 与 B06-5 教训（真 DRC 在 7.6~9 mil 曾报 TH Pad to TH Pad Clearance），本方案：
- 两片 PDIP-28 列 C3(x=1326)/C4(x=1858) 列距 532 mil：本体半宽和 531.5 mil（本体零重叠仅余 0.5 mil），内排焊盘中心错开 82.24 mil → 净距 11.27 mil，且不依赖 y 错开（对角距离只会更大）。
- 其余相邻列按「跨列内排焊盘中心错开量」逐列核对，均 ≥ 10 mil；C7→C8 原 374 mil 时最小 11.06 mil，已把 C8 右移到 3540 mil（列距 398 mil）提升至净距约 35 mil，使全局最小由 11.06 提升为 11.27 mil。
- 全程保持所有 U 的 **rot=90 无二次变更**（板原值 rot=0 → 目标 rot=90 为规范要求的唯一旋转；`make_layout_dump.py` 已按 `-delta` 正确旋转），规避 B06-3 v3 因 rot=0 横置导致的离线漏检风险。

---

## 3. LED 分组（阶段 B，从上 y 大 → 下 y 小）

21 个 LED 全部正面 layer=1、rot=0、单列 **x=3845.5**；组内节距 **122 mil**、跨组距 **192 mil**（节距分布 122×18 + 192×2，与 21LED 模板完全一致）。从上往下 **数据 9 → 控制 11 → 电源 1（LEDP1）**，分组按名称语义（数据含 DATA/PSUM/ACC，控制含 LAT/LOAD/LD/CLK/STAT/FLAG/EN），参考同构已完成板 B06-3 / B08-3 样板。

Q/R/RP 严格按网表连通配对：LED pin1 net → 同 y Q 的 pin3；Q pin1(基极) net → 同 y 信号 R 的 pin1；LED pin2 net → 同 y +VLED 电阻 pin2；LEDP1 → RP1。20 Q、40 R 各用一次，无遗漏、无重复。

| # | y (mil) | LED | 分组 | 同 y 背面 Q (x=3535) | 同 y R信号 (x=3467) | 同 y R_VLED (x=3603) |
|---:|---:|---|---|---|---|---|
| 1 | -560 | LED_DATA0 | 数据 | Q21042 | R31079 | R31078 |
| 2 | -682 | LED_DATA5 | 数据 | Q21043 | R31081 | R31080 |
| 3 | -804 | LED_DATA6 | 数据 | Q21044 | R31083 | R31082 |
| 4 | -926 | LED_PSUM0 | 数据 | Q21035 | R31065 | R31064 |
| 5 | -1048 | LED_PSUM1 | 数据 | Q21036 | R31067 | R31066 |
| 6 | -1170 | LED_PSUM2 | 数据 | Q21037 | R31069 | R31068 |
| 7 | -1292 | LED_PSUM3 | 数据 | Q21038 | R31071 | R31070 |
| 8 | -1414 | LED_PSUM_C0 | 数据 | Q21040 | R31075 | R31074 |
| 9 | -1536 | LED_ACC31 | 数据 | Q21025 | R31050 | R31049 |
| — | — | **跨组距 192** | — | — | — | — |
| 10 | -1728 | LED_A_LAT0 | 控制 | Q21027 | R2 | R31052 |
| 11 | -1850 | LED_A_LAT1 | 控制 | Q21028 | R3 | R31053 |
| 12 | -1972 | LED_A_LAT2 | 控制 | Q21029 | R4 | R31054 |
| 13 | -2094 | LED_A_LAT3 | 控制 | Q21030 | R5 | R31055 |
| 14 | -2216 | LED_A_LOAD | 控制 | Q21032 | R31059 | R31058 |
| 15 | -2338 | LED_B_LOAD | 控制 | Q21033 | R31061 | R31060 |
| 16 | -2460 | LED_ACC_LD | 控制 | Q21041 | R31077 | R31076 |
| 17 | -2582 | LED_CLK | 控制 | Q21039 | R31073 | R31072 |
| 18 | -2704 | LED_MEM_STAT_DONE | 控制 | Q21026 | R1 | R31051 |
| 19 | -2826 | LED_SAT_FLAG | 控制 | Q21031 | R31057 | R31056 |
| 20 | -2948 | LED_SHIFT_EN | 控制 | Q21034 | R31063 | R31062 |
| — | — | **跨组距 192** | — | — | — | — |
| 21 | -3140 | LEDP1 | 电源 | —（RP1 @ x=3535, y=-3140） | — | — |

- Q / R / RP 全部背面 layer=2、rot=90。
- **RP1 位于 x=3535**，距 LED 列 x=3845.5 为 **310.5 mil ≥ 300 mil**，满足 B09-4 教训（不可放 x=3700+，否则 RP 与 LEDP 焊盘 Clearance=0）。

---

## 4. U 列分配（阶段 A，25 片 / 8 列）

25 片 U 全部正面 layer=1、rot=90；本体长度逐片从 footprint `L##.#-W##.#` 解析（×1000/25.4），未套表。列内按排针理想 y / 信号流排序，J 连接数高的芯片靠左列（C1/C2 各 3 片 PDIP-20 含 11 个 J 网络；U8080/U8081 含 18 个 J 网络置于 C3）。

| 列 | x (mil) | 片数 | 芯片（上→下） | 列内本体间隙 (mil) |
|---:|---:|---:|---|---|
| C1 | 380 | 3 | U8052 ↓ U8053 ↓ U8054 | 10 / 10 |
| C2 | 778 | 3 | U8060 ↓ U8061 ↓ U8055 | 10 / 10 |
| C3 | 1326 | 2 | U8080 ↓ U8081（PDIP-28 强连接对） | 10 |
| C4 | 1858 | 2 | U8078 ↓ U8079（PDIP-28） | 10 |
| C5 | 2394 | 4 | U8062 ↓ U8063 ↓ U8064 ↓ U8065 | 8 / 8 / 8 |
| C6 | 2768 | 4 | U8056 ↓ U8057 ↓ U8058 ↓ U8059 | 8 / 8 / 8 |
| C7 | 3142 | 4 | U8087 ↓ U8088 ↓ U8089 ↓ U8094 | 8 / 8 / 8 |
| C8 | 3540 | 3 | U8086 ↓ U8099 ↓ U8186 | 10 / 10 |

- 列内相邻本体间隙：3 片列 10 mil、满员 4 片列 8 mil，**0 紧贴**；本体零重叠（`strict_check_all` 本体判据 0 对）。
- U 列 x：380 / 778 / 1326 / 1858 / 2394 / 2768 / 3142 / 3540（列不必等距，逐列核对焊盘内排错开量与本体半宽和，两侧均 >10 mil）。
- 25 片 U 中 PDIP-28×4、PDIP-20×6、DIP-16(20.4)×9、DIP-16(19.8)×5、DIP-14×1，全部单 rot=90。

---

## 5. 固定对象未动核对（board.json vs sim_dump.json 逐项）

| 类别 | 数量 | x/y/rot/layer/pins 差异项 |
|---|---:|---:|
| 板框 outline polygon（layer 11） | 1 | **0**（数组完全一致：`['R',0,0,3937.0079,3228.3465,0,0]`） |
| 排针 J20502（x=95,y=-1620,rot=90,64pin） | 1 | **0**（x/y/rot/layer/fp/bbox 及全部 64 焊盘坐标/net 完全一致） |

- 板框与 J 均未列入 layout.json（保持原坐标）；`verify_led_layout.py` 固定对象检查 = OK。
- 结论：**固定对象（板框 polygon、排针 J）零变动**。
- 其余 U/LED/Q/R/RP 共 107 个均为本次授权的重排对象，全部在 layout.json 中（25U + 21LED + 20Q + 40R + 1RP）。

---

## 6. 指标对比（原板 → 新布局，均越小越好）

| 指标 | 原板（board.json） | 新布局（sim_dump.json） | 变化 |
|---|---:|---:|---|
| 排针 y 偏差总和 | 35606 | 22494 | **−13112（约 −36.8%）** |
| 排针 y 偏差平均 | 1618 mil | 1022 mil | **−596 mil（约 −36.8%）** |
| 总网络布线跨度 | 707334 | 543260 | **−164074（约 −23.2%）** |

- 原值用同一工具跑原始 `B06-2_CONV2_board.json`，新值跑 `sim_dump.json`；两工具为纯报告工具（退出码恒 0），数值前后对比供主代理裁决。
- 两项指标均改善；最大偏差芯片由 U8058/U8056(2816 mil) 降至 U8059(2261 mil)。

---

## 7. 交付物与验证链执行记录

| 文件 | 说明 |
|---|---|
| `layout.json` | 完整 107 条：U25 + LED21 + Q20 + R40 + RP1（x/y/rot/layer）；板框/J 不列入 |
| `sim_dump.json` | board.json + layout.json 合成的完整可仿真 dump（108 器件 / 718 焊盘） |
| `report.md` | 本报告 |
| `preview.svg` | 完整布局预览（U 按 8 列着色、LED 正面、Q/R/RP 背面、排针 J、板框） |

执行命令（均 `python -I`，全程离线，未碰 EDA）：
1. `mkdir -p tools/B06_batch/plans/B06-2_CONV2/`
2. 写完整 `layout.json`
3. `python -I tools/layout_tools/make_layout_dump.py tools/B06_batch/data/B06-2_CONV2_board.json tools/B06_batch/plans/B06-2_CONV2/layout.json tools/B06_batch/plans/B06-2_CONV2/sim_dump.json` → rc=0
4. `python -I tools/layout_tools/verify_led_layout.py .../sim_dump.json .../B06-2_CONV2_board.json` → **rc=0 PASS**
5. `python -I tools/layout_tools/strict_check_all.py .../sim_dump.json` → **rc=0 PASS**
6. `python -I scratch_b083_offline/check_uu_gap.py .../sim_dump.json` → **rc=0，同层 U-U 最小 gap=11.27 mil ≥10 mil**
7. `python -I tools/layout_tools/check_all_overlap.py .../sim_dump.json` → rc=0 PASS（附加全器件仿真）
8. `pin_deviation.py` / `wire_span.py` 新值 vs 原始 board.json → 见第 6 节
9. `python -I scratch_b062_offline/gen_preview.py` → `preview.svg`

**结论**：U 分 8 列本体零重叠、跨列焊盘净距充足，独立核对同层 U-U 最小焊盘 gap **11.27 mil ≥ 10 mil**；LED 21 个单列分组顺序正确（数据 9 → 控制 11 → 电源 1，节距 122/跨组 192）、LEDP1 在最下、RP1 远离 LED 列 310.5 mil；Q/R/RP 按网表配对背面布置（20Q/40R 各用一次）；板框与排针零变动；两个硬判据 `verify_led_layout` 与 `strict_check_all` 均 rc=0 PASS。全部如实汇报，未伪造。

**风险提示（如实）**：本报告为**离线**校验结果，`strict_check_all` 的 6 mil 参考线与圆近似可能漏检真 DRC 的边界 case（B06-5 曾在 7.6~9 mil 失败）。本方案同层 U-U 最小 11.27 mil 已留余量（优于样板 B08-3 的 11.23 mil），但**离线 PASS ≠ 真 DRC PASS**；真 DRC 为阶段3唯一最终判据，本阶段未做也不得据离线 PASS 断言真 DRC 必然通过。
