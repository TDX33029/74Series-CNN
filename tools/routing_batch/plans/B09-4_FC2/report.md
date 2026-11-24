# B09-4_FC2 信号网离线布线规划报告

- 工程目录：`D:\Document\tempPrj\74Series-CNN`
- 板名：B09-4_FC2（uuid 357e1e067f4cd1fb）
- 阶段：第 3 步纯离线规划（未访问 localhost / 任何 EDA 端口；未运行任何连接编辑器的 easyeda 子命令；未运行 autoroute / route-short / plan-apply；未 kill/启动 lceda-pro）
- 基线：431 信号未连接点 / 173 信号网（来源于 `tools/routing_batch/data/board_index.json` 中本板 `signal_nets` / `signal_unconnected`）；DRC 基线 Clearance=0，Connection Error=626
- 策略：按经验采用 `--rounds 0`（不做 rip-up 轮次）+ 难网优先顺序，单网在 1,500,000 states 预算内求解，超时/不可达即标记跳过，不死磕

## 1. 目标网清单

目标网 173 个，完整清单见 `needs.json`：直接取自 board_index 的 `B09-4_FC2.signal_nets`，按网名去重；173 个网全部存在于本板 dump 的焊盘网表中（无缺失），无 GND/+5V/+VLED 混入。

排序方式：按「难网优先」——每网按其焊盘跨度 × (1 + 0.3×(焊盘数−1)) 降序排列（跨度取焊盘坐标 x/y 展幅较大者），即长距离、多端点的网先布，短线内部网（`$2N*`）最后布。首网为 `CLK`，末网为 `$2N2378`。

按名称分组统计：

| 分组 | 网数 |
|---|---|
| `$2N*`（内部网） | 60 |
| `/B09_S09_FC2/*`（FC 控制/状态/存储/求和网） | 84 |
| `/B09_S17_FC2/FC_RQ_BUSY1` | 1 |
| `CLK` / `RESET_N` | 2 |
| `FC2_*`（ACC/BUSY/BYTE/MEM/REQ/START 等） | 20 |
| `MEM_*`（ACK/BUSY/DONE/NCE/NOE/NWE） | 6 |
| **合计** | **173** |

## 2. 布线来源与方法

- 主规划（唯一布线来源）：
  ```
  python -I tools/routing_batch/route_targeted.py \
    --board tools/routing_batch/data/B09-4_FC2.json \
    --needs tools/routing_batch/plans/B09-4_FC2/needs.json \
    --out  tools/routing_batch/plans/B09-4_FC2/plan.json \
    --rounds 0 --max-states 1500000
  ```
- 本板 dump 的 `copper.lines / copper.vias` 均为 0（完整快照中无已布铜），因此 `build_seed` 未产生保护障碍、protected nets=0；173 个目标网全部从零起布，已布通网的铜依次成为后续网的障碍（脚本内建机制）。
- 算法：离线 5 mil 网格 A*（6 层 [1,2,15,16,17,18]，H/V/45° 走线 + 过孔换层），纯坐标计算，无任何 EDA 自动布线或 GUI 操作。
- 执行结果：pass1 耗时 1272.9 s，routed=140 / failed=33。按用户经验建议直接使用 `--rounds 0`，未进入 rip-up 轮（大板多轮 rip-up 常净损失且耗时过长）。
- 未使用 `easyeda pcb route solve` / `route check`：33 个失败网均为多层拥塞导致的 `unreachable`，超出该命令「单层零过孔端点对」的适用范围，强行使用无意义且不允许触碰 EDA。
- 每一目标网的布线来源均为上述离线 route_targeted；无补布、无外部生成路径。

## 3. 最终指标（plan.json）

| 指标 | 值 |
|---|---|
| 目标网数 | 173 |
| 成功布通网数 | **140**（80.9%） |
| 失败/留待用户处理网数 | **33**（19.1%） |
| 走线段数 | 3,219 |
| 过孔数 | 443 |
| 走线总长 | 427,928.1 mil ≈ 10,869.4 mm |
| H/V 段 | 1,670 |
| 45° 段 | 1,549 |
| 非标准角度段 | **0** |
| H/V/45° 合规率 | **100.0%** |
| 使用层分布（plan Layer 0..5） | 0:901, 1:918, 2:329, 3:313, 4:370, 5:388 |

## 4. 失败网清单（全部标记「留待用户处理」）

失败原因均为离线 6 层 A* 在 1,500,000 states 预算内回报 `unreachable`——目标焊盘周围被已布信号铜/焊盘间距围死；按铁律 13 与单网超时策略，不死磕、不制造混乱走线或引入 Clearance 违规，故跳过并留待用户在 EDA 中手动处理。

1. `FC2_MEM_WE`
2. `/B09_S09_FC2/FC_ADD_SEL0`
3. `/B09_S09_FC2/FC_LANE_PE_N`
4. `/B09_S09_FC2/FC_ST4`
5. `/B09_S09_FC2/FC_LANE1`
6. `/B09_S09_FC2/FC_LANE0`
7. `FC2_MEM_NCE_IN`
8. `MEM_NOE`
9. `/B09_S09_FC2/FC_NEURON_LAST`
10. `/B09_S09_FC2/FC_NEU_STB`
11. `/B09_S09_FC2/FC_NOT_INDEX_LAST`
12. `/B09_S09_FC2/FC_LOOP_CLR_N`
13. `/B09_S09_FC2/FC_LANE_LAST`
14. `/B09_S09_FC2/FC_ACC_N`
15. `/B09_S09_FC2/FC_ST10`
16. `/B09_S09_FC2/FC_MC1_6`
17. `/B09_S09_FC2/FC_MC1_7`
18. `/B09_S09_FC2/FC_MC1_2`
19. `/B09_S09_FC2/FC_MC1_1`
20. `/B09_S09_FC2/FC_MC1_0`
21. `FC2_BUSY`
22. `/B09_S09_FC2/FC_MC2_2`
23. `/B09_S09_FC2/FC_MC2_1`
24. `/B09_S09_FC2/FC_MC1_4`
25. `$2N2441`
26. `$2N2513`
27. `$2N2499`
28. `$2N2457`
29. `$2N2450`
30. `$2N2443`
31. `$2N2404`
32. `/B09_S09_FC2/FC_LAST_NEURON`
33. `$2N2445`

失败网特征：以 `/B09_S09_FC2/FC_MC1_*` / `FC_MC2_*`（8–9 组密集短网）及 `FC_LANE*` / `FC_ST*` / `FC_NEU*` 等控制/状态网为主，另有 7 个 `$2N*` 内部网；这些网所在区域在先布网完成后通道被占满，A* 找不到合法路径。同族历史板 B09-1/B09-2 亦有同类网失败记录，属已知拥塞模式。

## 5. 电源网处理

- 未生成 `power_plan.json`。GND / +5V / +VLED 未布任何铜、未铺铜、未打 via-stitch、未建 plane，全部留待用户在 EDA 中手动处理（PLANNER_PLAYBOOK 铁律 3 / PCB_BATCH_PROCESS 铁律 11）。
- 本板 `signal_nets` 不含 `LEDPWR_A` 等电源别名，全部 173 目标网均按信号网处理。

## 6. 自检与异常

- `plan.json` 自检通过：顶层为 JSON 数组（140 项）；每项含 `net` / `width=10` / `lines` / `vias` / `failed=false`；Layer 均在 0..5；所有线段端点与过孔坐标均落在本板 `outline.bbox`（minX=-5, minY=-3233.3465, maxX=3942.0079, maxY=5）内；无 GND/+5V/+VLED；无 needs.json 之外的网；无重复网；0 段非标准角度；0 项格式错误。
- 固定对象零变动：本规划只产出走线坐标，未修改任何排针 J、板框（layer 11）、LED/Q/R/RP 的几何或层。
- 板框为 AABB 近似（dump 的 `partial` 字段注明），边缘距离校验为近似值；所有走线离边界仍留有余量。
- 异常记录：基线 dump 中无任何已布铜（copper lines/vias=0），与「route_targeted 把已布通网设为保护障碍」的常规情形不同，本次实际为从零起布；`--rounds 0` 下无 rip-up 回滚动作；33 个失败网按单网预算与铁律 13 直接标记跳过，未做补布（大板多轮尝试经验上净损失）。

## 7. 产物

- `tools/routing_batch/plans/B09-4_FC2/plan.json`（140 网，必需产物）
- `tools/routing_batch/plans/B09-4_FC2/report.md`（本文件）
- `tools/routing_batch/plans/B09-4_FC2/needs.json`（173 目标网，难网优先排序）
- 过程证据：`_route_full.log`（主命令完整输出）
