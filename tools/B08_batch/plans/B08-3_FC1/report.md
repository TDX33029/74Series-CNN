# B08-3_FC1 完整阶段 A+B 离线布局规划报告（重做版）

- 板名：B08-3_FC1，uuid=`02934d45a8fe13ce`
- 规划目录：`tools/B08_batch/plans/B08-3_FC1/`
- 几何唯一依据：`tools/B08_batch/data/B08-3_FC1_board.json`（阶段 1 重新导出实测数据包）+ 同目录 `B08-3_FC1_netlist/`
- 坐标系：y 向下为负；板框实测 `['R',0,0,3937.0079,3228.3465,0,0]` → x[0,3937] y[-3228,0]
- 本板：**24 U + 21 LED**（20 LED + LEDP1）+ 20 Q + 40 R + 1 RP + 1 J
- **全程离线**：未访问 localhost:49620；未运行 bridge_run.py / 任何 eda_*.py / export_board.py / apply_xy.py / eda_drc.py；未 kill/启动 lceda-pro
- 旧版 `layout.json` 已备份为 `layout_v1_failed.json`

---

## 0. 重做原因与核心调整

v1 应用后真 DRC Clearance=8，全部为同层 TH Pad to TH Pad，7 对跨列焊盘间隙仅 6.08~7.85 mil（U9039↔U9071 6.08、U9066↔U9079 6.11、U9047↔U9066 6.36、U9048↔U9066 6.69、U9043↔U9064 6.96、U9066↔U9073 7.33、U9038↔U9063 7.85），已回滚。

根因：v1 列间距约 380~393 mil，PDIP-28 焊盘半宽 342.45 mil，两列焊盘横向接近重叠，靠 y 错开勉强合规；且部分 y 错开量不足（对角线距离不够）。

**本次核心调整**：按 `CLEARANCE_FIX_GUIDE.md` 把列整体左右平移并重排，**列不必等距**。列间距统一选到「跨列焊盘水平净距天然 ≥10 mil」的区间，而非依赖 y 错开：

| 相邻列 | 新列距 (mil) | 类型 | 跨列焊盘水平净距 (mil) |
|---|---:|---|---:|
| C1→C2 | 398 | PDIP-20 ↔ PDIP-20 | ≈13.5 |
| C2→C3 | 548 | PDIP-20 ↔ PDIP-28 | ≈13.3 |
| C3→C4 | 532 | PDIP-28 ↔ PDIP-28 | 11.23 |
| C4→C5 | 536 | PDIP-28 ↔ DIP-16 | ≈12.1 |
| C5→C6 | 374 | DIP-16 ↔ DIP-16 | ≈16.2 |
| C6→C7 | 374 | DIP-16 ↔ DIP-16 | ≈21.4 |
| C7→C8 | 374 | DIP-16 ↔ DIP-16 | ≈16.2 |

两片 PDIP-28 列（C3/C4）相邻并以 532 mil 间隔布置（本体半宽和 531.4 mil，焊盘中心距 614 mil，|d|=82 mil → 净距 11.23 mil）；其余列距放大到焊盘水平净距充足区间，本体零重叠。平移前已逐列核对两侧邻列余量，两边均 >10 mil。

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
[异层TH-SMD] xy外沿间隙<25.0mil: 24 对, 真实重叠(gap<0): 0 对 (仅真实重叠判FAIL;接近项gap>=0仅供参考,原板可能存在且DRC=0)
   U9049<->R8042 gap=15.2
   U9049<->R8032 gap=15.2
   U9050<->R8038 gap=15.3
   U9050<->R8033 gap=15.3
   U9050<->R8052 gap=16.0
   U9049<->R8040 gap=16.5
   U9050<->R8050 gap=16.6
   U9050<->R8035 gap=18.8
结论: PASS — 全部合规(y符号-1)
```

> 异层 24 对为「接近项」（gap≥0，最小 15.2 mil，比 v1 的 7.3 mil 更宽裕），真实铜箔重叠 0 对，不判 FAIL。

### 1.3 附加复核：`check_all_overlap.py`（全器件逐焊盘仿真）—— rc=0 PASS

```
=== 全器件重合仿真 (覆盖 U/LED/Q/R/J/RP 全部器件, 逐焊盘判断) ===
器件总数: 107

器件两两重合冲突: 0 处 PASS
焊盘越出板框(<11.8mil边距): 0 处 PASS

结论: PASS — 无任何器件重合、无焊盘重合、无越界
```

---

## 2. 同层 U-U 最小焊盘净距（临时脚本独立核对，≥10 mil）

用 `scratch_b083_offline/check_uu_gap.py` 直接从 `sim_dump.json` 读取所有 U 的**实测焊盘坐标**（make_layout_dump 已按 rot 变化旋转焊盘），遍历全部同层（layer1）**不同 net** 的 U-U 焊盘对，按 `gap = 中心距 − r1 − r2`（r = max(pad[1],pad[2])/2）计算：

```
U-U 同层不同net焊盘对总数: 96670
最小净距 = 11.2300 mil  (U9063 <-> U9065)
最差 10 对:
   11.230  U9063    <-> U9065
   ...（共 10 对均为 U9063<->U9065 的不同焊盘组合）
```

**同层 U-U 最小焊盘 gap = 11.23 mil ≥ 10 mil，rc=0**。该对位于相邻 PDIP-28 列 C3/C4（x=1326 / 1858）；v1 的最差 6.09 mil（U9066↔U9079）现已提升至 >10 mil。

---

## 3. LED 分组（阶段 B，从上 y 大 → 下 y 小）

21 个 LED 全部正面 layer=1、rot=0、单列 **x=3845.5**；组内节距 **122 mil**，跨组距 **192 mil**（节距分布 122×18 + 192×2，与 21LED 模板一致）。从上往下 **数据 11 → 控制 9 → 电源 1（LEDP1）**，分组参考 B06-3 / B08-6 样板。

| # | y (mil) | LED | 分组 | 同 y 背面 Q (x=3535,rot90) | 同 y R+VLED (x=3603,rot90) | 同 y R信号 (x=3467,rot90) |
|---:|---:|---|---|---|---|---|
| 1 | -560 | LED_DATA0 | 数据 | Q8015 | R8029 | R8030 |
| 2 | -682 | LED_DATA1 | 数据 | Q8032 | R8058 | R8059 |
| 3 | -804 | LED_DATA2 | 数据 | Q8033 | R8060 | R8061 |
| 4 | -926 | LED_DATA3 | 数据 | Q8034 | R8062 | R8063 |
| 5 | -1048 | LED_DATA5 | 数据 | Q8030 | R8054 | R8055 |
| 6 | -1170 | LED_DATA6 | 数据 | Q8031 | R8056 | R8057 |
| 7 | -1292 | LED_PSUM0 | 数据 | Q8025 | R8044 | R8045 |
| 8 | -1414 | LED_PSUM1 | 数据 | Q8026 | R8046 | R8047 |
| 9 | -1536 | LED_PSUM2 | 数据 | Q8027 | R8048 | R8049 |
| 10 | -1658 | LED_PSUM3 | 数据 | Q8028 | R8050 | R8051 |
| 11 | -1780 | LED_PSUM_C0 | 数据 | Q8029 | R8052 | R8053 |
| — | — | **跨组距 192** | — | — | — | — |
| 12 | -1972 | LED_A_LAT0 | 控制 | Q8018 | R8033 | R1 |
| 13 | -2094 | LED_A_LAT1 | 控制 | Q8019 | R8034 | R2 |
| 14 | -2216 | LED_A_LAT2 | 控制 | Q8020 | R8035 | R3 |
| 15 | -2338 | LED_A_LOAD | 控制 | Q8022 | R8038 | R8039 |
| 16 | -2460 | LED_B_LOAD | 控制 | Q8023 | R8040 | R8041 |
| 17 | -2582 | LED_CLK | 控制 | Q8024 | R8042 | R8043 |
| 18 | -2704 | LED_FC1_REQ_QSTB | 控制 | Q8021 | R8036 | R8037 |
| 19 | -2826 | LED_MEM_STAT_NWE | 控制 | Q8016 | R8031 | R4 |
| 20 | -2948 | LED_SHIFT_EN | 控制 | Q8017 | R8032 | R5 |
| — | — | **跨组距 192** | — | — | — | — |
| 21 | -3140 | LEDP1 | 电源 | — (RP1@3535,rot90) | — | — |

- **Q/R/RP 配对严格按 B08-3 网表 net 连通关系计算**：LED pin1 net → 同 y Q 的 pin3；LED pin2 net → 同 y +VLED 电阻 pin2；Q 的基极 net → 同 y 信号电阻 pin1；LEDP1 的 LEDPWR_A net → RP1。20 Q、40 R 各用一次，无遗漏无重复。

---

## 4. U 列分配（阶段 A，24 片 / 8 列）

24 片 U 全部正面 layer=1、rot=90；本体长度逐片从 footprint `L##.#-W##.#` 解析（×1000/25.4），未套表。列内按排针理想 y 从上到下排序；J 连接数高的芯片靠左列；强连接相邻。

| 列 | x (mil) | 片数 | 芯片（上→下） | 列内本体间隙 (mil) |
|---:|---:|---:|---|---|
| C1 | 380.0 | 3 | U9038 ↓ U9037 ↓ U9046 | 10 / 10 |
| C2 | 778.0 | 3 | U9039 ↓ U9040 ↓ U9045 | 10 / 10 |
| C3 | 1326.0 | 2 | U9065 ↓ U9066 | 10 |
| C4 | 1858.0 | 2 | U9063 ↓ U9064 | 10 |
| C5 | 2394.0 | 4 | U9072 ↓ U9073 ↓ U9079 ↓ U9074 | 8 / 8 / 8 |
| C6 | 2768.0 | 3 | U9041 ↓ U9042 ↓ U9043 | 10 / 10 |
| C7 | 3142.0 | 3 | U9044 ↓ U9048 ↓ U9047 | 10 / 10 |
| C8 | 3516.0 | 4 | U9186 ↓ U9071 ↓ U9050 ↓ U9049 | 8 / 8 / 8 |

- 相邻本体间隙：非满员列 10 mil，满员 4 片列 8 mil，**0 紧贴**；本体零重叠。
- 无排针网络的 U9063/U9064（PDIP-28 强连接对）置于 C4；U9071 置于 C8。
- U 列 x 整体分配：C1=380, C2=778, C3=1326, C4=1858, C5=2394, C6=2768, C7=3142, C8=3516（列不必等距；按焊盘半宽与本体宽度逐列核对，两侧余量均 >10 mil）。

---

## 5. 固定对象未动核对（board.json vs sim_dump.json 逐项）

| 类别 | 数量 | x/y/rot/layer/pins 差异项 |
|---|---:|---:|
| 板框 outline polygon（layer 11） | 1 | **0**（数组完全一致：`['R',0,0,3937.0079,3228.3465,0,0]`） |
| 排针 J20703（x=95,y=-1620,rot=90,64pin） | 1 | **0**（x/y/rot/layer 及全部 64 焊盘坐标/net 完全一致） |

- 板框 polygon 与 J 均未列入 layout.json（保持原坐标）；`verify_led_layout.py` 固定对象检查 = OK。
- 结论：**固定对象（板框 polygon、排针 J）零变动**。
- 其余 U/LED/Q/R/RP 共 106 个为本次授权的重排对象，全部在 layout.json 中（24U + 21LED + 20Q + 40R + 1RP）。

---

## 6. 指标对比（原板 → 新布局，均越小越好）

| 指标 | 原板（board.json） | 新布局（sim_dump.json） | 变化 |
|---|---:|---:|---|
| 排针 y 偏差总和 | 30386 | 12537 | **−17849（约 −58.7%）** |
| 排针 y 偏差平均 | 1447 mil | 597 mil | **−850 mil（约 −58.7%）** |
| 总网络布线跨度 | 682912 | 538894 | **−144018（约 −21.1%）** |

- 原值基线用同一工具跑原始 `B08-3_FC1_board.json`，新值跑 `sim_dump.json`；两工具为纯报告工具（退出码恒 0），数值前后对比由主代理裁决。
- 两项指标均显著改善；最大偏差芯片由 U9044(2932 mil) 降至 U9043(1626 mil)。

---

## 7. 交付物与验证链执行记录

| 文件 | 说明 |
|---|---|
| `layout.json` | 完整 106 条：U24 + LED21 + Q20 + R40 + RP1（x/y/rot/layer）；板框/J 不列入 |
| `layout_v1_failed.json` | v1 失败方案备份 |
| `sim_dump.json` | board.json + layout.json 合成的完整可仿真 dump（107 器件 / 702 焊盘） |
| `report.md` | 本报告 |
| `preview.svg` | 完整布局预览（U 按 8 列着色、LED 正面、Q/R/RP 背面、排针 J、板框） |

执行命令（均 `python -I`，全程离线）：
1. `cp tools/B08_batch/plans/B08-3_FC1/layout.json tools/B08_batch/plans/B08-3_FC1/layout_v1_failed.json`
2. 写完整 `layout.json`
3. `python -I tools/layout_tools/make_layout_dump.py .../B08-3_FC1_board.json .../layout.json .../sim_dump.json` → rc=0
4. `python -I tools/layout_tools/verify_led_layout.py .../sim_dump.json .../B08-3_FC1_board.json` → **rc=0 PASS**
5. `python -I tools/layout_tools/strict_check_all.py .../sim_dump.json` → **rc=0 PASS**
6. `python -I scratch_b083_offline/check_uu_gap.py .../sim_dump.json` → **rc=0，同层 U-U 最小 gap=11.23 mil ≥10 mil**
7. `python -I tools/layout_tools/check_all_overlap.py .../sim_dump.json` → rc=0 PASS（附加全器件仿真）
8. `pin_deviation.py` / `wire_span.py` 新值 vs 原始 board.json → 见第 6 节
9. `gen_preview.py` → `preview.svg`

**结论**：U 分 8 列本体零重叠、跨列焊盘水平净距天然充足，独立核对同层 U-U 最小焊盘 gap **11.23 mil ≥10 mil**（v1 为 6.09 mil）；LED 21 个单列分组顺序正确、节距 122/跨组 192；Q/R/RP 按网表配对背面布置；板框与排针零变动；两个硬判据 verify_led_layout 与 strict_check_all 均 rc=0 PASS。全部如实汇报，未伪造。未碰 EDA。
