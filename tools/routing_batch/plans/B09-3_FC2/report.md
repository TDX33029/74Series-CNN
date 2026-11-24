# B09-3_FC2 第3步离线布线规划报告

生成日期：2026-11-24。本板为独立离线规划任务；**全程未运行任何 EDA 命令**（未访问 localhost，未运行连接编辑器的 easyeda 子命令，未启停 lceda-pro），未运行 autoroute / route-short。

## 1. 输入与流程

- 板数据：`tools/routing_batch/data/B09-3_FC2.json`（outline.bbox: x=-5..3942.0079, y=-3233.3465..5 mil）
- 目标网：`tools/routing_batch/data/board_index.json` 中本板 `signal_nets`，共 218 个（signal_unconnected=571，排除 GND/+5V/+VLED）。
- `needs.json`：218 个目标网，采用“右侧 LED/Q/R 模块按行聚类优先 → 其余按引脚数/跨度”的顺序（详见 §5 尝试记录）。
- 主命令：`python -I tools/routing_batch/route_targeted.py --board ... --needs ... --out ... --rounds 0 --max-states 1500000`（纯离线，已布通网络作保护障碍；本板 dump 中铜线/过孔均为 0，故 seeded 0，无保护网）。
- 未生成 `power_plan.json`：按铁律 11，GND / +5V / +VLED 全部由用户在 EDA GUI 手动处理，本规划未产生任何电源铜或过孔。

## 2. 结果统计（采用的方案）

| 指标 | 数值 |
|---|---|
| 目标信号网 | 218 |
| 成功布线网 | **140** |
| 失败/留待用户处理网 | **78**（68 unreachable + 10 budget） |
| 走线段数 | 3073 |
| 过孔数 | 383 |
| 走线总长 | 430799.1 mil |
| H/V + 45° 合规率 | **100%**（H/V 1580 段，45° 1493 段，非标准角 0 段） |
| 布线来源 | 全部来自 `route_targeted.py`（5 mil 网格 A*，6 层，H/V/45°+过孔） |
| 耗时 | pass1 1710.7 s；未进入 rip-up 轮（--rounds 0） |

## 3. plan.json 自检

`tools/routing_batch/plans/B09-3_FC2/plan.json` 存在且为 JSON 数组，140 项；逐项校验：字段 `net/width/lines/vias/failed` 齐全，`width=10`、`failed=false`，Layer 均为 0..5，所有线段端点与过孔坐标均落在 outline.bbox 内；不含 GND/+5V/+VLED；不含 needs.json 之外的网。**错误数 0，校验通过。**

## 4. 失败网清单（78 个，全部标记「留待用户处理」）

失败原因：`unreachable` = 在已布铜的 6 层占用网格中起点或终点被封闭，A* 无可行路径；`budget` = 单网搜索达到 1,500,000 状态上限。按铁律 13/手册第 5 条，未死磕、未制造混乱走线或引入 Clearance 违规。

| 网名 | 原因 |
|---|---|
| $4N91 | budget |
| $4N103 | budget |
| $2N2444 | budget |
| $2N2430 | budget |
| /B09_S09_FC2/FC_PSUM13 | budget |
| $2N2381 | budget |
| $2N2388 | budget |
| $2N2395 | budget |
| /B09_S09_FC2/FC_PSUM_C2 | unreachable |
| $2N2416 | budget |
| $2N2368 | budget |
| /B09_S09_FC2/FC_B0_1 | unreachable |
| /B09_S09_FC2/FC_B0_0 | unreachable |
| /B09_S09_FC2/FC_SHIFT_EN | unreachable |
| /B09_S09_FC2/FC_A0_6 | unreachable |
| /B09_S09_FC2/FC_B0_7 | unreachable |
| /B09_S09_FC2/FC_A0_1 | unreachable |
| /B09_S09_FC2/FC_A0_0 | unreachable |
| /B09_S09_FC2/FC_B0_3 | unreachable |
| /B09_S09_FC2/FC_A1_7 | unreachable |
| /B09_S09_FC2/FC_A0_2 | unreachable |
| /B09_S09_FC2/FC_B_LAT3 | unreachable |
| /B09_S09_FC2/FC_A1_D5 | unreachable |
| /B09_S09_FC2/FC_B1_D6 | unreachable |
| /B09_S09_FC2/FC_A1_D4 | unreachable |
| /B09_S09_FC2/FC_B_LAT4 | unreachable |
| /B09_S09_FC2/FC_B0_D4 | unreachable |
| /B09_S09_FC2/FC_B1_D7 | unreachable |
| /B09_S09_FC2/FC_B1_D2 | unreachable |
| /B09_S09_FC2/FC_B0_D6 | unreachable |
| /B09_S09_FC2/FC_P2_3 | unreachable |
| /B09_S09_FC2/FC_A0_D4 | unreachable |
| /B09_S09_FC2/FC_A1_D0 | unreachable |
| /B09_S09_FC2/FC_S12_4 | unreachable |
| /B09_S09_FC2/FC_B1_D3 | unreachable |
| /B09_S09_FC2/FC_A1_D7 | unreachable |
| /B09_S09_FC2/FC_A0_D7 | unreachable |
| /B09_S09_FC2/FC_A1_D2 | unreachable |
| /B09_S09_FC2/FC_S12_8 | unreachable |
| /B09_S09_FC2/FC_A_LAT4 | unreachable |
| /B09_S09_FC2/FC_A0_D5 | unreachable |
| /B09_S09_FC2/FC_A_LAT5 | unreachable |
| /B09_S09_FC2/FC_S12_5 | unreachable |
| /B09_S09_FC2/FC_A_LAT7 | unreachable |
| /B09_S09_FC2/FC_P2_2 | unreachable |
| /B09_S09_FC2/FC_B0_D7 | unreachable |
| /B09_S09_FC2/FC_P1_3 | unreachable |
| /B09_S09_FC2/FC_P2_13 | unreachable |
| /B09_S09_FC2/FC_S12_6 | unreachable |
| /B09_S09_FC2/FC_A0_D6 | unreachable |
| /B09_S09_FC2/FC_A1_D3 | unreachable |
| /B09_S09_FC2/FC_A_LAT6 | unreachable |
| /B09_S09_FC2/FC_A0_D1 | unreachable |
| /B09_S09_FC2/FC_B0_D0 | unreachable |
| /B09_S09_FC2/FC_S12_11 | unreachable |
| /B09_S09_FC2/FC_B0_D3 | unreachable |
| /B09_S09_FC2/FC_S12_10 | unreachable |
| /B09_S09_FC2/FC_P2_12 | unreachable |
| /B09_S09_FC2/FC_A0_D0 | unreachable |
| /B09_S09_FC2/FC_B0_D1 | unreachable |
| /B09_S09_FC2/FC_A0_D2 | unreachable |
| /B09_S09_FC2/FC_P2_11 | unreachable |
| /B09_S09_FC2/FC_P2_8 | unreachable |
| /B09_S09_FC2/FC_P1_13 | unreachable |
| /B09_S09_FC2/FC_B0_D2 | unreachable |
| /B09_S09_FC2/FC_P1_12 | unreachable |
| /B09_S09_FC2/FC_A0_D3 | unreachable |
| /B09_S09_FC2/FC_P2_4 | unreachable |
| /B09_S09_FC2/FC_P2_5 | unreachable |
| /B09_S09_FC2/FC_P2_9 | unreachable |
| /B09_S09_FC2/FC_P1_11 | unreachable |
| /B09_S09_FC2/FC_P2_6 | unreachable |
| /B09_S09_FC2/FC_P1_4 | unreachable |
| /B09_S09_FC2/FC_P1_7 | unreachable |
| /B09_S09_FC2/FC_P2_10 | unreachable |
| /B09_S09_FC2/FC_P1_5 | unreachable |
| /B09_S09_FC2/FC_P1_6 | unreachable |
| /B09_S09_FC2/FC_S12_14 | unreachable |

## 5. 尝试记录与异常

1. **尝试 A（已中止）**：按“最大引脚数 + 最大跨度”的难网优先顺序跑 `--rounds 0`。第 107/218 网时已失败 35 个，且从约第 86 网起所有后续网均瞬时 `unreachable`、走线数不再增加——早期长网在右侧密集区形成封闭墙，产生失败级联。按单网预算/不死磕原则中止，日志留存 `_route_hardfirst_aborted.log`。
2. **尝试 B**：改为 board_index 原顺序（短局部网先行）。结果 137/218，日志/方案留存 `_route_localfirst.log`、`_plan_localfirst.json`。
3. **尝试 C（采用）**：按路由器自身 `net_order()` 的思路，把触碰右侧 LED/Q/R 模块的 104 个网按模块行聚类优先，其余按引脚数/跨度排序。结果 140/218，为三案最佳；采用其 `plan.json`，日志 `_route_full.log`。
4. 本板 dump 中 `copper.lines=0`、`copper.vias=0`，因此 `build_seed` 未产生任何保护障碍（seeded 0），“已布通网保护”机制在此基线无实际对象；流程仍按手册执行。
5. 运行期间检测到多个其他板的离线路由进程并行，单板耗时明显长于同批 B09-1（约 32 分钟）；每网均在 1.5M 状态预算内，无单网超过 10–15 分钟。
6. 固定对象（排针 J、板框 layer 11、LED/Q/R/RP）坐标与层均未改动；规划只涉及上述目标网的走线/过孔坐标。

## 6. 成功布线网清单（140 个）

/B09_S09_FC2/FC_S12_16, /B09_S09_FC2/FC_S12_C4, DATA0, /B09_S09_FC2/FC_S12_X1, $2N2427, DATA1, /B09_S09_FC2/FC_P2_15, $2N2423, $2N2425, $4N88, DATA2, /B09_S09_FC2/FC_P1_15, $4N90, $4N94, DATA3, $4N97, $4N96, $4N100, DATA4, $4N102, $2N2448, DATA5, /B09_S09_FC2/FC_P2_0, /B09_S09_FC2/FC_P1_0, $2N2446, $2N2434, DATA6, /B09_S09_FC2/FC_S12_0, $2N2432, $2N2441, DATA7, /B09_S09_FC2/FC_P1_1, $2N2437, $2N2439, $2N2455, /B09_S09_FC2/FC_PSUM12, /B09_S09_FC2/FC_P2_1, $2N2451, $2N2453, $2N2385, /B09_S09_FC2/FC_S12_1, $2N2383, $2N2392, /B09_S09_FC2/FC_PSUM14, /B09_S09_FC2/FC_B1_D5, $2N2390, $2N2399, /B09_S09_FC2/FC_B0_5, /B09_S09_FC2/FC_PSUM15, $2N2397, $2N2406, /B09_S09_FC2/FC_B1_5, $2N2402, $2N2404, $2N2413, /B09_S09_FC2/FC_PSUM_C3, /B09_S09_FC2/FC_B1_D4, $2N2409, $2N2411, $2N2420, /B09_S09_FC2/FC_B1_4, /B09_S09_FC2/FC_B0_4, $2N2418, /B09_S09_FC2/FC_A_LAT0, $2N2359, $2N2358, $2N2356, /B09_S09_FC2/FC_A_LOAD, $2N2362, $2N2363, $2N2365, /B09_S09_FC2/FC_B_LOAD, /B09_S09_FC2/FC_B1_D1, $2N2369, $2N2371, CLK, $2N2374, $2N2376, $2N2378, /B09_S09_FC2/FC_B1_1, /B09_S09_FC2/FC_MEM_STAT_NWE, /B09_S09_FC2/FC_B1_D0, $4N179, $4N178, $4N176, $4N185, $4N184, $4N182, /B09_S09_FC2/FC_B1_0, LEDPWR_A, /B09_S09_FC2/FC_A0_7, /B09_S09_FC2/FC_A0_4, /B09_S09_FC2/FC_A0_5, /B09_S09_FC2/FC_B1_3, /B09_S09_FC2/FC_B1_2, /B09_S09_FC2/FC_B0_6, /B09_S09_FC2/FC_A1_1, /B09_S09_FC2/FC_B1_6, /B09_S09_FC2/FC_A1_0, /B09_S09_FC2/FC_A1_5, /B09_S09_FC2/FC_B1_7, /B09_S09_FC2/FC_A1_2, /B09_S09_FC2/FC_A1_4, /B09_S09_FC2/FC_A1_6, /B09_S09_FC2/FC_A1_3, /B09_S09_FC2/FC_A0_3, /B09_S09_FC2/FC_B0_2, /B09_S09_FC2/FC_B_LAT0, /B09_S09_FC2/FC_B_LAT1, /B09_S09_FC2/FC_S34_13, /B09_S09_FC2/FC_A_LAT1, /B09_S09_FC2/FC_B_LAT2, /B09_S09_FC2/FC_S34_14, /B09_S09_FC2/FC_A_LAT2, /B09_S09_FC2/FC_S12_3, /B09_S09_FC2/FC_S34_12, /B09_S09_FC2/FC_S34_15, /B09_S09_FC2/FC_B0_D5, /B09_S09_FC2/FC_A1_D6, /B09_S09_FC2/FC_B_LAT7, /B09_S09_FC2/FC_S12_2, /B09_S09_FC2/FC_A_LAT3, /B09_S09_FC2/FC_S12_9, /B09_S09_FC2/FC_B_LAT5, /B09_S09_FC2/FC_A1_D1, /B09_S09_FC2/FC_S12_7, /B09_S09_FC2/FC_B_LAT6, /B09_S09_FC2/FC_P2_14, /B09_S09_FC2/FC_P1_2, /B09_S09_FC2/FC_S12_C2, /B09_S09_FC2/FC_P2_7, /B09_S09_FC2/FC_P1_14, /B09_S09_FC2/FC_S12_C0, /B09_S09_FC2/FC_P1_8, /B09_S09_FC2/FC_S12_C1, /B09_S09_FC2/FC_P1_9, /B09_S09_FC2/FC_S12_13, /B09_S09_FC2/FC_S12_12, /B09_S09_FC2/FC_P1_10, /B09_S09_FC2/FC_S12_15
