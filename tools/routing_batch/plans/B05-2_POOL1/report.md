# B05-2_POOL1 单板离线布线规划报告

- 板名：`B05-2_POOL1`（uuid `36b476940e3fda9d`）
- 阶段：第 3 步纯离线规划（未接触 EDA）
- 时间：2026-11-24
- 输入快照：`tools/routing_batch/data/B05-2_POOL1.json`（`pcb dump --include-copper`）
- 目标网来源：`tools/routing_batch/data/board_index.json` 中本板 `signal_nets`

## 1. 铁律遵守情况

| 项 | 状态 |
|---|---|
| 严禁碰 EDA（未访问 localhost、未运行任何 easyeda/连接编辑器子命令、未 kill/启动 lceda-pro） | 遵守，全程仅运行离线 Python 脚本 |
| 禁用 autoroute / route-short / GUI 自动布线 | 遵守，未使用 |
| 只布信号网，不铺铜/不 via-stitch/不建电源铜 | 遵守，pours=0 |
| 固定对象（J / 板框 layer11 / LED / Q / R / RP）零变动 | 遵守，规划只产出走线坐标，未改任何器件/板框 |
| 走线优先 H/V/45° | 遵守，9/9 段合规（100%） |
| 单网超时即跳过并标记 | 未触发（本板目标网全部布通，秒级完成） |

说明：用户要求「不要运行任何 EDA 命令」，故可选的 `easyeda pcb route solve/check` 端点对补证也未执行；本板目标网简单且 route_targeted 已全通，无需补证。

## 2. 目标网清单与结果

| 指标 | 数值 |
|---|---|
| 目标网数（needs.json） | 1 |
| 成功布线网数 | 1 |
| 失败网数 | 0 |

目标网（来自 board_index `signal_nets`，signal_unconnected=2）：

- `POOL1_IN_ADDR8` —— 成功（route_targeted）

## 3. 逐网布线明细

| 网名 | 布线来源 | 走线数 | 过孔数 | 总长(mil) | 层 | 结果 |
|---|---|---|---|---|---|---|
| POOL1_IN_ADDR8 | route_targeted.py（5mil 网格 A*，6 层，H/V/45 + 过孔） | 9 | 1 | 1245.1 | 物理层 1、2（plan 索引 0、1） | OK |

端点：J20402.31 (145, -1670) ↔ U5024.4 (540, -2585.4)，均为通孔焊盘。
规划坐标：起点 (145, -1668.3465) 距焊盘中心 1.65 mil、终点 (540, -2583.3465) 距焊盘中心 1.65 mil，均落在焊盘（约 63 mil）内。

角度合规：9 段全部为 H / V / 45°，非标准角度 0 段，合规率 100%。
层切换：1 个过孔，位于 (430, -1683.3465)。

## 4. 障碍保护

`route_targeted.py` 将「已完全布通网络」的铜全部设为保护障碍，仅对目标网重布：

- 播种保护铜对象：1518 个
- 保护网络：179 个
- 目标网：1 个

说明：该目标网原有一段残铜（layer 15 上 5 段，从 U5024 侧到 (259,-1761) 与 J20402 侧到 (173,-1712) 之间有缺口）；route_targeted 按设计对该网整网重布，新路径走物理层 1/2 并经 1 个过孔连通两端。plan-apply 应用时由主控按既有流程处理该网原残铜的替换。

## 5. 失败网清单与原因

无。本板目标网全部布通，无「留待用户处理」的信号网。

## 6. 电源网处理

GND / +5V / +VLED 未做任何布线（不铺铜、不建 plane、不 via-stitch、不造铜/过孔），按铁律 11 留待用户在 EDA GUI 手动处理。未生成 `power_plan.json`。

## 7. plan.json 自检

按手册第 5 步自检，结果 **PASS**：

- 顶层为 JSON 数组；每项含 `net`/`width`/`lines`/`vias`/`failed`
- 仅含目标网 `POOL1_IN_ADDR8`，均在 needs.json 内；不含 GND/+5V/+VLED
- `width=10`；`Layer` 索引在 0..5；`failed=false`
- 所有走线/过孔坐标均落在 outline.bbox 内：minX=-5, minY=-3233.3465, maxX=3942.0079, maxY=5

## 8. 异常

无异常。布线在 pass1 即完成（0.0s），无需进入 rip-up 迭代或大 max-states 重跑。

## 9. 产物

- `tools/routing_batch/plans/B05-2_POOL1/plan.json`（必需，已生成，格式正确）
- `tools/routing_batch/plans/B05-2_POOL1/report.md`（本文件）
- `tools/routing_batch/plans/B05-2_POOL1/needs.json`
- `tools/routing_batch/plans/B05-2_POOL1/route.log`（运行日志）
- `tools/routing_batch/plans/B05-2_POOL1/preview.svg`（离线预览，辅助）
