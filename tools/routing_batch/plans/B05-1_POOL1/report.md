# B05-1_POOL1 离线信号网布线规划报告

- 板名：B05-1_POOL1（uuid `dac4249e06312b35`）
- 输入快照：`tools/routing_batch/data/B05-1_POOL1.json`（`pcb dump --include-copper`）
- 目标网来源：`tools/routing_batch/data/board_index.json` → 本板 `signal_nets`
- 规划方式：**纯离线**，未访问 localhost:49620/60832，未运行任何连接编辑器的 easyeda 子命令，未运行 autoroute / route-short，未 kill/启动 lceda-pro。
- 主规划命令：
  ```
  python -I tools/routing_batch/route_targeted.py \
    --board tools/routing_batch/data/B05-1_POOL1.json \
    --needs tools/routing_batch/plans/B05-1_POOL1/needs.json \
    --out tools/routing_batch/plans/B05-1_POOL1/plan.json \
    --rounds 3 --max-states 1500000
  ```
  已布通的 226 个网络铜箔被设为保护障碍，仅对目标网重布。日志见 `route.log`。

## 一、目标网与结果汇总

| 指标 | 数值 |
|---|---|
| 目标信号网数 | 12 |
| 成功布线网数 | **9** |
| 失败/留待用户处理网数 | **3** |
| 走线总数 | 149 |
| 过孔总数 | 11 |
| 走线总长 | 16001.0 mil |
| H/V/45° 合规率 | **100.0%**（H 39 / V 37 / 45° 73 / 其它 0）|

目标网 12 个：`$2N899`、`$2N905`、`$2N911`、`$2N947`、`$2N953`、`$2N965`、`$2N986`、`/B05_S05_POOL1/D_INIT`、`/B05_S05_POOL1/D_RUN`、`/B05_S05_POOL1/NMEM_DONE`、`/B05_S05_POOL1/RUN`、`/B05_S05_POOL1/S_RD`。

## 二、逐网布线结果（来源均为 route_targeted 离线 A*）

| 网络 | 结果 | 走线数 | 过孔数 | 长度(mil) | 布线来源 |
|---|---|---:|---:|---:|---|
| $2N899 | **失败** | 0 | 0 | 0 | —（留待用户处理）|
| $2N905 | 成功 | 7 | 2 | 259.2 | route_targeted |
| $2N911 | **失败** | 0 | 0 | 0 | —（留待用户处理）|
| $2N947 | **失败** | 0 | 0 | 0 | —（留待用户处理）|
| $2N953 | 成功 | 5 | 2 | 172.8 | route_targeted |
| $2N965 | 成功 | 5 | 0 | 197.8 | route_targeted |
| $2N986 | 成功 | 4 | 0 | 216.9 | route_targeted |
| /B05_S05_POOL1/D_INIT | 成功 | 14 | 0 | 1665.1 | route_targeted |
| /B05_S05_POOL1/D_RUN | 成功 | 37 | 2 | 3686.8 | route_targeted |
| /B05_S05_POOL1/NMEM_DONE | 成功 | 7 | 0 | 474.6 | route_targeted |
| /B05_S05_POOL1/RUN | 成功 | 42 | 3 | 5354.2 | route_targeted |
| /B05_S05_POOL1/S_RD | 成功 | 28 | 2 | 3973.7 | route_targeted |

所有走线均为 H/V/45° 标准角度（5 mil 网格，5/10/15/16/17/18 层映射索引 0..5），无例外角度，无需角度例外说明。

## 三、失败网与原因（留待用户处理）

| 网络 | 端点 | 原因 |
|---|---|---|
| `$2N899` | Q5030.1 (3611.4, -692.6) → R5060.1 (3492, -747)，均 L2 | 起点焊盘所在可通行连通域仅 ~268 个节点，目标焊盘不在同一连通域；A* 报 `unreachable`。 |
| `$2N911` | Q5032.1 (3611.4, -502.6) → R5064.1 (3492, -557)，均 L2 | 目标焊盘被邻近器件的已布铜箔/焊盘间隙封闭，与起点不连通；3M 状态预算下报 `budget` 且未连通。 |
| `$2N947` | Q5038.1 (3663.4, -407.6) → R5076.1 (3492, -462)，均 L2 | 同上，目标焊盘处于封闭口袋，与起点不连通。 |

排查过程：
1. 主规划 1.5M 状态 × 3 轮：3 网失败。
2. 把已成功的 9 网铜箔合并进快照作为额外保护障碍（`board_seeded.json`），对 3 网单独以 `--max-states 3000000` 重跑（`route_retry.log`）：仍失败，日志见 `route_retry.log`，`plan_retry.json` 为空数组，不合并进主 plan。
3. 用路由器自身的占用掩码做洪泛连通分析：在保护障碍下，上述 3 网的端点分属不同连通域（`$2N899` 起点口袋仅 268 节点；另两网目标焊盘被隔离）。根因是这些 Q/R 模块位于右侧密集列，焊盘被 GND/相邻信号网的既有铜箔与焊盘间隙包围，且焊盘附近无满足过孔间隙（via-pad 18 mil / via-via 30 mil）的落点，无法换层绕行。
4. 额外用 2.5 mil 细网格复验连通性（非标准网格，仅作诊断），仍然不可达 —— 排除网格分辨率伪影。

结论：在不改动固定对象（Q/R/LED/J/板框）、不删除/重布已布通网络铜箔、且满足 Clearance 的前提下，这 3 网无合法通路。按铁律标记为「**留待用户处理**」，不强行制造绕行或违规走线。

## 四、电源网处理

GND / +5V / +VLED 三个电源网**未布线、未铺铜、未打 stitching 过孔**，全部交用户在 EDA GUI 手动处理（铁律 3/11）。本板**未生成 `power_plan.json`**。

## 五、固定对象与合规检查

- 排针 J、板框（layer 11）、LED、Q、R、RP 的器件坐标/层/网络一律未改动；规划产物只含目标网络的走线。
- 未使用 autoroute / route-short / GUI 自动布线，未访问或操作 EDA。
- `plan.json` 自检通过：JSON 数组，9 项，每项含 `net/width/lines/vias/failed`；Layer 索引均在 0..5；不含电源网；不含 needs.json 之外的网；所有坐标落在本板 `outline.bbox`（minX=-5, minY=-3233.3465, maxX=3942.0079, maxY=5）内。

## 六、产物路径

- `tools/routing_batch/plans/B05-1_POOL1/needs.json`（12 个目标网）
- `tools/routing_batch/plans/B05-1_POOL1/plan.json`（**主产物**，9 网）
- `tools/routing_batch/plans/B05-1_POOL1/report.md`（本文件）
- `tools/routing_batch/plans/B05-1_POOL1/route.log`、`route_retry.log`（离线规划日志）
- `tools/routing_batch/plans/B05-1_POOL1/board_seeded.json`、`needs_retry.json`、`plan_retry.json`（失败网重试/诊断中间文件；`plan_retry.json` 为空，未并入主 plan）

## 七、异常

无 EDA 异常（本代理全程未接触 EDA）。唯一异常为 3 个信号网因密集区铜箔封闭而无法在 Clearance 约束下布通，已按铁律标记留待用户处理。
