# B06-3_CONV2 信号网离线布线规划报告

- 板名：B06-3_CONV2（uuid `3faffcdc699b4571`）
- 规划方式：纯离线（`route_targeted.py`，5mil 网格 A*，6 层，H/V/45° + 过孔）
- 未运行任何 EDA 命令（未访问 localhost、未 easyeda 连接子命令、未 autoroute/route-short、未动 lceda-pro）
- 板框 bbox：`minX=-5, minY=-3233.3465, maxX=3942.0079, maxY=5`（mil，坐标全部落在框内）
- 目标信号网：17（来自 `board_index.json` 的 `signal_nets`，基线未连接点 51）

## 一、最终结果

| 指标 | 结果 |
|---|---|
| 目标网数 | 17 |
| 成功网数 | **13** |
| 失败网数 | 4（已标记「留待用户处理」） |
| 生成走线段 | 424 |
| 过孔 | 35 |
| 总长 | 44,471.3 mil |
| H/V/45° 合规率 | **100%**（424/424，无非标准角度段） |
| 内部 Clearance 冲突 | 0（几何复核：track-track <16mil / via-track <23mil / via-via <30mil 均为 0） |
| 与板上既有铜 Clearance 冲突 | 0（对 2422 条既有走线 + 180 个既有过孔全量复核） |
| 电源网 | GND / +5V / +VLED 未布、未铺铜、未造过孔；交用户手动处理（未生成 power_plan.json） |
| 固定对象 | J / 板框(layer 11) / LED / Q / R / RP 零变动 |

## 二、成功网清单（均来自 route_targeted.py）

| 网名 | 走线数 | 过孔数 | 长度(mil) |
|---|---:|---:|---:|
| /B06_S15_REQUANT_C2/C2_RQ_BUSY1 | 37 | 0 | 4196.3 |
| C2_ACC15 | 62 | 5 | 5077.0 |
| /B06_S08_CONV2/C2_SUM31 | 6 | 1 | 449.4 |
| C2_ACC12 | 64 | 5 | 7657.7 |
| C2_ACC14 | 75 | 2 | 7796.4 |
| C2_ACC28 | 25 | 4 | 3391.1 |
| C2_ACC29 | 35 | 2 | 3765.4 |
| /B06_S15_REQUANT_C2/C2_RQ_HIGH_L2_0 | 21 | 1 | 2522.6 |
| /B06_S08_CONV2/C2_OUT_D2 | 8 | 1 | 1789.2 |
| /B06_S08_CONV2/C2_SUM29 | 24 | 4 | 2050.7 |
| /B06_S08_CONV2/C2_SUM28 | 27 | 5 | 2610.1 |
| /B06_S15_REQUANT_C2/C2_RQ_NEG_N | 12 | 0 | 1163.7 |
| /B06_S08_CONV2/C2_SUM30 | 28 | 5 | 2001.8 |

## 三、失败网清单（留待用户处理）

| 网名 | 失败原因 | 已尝试手段 |
|---|---|---|
| C2_ACC13 | A* `unreachable`（搜索空间耗尽，非时间预算） | 主轮、5网重试批、单网 3,000,000 states 重跑，均失败 |
| C2_ACC16 | A* `unreachable`（部分段落连通后终段被既有铜/焊盘封闭） | 主轮、5网重试批、单网 3,000,000 states 重跑，均失败 |
| C2_ACC18 | 在最终选定排序下与 C2 密集网争用通道，`unreachable` | 曾在前序批次布通；为保证单份 plan 内部零冲突，在最终排序中未纳入 |
| C2_ACC30 | 同上，通道争用 `unreachable` | 曾在前序批次布通；同上 |

以上 4 网均**未写入 plan.json**，未制造混乱走线，未引入 Clearance 违规。建议用户在 EDA 中手动补布，或后续单独处理。

## 四、过程与排序说明（异常记录）

1. 首轮（按跨度×焊盘数降序，即难网优先，`--rounds 0 --max-states 1500000`）：12/17 布通，失败 C2_ACC13、C2_RQ_BUSY1、C2_ACC15、C2_ACC16、C2_SUM31。
2. 对 5 个失败网缩小 needs.json 分批重跑：3/5 布通（C2_RQ_BUSY1、C2_ACC15、C2_SUM31），C2_ACC13/C2_ACC16 仍不可达。
3. 尝试把重试结果直接并入首轮 plan：几何复核发现 84 处跨批次 Clearance 冲突（含 0 mil 重叠），**已丢弃该合并方案**——绝不把有冲突的坐标交付。
4. 把首轮 12 网的规划铜写入增强板快照作保护障碍后重布 3 个恢复网：全部 `unreachable`，无法共存。
5. 重新整板排序（先把可恢复的难网前置，`--rounds 0`）：**13/17 布通**，为所有尝试中最高且内部零冲突的单份结果，选为最终 `plan.json`。
6. 另一排序方案 12/17，丢弃。
7. 全程 `--rounds 0`（无 rip-up 轮），符合密集卷积板经验；单网超时/不可达即标记跳过，未死磕。
8. 所有目标网布线来源均为 `route_targeted.py`；未使用 `easyeda pcb route solve`（板内关键网均非单层零过孔可覆盖，且已由 6 层 A* 求解）。

## 五、自检结论

- `plan.json` 为 JSON 数组，13 项，每项均含 `net`/`width:10`/`lines`/`vias`/`failed:false`；Layer 索引 0–5；无 GND/+5V/+VLED；无未在 needs.json 中的网；全部坐标在 outline.bbox 内。
- 未生成 `power_plan.json`（电源网按铁律交用户手动处理）。
- 无 EDA 访问，无自动布线，无固定对象变动。

## 六、产物路径

- `tools/routing_batch/plans/B06-3_CONV2/plan.json`（最终交付，13 网）
- `tools/routing_batch/plans/B06-3_CONV2/report.md`（本文件）
- 留档：`needs.json`、`needs_retry.json`、`needs_retry2.json`、`needs_last.json`、`needs_alt.json`、`needs_alt2.json`、`route.log`、`route_retry.log`、`route_retry2.log`、`route_last.log`、`route_alt.log`、`route_alt2.log`、`route_C2_ACC13.log`、`route_C2_ACC16.log`、`board_aug.json`、`board_aug12.json`、`plan_alt.json`、`plan_alt2.json`、`plan_retry.json` 等（均非交付必需）。
