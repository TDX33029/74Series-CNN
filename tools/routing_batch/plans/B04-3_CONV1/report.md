# B04-3_CONV1 信号网纯离线布线规划报告

- 板名：B04-3_CONV1（uuid 63e51bbf27830514）
- 阶段：第 3 步单板离线规划（本代理只处理本板，完成后即结束）
- 工程目录：`D:\Document\tempPrj\74Series-CNN`
- 日期：2026-11-24
- 数据来源：`tools/routing_batch/data/B04-3_CONV1.json`（阶段 1 `pcb dump --include-copper` 快照）、`tools/routing_batch/data/board_index.json`
- 执行方式：**全程纯离线**；未访问 localhost（49620/60832）、未运行任何连接编辑器的 easyeda 子命令、未 kill/启动 lceda-pro、未使用 `autoroute` / `route-short` / GUI 自动布线。

## 1. 铁律遵守情况

| 铁律 | 状态 |
|---|---|
| 严禁碰 EDA | 遵守；仅运行 `python -I` 本地离线脚本 |
| 禁用自动布线（autoroute / route-short） | 遵守；仅用离线 5mil 网格 A* 手动路径坐标 |
| 只布信号网，不铺铜/plane/via-stitch | 遵守；plan.json 仅含 65 个目标信号网，无电源网、无 pour |
| 固定对象零变动（J / 板框 layer 11 / LED/Q/R/RP） | 遵守；plan.json 只含目标网走线坐标，无元件/板框/pad 改动 |
| 走线优先 H/V/45° | 遵守；合规率 **100%**，无非标准角度段 |
| 单网超时即跳过并标记 | 遵守；34 个穷尽预算仍失败的网已标记「留待用户处理」 |

## 2. 输入与目标网清单

- board_index 本板条目：`signal_unconnected = 260`，`clearance = 0`，`needs_route = true`
- `signal_nets` 共 **99** 网，已原样写入 `needs.json`；全部 99 网在本板 dump 的 pad net 中均存在（交叉核对 0 缺失）
- 板框 bbox（mil）：x ∈ [-5, 3942.0079]，y ∈ [-3233.3465, 5]；plan 中所有坐标均落在框内
- 目标网由三类构成：`$2N2795` 等 6 个内部网、`/B04_S07_CONV1/C1_*` 共 84 个卷积密集网、`C1_ACC*` 与 `C1_SAT_FLAG` 共 9 个网

## 3. 规划命令与结果

### 3.1 主规划（最终采用，pass1-only）

```
python -I tools/routing_batch/route_targeted.py \
  --board tools/routing_batch/data/B04-3_CONV1.json \
  --needs tools/routing_batch/plans/B04-3_CONV1/needs.json \
  --out  tools/routing_batch/plans/B04-3_CONV1/plan.json \
  --rounds 0 --max-states 1500000 --verbose
```

- 已布通网络铜作为保护障碍导入：**1200 个铜对象 / 129 个保护网**，只重布目标网
- 结果：pass1 810.4s，**目标 99 网，成功 65 网，失败 34 网**
- 日志：`tools/routing_batch/plans/B04-3_CONV1/route_run.log`

### 3.2 关于 rip-up 轮的取舍（异常说明）

手册推荐的 `--rounds 3` 已实跑一次（日志存档 `route_run_ripup.log`）：pass1 同为 65 通/34 失败，但 round 1 的 rip-up「拆东补西」后变为 **63 通/36 失败**（净丢 2 网），继续 3 轮只会更差且耗时数小时。按铁律 5「单网 10–15 分钟预算、超时即跳过、不死磕」的约束，改用 `--rounds 0` 重跑并采用 pass1 结果（保护 65 通的最优解），未对失败网强行制造混乱走线。

### 3.3 布线来源

所有 65 个成功网均来自 `route_targeted`（离线 5mil 网格 A*，6 层，H/V/45° + 过孔，保护已布通网络为障碍）；未使用 `easyeda pcb route solve` 端点对补证（本板均为多端卷积网，非单层零过孔可覆盖）。

## 4. 逐网布线统计（65 个成功网）

| 网络 | 来源 | 走线数 | 过孔数 | 总长(mil) | 使用层(plan Layer 索引) |
|---|---|---:|---:|---:|---|
| $2N2795 | route_targeted | 6 | 0 | 537.5 | 1 |
| $2N2797 | route_targeted | 8 | 2 | 413.1 | 0,1 |
| $2N2799 | route_targeted | 6 | 0 | 64.5 | 1 |
| $2N2802 | route_targeted | 15 | 2 | 580.1 | 0,1 |
| $2N2804 | route_targeted | 8 | 0 | 438.0 | 1 |
| /B04_S07_CONV1/C1_A2_3 | route_targeted | 22 | 0 | 3715.4 | 0 |
| /B04_S07_CONV1/C1_A2_4 | route_targeted | 36 | 1 | 7943.8 | 0,1 |
| /B04_S07_CONV1/C1_A2_5 | route_targeted | 41 | 3 | 7634.0 | 0,1 |
| /B04_S07_CONV1/C1_A2_6 | route_targeted | 38 | 6 | 7568.5 | 0,1,4 |
| /B04_S07_CONV1/C1_A2_7 | route_targeted | 51 | 3 | 8135.0 | 0,1 |
| /B04_S07_CONV1/C1_ACCSUM_C0 | route_targeted | 25 | 3 | 2727.0 | 0,1,2 |
| /B04_S07_CONV1/C1_ACCSUM_C1 | route_targeted | 38 | 5 | 4961.3 | 0,1 |
| /B04_S07_CONV1/C1_ACC_LD | route_targeted | 31 | 3 | 3460.9 | 0,3,4 |
| /B04_S07_CONV1/C1_ACC_MR_N | route_targeted | 36 | 7 | 4374.5 | 0,1 |
| /B04_S07_CONV1/C1_B1_0 | route_targeted | 37 | 2 | 4982.5 | 0,1 |
| /B04_S07_CONV1/C1_B1_1 | route_targeted | 41 | 5 | 4767.7 | 0,1,3 |
| /B04_S07_CONV1/C1_B1_2 | route_targeted | 47 | 5 | 4643.5 | 0,1,3 |
| /B04_S07_CONV1/C1_B1_4 | route_targeted | 42 | 6 | 4248.4 | 0,1,3 |
| /B04_S07_CONV1/C1_B1_6 | route_targeted | 30 | 5 | 4067.5 | 0,1,3 |
| /B04_S07_CONV1/C1_B1_7 | route_targeted | 42 | 5 | 4236.5 | 0,1 |
| /B04_S07_CONV1/C1_B2_D0 | route_targeted | 20 | 4 | 4926.5 | 0,1,4 |
| /B04_S07_CONV1/C1_B2_D1 | route_targeted | 34 | 4 | 4356.3 | 0,1 |
| /B04_S07_CONV1/C1_B2_D2 | route_targeted | 32 | 4 | 4083.0 | 0,1,3,4 |
| /B04_S07_CONV1/C1_B2_D3 | route_targeted | 38 | 4 | 4589.2 | 0,1,4 |
| /B04_S07_CONV1/C1_B2_D4 | route_targeted | 37 | 5 | 3988.1 | 0,1,4 |
| /B04_S07_CONV1/C1_B2_D5 | route_targeted | 25 | 3 | 4010.7 | 0,1,3 |
| /B04_S07_CONV1/C1_B2_D6 | route_targeted | 24 | 4 | 3723.7 | 0,1,4 |
| /B04_S07_CONV1/C1_B2_D7 | route_targeted | 36 | 6 | 3758.0 | 0,1,2 |
| /B04_S07_CONV1/C1_B3_0 | route_targeted | 28 | 3 | 3696.2 | 0,1,3,4 |
| /B04_S07_CONV1/C1_B3_1 | route_targeted | 40 | 4 | 4338.7 | 0,1,4,5 |
| /B04_S07_CONV1/C1_P3_3 | route_targeted | 15 | 3 | 2933.9 | 0,1,4 |
| /B04_S07_CONV1/C1_P3_4 | route_targeted | 31 | 7 | 3127.1 | 0,1,2,3,5 |
| /B04_S07_CONV1/C1_P3_5 | route_targeted | 26 | 4 | 3526.2 | 0,1,4 |
| /B04_S07_CONV1/C1_P3_6 | route_targeted | 18 | 4 | 3351.5 | 0,1,3,4 |
| /B04_S07_CONV1/C1_P3_7 | route_targeted | 15 | 3 | 3681.6 | 0,1,4 |
| /B04_S07_CONV1/C1_P4_4 | route_targeted | 20 | 3 | 2788.7 | 0,3,4 |
| /B04_S07_CONV1/C1_P4_5 | route_targeted | 10 | 4 | 3845.8 | 0,1,2,4 |
| /B04_S07_CONV1/C1_P4_6 | route_targeted | 29 | 6 | 3029.8 | 0,1,3,4 |
| /B04_S07_CONV1/C1_P4_7 | route_targeted | 26 | 6 | 2708.4 | 0,2,3,4,5 |
| /B04_S07_CONV1/C1_P4_8 | route_targeted | 20 | 5 | 2451.2 | 0,1,3,4 |
| /B04_S07_CONV1/C1_P4_9 | route_targeted | 16 | 4 | 2554.7 | 0,1,4 |
| /B04_S07_CONV1/C1_PSUM0 | route_targeted | 33 | 4 | 3080.9 | 0,1,2,5 |
| /B04_S07_CONV1/C1_PSUM3 | route_targeted | 41 | 5 | 2898.3 | 0,1,2,4 |
| /B04_S07_CONV1/C1_PSUM_C0 | route_targeted | 18 | 2 | 1549.3 | 0,1,3 |
| /B04_S07_CONV1/C1_PSUM_C1 | route_targeted | 21 | 2 | 4144.9 | 0,4 |
| /B04_S07_CONV1/C1_S12_0 | route_targeted | 49 | 8 | 4293.7 | 0,1,2,3,4,5 |
| /B04_S07_CONV1/C1_S12_1 | route_targeted | 35 | 7 | 5452.1 | 0,1,2,4 |
| /B04_S07_CONV1/C1_S12_2 | route_targeted | 34 | 8 | 5313.6 | 0,1,3,4,5 |
| /B04_S07_CONV1/C1_S12_3 | route_targeted | 36 | 8 | 4934.1 | 0,1,2,3,4 |
| /B04_S07_CONV1/C1_S12_5 | route_targeted | 39 | 7 | 6924.8 | 0,1,2,3,4,5 |
| /B04_S07_CONV1/C1_S12_6 | route_targeted | 40 | 8 | 6452.2 | 0,1,2,3,4 |
| /B04_S07_CONV1/C1_S12_7 | route_targeted | 41 | 10 | 8086.8 | 0,1,2,3,4 |
| /B04_S07_CONV1/C1_S34_0 | route_targeted | 19 | 4 | 2212.6 | 0,1,2,4,5 |
| /B04_S07_CONV1/C1_S34_1 | route_targeted | 23 | 3 | 2538.0 | 0,3 |
| /B04_S07_CONV1/C1_S34_3 | route_targeted | 24 | 3 | 3378.9 | 0,2,3 |
| /B04_S07_CONV1/C1_S34_4 | route_targeted | 10 | 2 | 1280.6 | 0,2,4 |
| /B04_S07_CONV1/C1_S34_5 | route_targeted | 20 | 2 | 1975.9 | 0,2,5 |
| /B04_S07_CONV1/C1_S34_6 | route_targeted | 29 | 1 | 2170.0 | 0,5 |
| /B04_S07_CONV1/C1_SUM2 | route_targeted | 50 | 9 | 8034.4 | 0,1,2,3 |
| /B04_S07_CONV1/C1_SUM3 | route_targeted | 47 | 8 | 8419.3 | 0,1,2,3,4,5 |
| /B04_S07_CONV1/C1_SUM4 | route_targeted | 23 | 4 | 4426.9 | 0,1,2,4 |
| /B04_S07_CONV1/C1_SUM5 | route_targeted | 25 | 6 | 5312.5 | 0,1,2,3,4,5 |
| /B04_S07_CONV1/C1_SUM6 | route_targeted | 39 | 9 | 5623.7 | 0,1,3,4,5 |
| C1_ACC4 | route_targeted | 42 | 9 | 5656.7 | 0,2,3,4,5 |
| C1_ACC5 | route_targeted | 57 | 11 | 6692.6 | 0,1,3,4 |
| **合计** | — | **1935** | **293** | **265822.0** | — |

Layer 索引 0..5 对应 EDA 层 [1,2,15,16,17,18]；单网宽度 10mil。

## 5. plan.json 自检与角度合规

- `plan.json` 为 JSON 数组，65 项；每项恰含 `net / width=10 / lines(Layer 0..5, X1,Y1,X2,Y2) / vias / failed=false`；**0 项格式问题**。
- 仅含 `needs.json` 内的网；**不含 GND / +5V / +VLED**；无重复网。
- 所有走线端点、过孔坐标均在本板 outline.bbox 内。
- **角度合规 100%**：1935 段中 H/V 987 段、45° 948 段、其它角度 **0** 段；无非标准角度，无需理由说明。
- 端点锚定：65 网的 130 个链路首末点全部落在同名网络焊盘中心 20mil 内（0 例外）。
- 自检详情留档：`tools/routing_batch/plans/B04-3_CONV1/selfcheck.txt`。

## 6. 失败网（34 个，全部标记「留待用户处理」）

失败原因均为离线 A* 在 1500000 状态预算内 **unreachable**（卷积密集网，被已布通网络的保护障碍与焊盘/间距约束围死）；按铁律不死磕、不制造混乱走线，交用户在 EDA GUI 手动补布或后续单独处理：

1. $2N2806
2. /B04_S07_CONV1/C1_B1_3
3. /B04_S07_CONV1/C1_B1_5
4. /B04_S07_CONV1/C1_B2_0
5. /B04_S07_CONV1/C1_B2_1
6. /B04_S07_CONV1/C1_B2_2
7. /B04_S07_CONV1/C1_B2_3
8. /B04_S07_CONV1/C1_B2_4
9. /B04_S07_CONV1/C1_B2_5
10. /B04_S07_CONV1/C1_B2_6
11. /B04_S07_CONV1/C1_B2_7
12. /B04_S07_CONV1/C1_P3_2
13. /B04_S07_CONV1/C1_PSUM1
14. /B04_S07_CONV1/C1_PSUM2
15. /B04_S07_CONV1/C1_PSUM4
16. /B04_S07_CONV1/C1_PSUM5
17. /B04_S07_CONV1/C1_PSUM6
18. /B04_S07_CONV1/C1_PSUM7
19. /B04_S07_CONV1/C1_S12_4
20. /B04_S07_CONV1/C1_S34_2
21. /B04_S07_CONV1/C1_S34_7
22. /B04_S07_CONV1/C1_S34_C0
23. /B04_S07_CONV1/C1_S34_C1
24. /B04_S07_CONV1/C1_SUM0
25. /B04_S07_CONV1/C1_SUM1
26. /B04_S07_CONV1/C1_SUM7
27. C1_ACC0
28. C1_ACC1
29. C1_ACC15
30. C1_ACC2
31. C1_ACC3
32. C1_ACC6
33. C1_ACC7
34. C1_SAT_FLAG

## 7. 电源网处理

- 未生成 `power_plan.json`。按铁律 3/11，GND / +5V / +VLED 全部由用户在 EDA GUI 手动处理；本次未铺铜、未建 power-plane、未做过孔缝合，也未给电源网造任何铜/过孔。

## 8. 固定对象与异常

- 固定对象零变动：本次仅输出目标网走线坐标，未触碰排针 J、板框(layer 11)、LED/Q/R/RP 的坐标、层或连线。
- 异常仅一处：rip-up 轮反而降低布通数（见 3.2），已按规则改用 pass1-only 方案；无其它异常。

## 9. 产物

- `tools/routing_batch/plans/B04-3_CONV1/plan.json`（必需，65 网）
- `tools/routing_batch/plans/B04-3_CONV1/report.md`（本文件）
- `tools/routing_batch/plans/B04-3_CONV1/needs.json`（99 目标网）
- `tools/routing_batch/plans/B04-3_CONV1/route_run.log`（采用的 pass1-only 日志）
- `tools/routing_batch/plans/B04-3_CONV1/route_run_ripup.log`（rip-up 试跑存档）
- `tools/routing_batch/plans/B04-3_CONV1/selfcheck.txt`（自检留档）
