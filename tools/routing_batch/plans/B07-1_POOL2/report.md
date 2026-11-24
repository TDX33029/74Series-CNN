# B07-1_POOL2 离线信号网布线规划报告

- 板名：B07-1_POOL2（uuid `d16eb9f60c215e55`）
- 输入快照：`tools/routing_batch/data/B07-1_POOL2.json`（`pcb dump --include-copper`，158 个元件 / 833 个焊盘，原始 `copper.lines=0`、`copper.vias=0`，即空铜起始板）
- 目标网来源：`tools/routing_batch/data/board_index.json` → 本板条目 `signal_nets`（238 个；基线 `signal_unconnected=584`、`Connection Error=815`、`clearance=0`）
- 板框 bbox（mil）：minX=-5, minY=-3233.3465, maxX=3942.0079, maxY=5
- 规划方式：**纯离线**，全程未访问 localhost:49620 / 60832，未运行任何 easyeda 子命令（含 `route solve` / `route check`），未运行 `pcb autoroute` / `route-short` / GUI 自动布线，未 kill/启动 lceda-pro；只使用本工程内 Python 离线脚本（`route_targeted.py` + `manual_router2.py`）。
- 主规划命令（按手册原样执行）：
  ```
  python -I tools/routing_batch/route_targeted.py \
    --board tools/routing_batch/data/B07-1_POOL2.json \
    --needs tools/routing_batch/plans/B07-1_POOL2/needs.json \
    --out  tools/routing_batch/plans/B07-1_POOL2/plan.json \
    --rounds 3 --max-states 1500000
  ```
  本板原始铜为空，故 `seeded 0 copper objects, protected 0 nets`；仅对 238 个目标信号网重布。pass1 607.2s 布通 220 网；round 1 因拆线重布一度降为 219 网，round 2 回升至 230 网，round 3 无变化，最终 230 网。全程日志见 `route.log`。

## 一、目标网与结果汇总

| 指标 | 数值 |
|---|---|
| 目标信号网数 | **238** |
| 成功布线网数 | **230** |
| 失败 / 留待用户处理网数 | **8** |
| 成功率 | 96.64% |
| 走线总数 | 3364 |
| 过孔总数 | 400（147/230 网用到过孔）|
| 走线总长 | 361510.1 mil |
| H/V/45° 合规率 | **100.00%**（H/V 1732 段 / 45° 1632 段 / 其它 0 段）|
| 越界坐标 | 0 |
| 非法层索引 | 0 |

目标网构成：以 `/B07_S05_POOL2/*` 局部控制/数据网为主（约 145 个），另有 `$2N*` 自动局部网 93 个，`CLK` / `RESET_N` / `MEM_*` / `P2_*` / `POOL2_*` 等跨板信号网。焊盘数分布：2 焊盘 177 网、3 焊盘 40 网、4 焊盘 11 网、5–10 焊盘 10 网。

## 二、逐类布线结果（来源：route_targeted 离线 5 mil 网格 A*）

| 项 | 说明 |
|---|---|
| 布线来源 | 全部 230 个成功网均由 `route_targeted.py`（内含 `manual_router2` 的 6 层 5 mil 网格 A*，H/V/45° + 过孔）离线计算，未使用任何端点对 `route solve`（`route solve` 仅支持单层零过孔，无法覆盖本板跨层网）。|
| 使用层分布（plan Layer 索引 → 实际层） | 0→1/TOP：1090 段；1→2/BOTTOM：1198 段；2→15：325 段；3→16：276 段；4→17：237 段；5→18：238 段。三层内层均被有效利用以疏解绕线。|
| 最长网（走线长度） | `CLK` 7887.0 mil / 72 段；`/B07_S05_POOL2/CLR_N` 6058.0 mil；`/B07_S05_POOL2/S_NEXT` 6044.1 mil。|
| 路径质量 | 全部段为水平/竖直/45°，无任意角度段，无需角度例外说明；A* 已按 5 mil 网格吸附焊盘中心，端点与焊盘偏差 < 1 个网格（5 mil）。|

## 三、失败网与原因（标记「留待用户处理」）

以下 8 网在 3 轮拆线重布后仍未布通，**按手册铁律 13 标记「留待用户处理」并跳过**，不死磕、不制造混乱走线：

| 序号 | 网络 | 失败原因 |
|---:|---|---|
| 1 | `/B07_S05_POOL2/C_EN` | `unreachable`：焊盘被已布网围死，通道不可达 |
| 2 | `/B07_S05_POOL2/NPOOL_SEL` | `unreachable`：同上 |
| 3 | `/B07_S05_POOL2/OX_LAST` | `unreachable`：同上 |
| 4 | `/B07_S05_POOL2/RUN` | `unreachable`：同上 |
| 5 | `/B07_S05_POOL2/S_RD` | `unreachable`：同上 |
| 6 | `POOL2_IN_ADDR2` | `unreachable`：同上 |
| 7 | `POOL2_OUT_DATA6` | `unreachable`：同上 |
| 8 | `RESET_N` | `unreachable`：同上 |

补充补证（针对失败网的更大预算重试，仍全部失败）：

```
# 把已布通的 230 网铜箔（3364 线 + 400 过孔）注入快照副本作为保护障碍，
# 仅对 8 个失败网以 3000000 max-states 重跑：
python -I tools/routing_batch/route_targeted.py \
  --board tools/routing_batch/plans/B07-1_POOL2/augmented_dump.json \
  --needs tools/routing_batch/plans/B07-1_POOL2/needs8.json \
  --out  tools/routing_batch/plans/B07-1_POOL2/plan8.json \
  --rounds 3 --max-states 3000000
```
结果：`seeded 3764 copper objects, protected 230 nets; targets 8`，8 网全部 `unreachable`，`plan8.json = []`（0 网）。原因判定：这 8 网并非 A* 状态预算不足（`budget`），而是在 230 网已占据走线通道后其焊盘/端点被几何围死；因所有阻塞网均为「已布通保护网」，本轮拆线阶段无合法拆线候选，故 rounds 无法改善。详见 `route8.log`。因此不对 `plan.json` 作合并（无可合并内容），最终成功数维持 230。

## 四、电源网处理

GND / +5V / +VLED 三个电源网**未布线、未铺铜、未打 stitching 过孔**，全部交用户在 EDA GUI 手动处理（铁律 3/11）。本板**未生成 `power_plan.json`**。`plan.json` 中不含任何电源网。

## 五、固定对象与合规检查

- 排针 J、板框（layer 11）、LED、Q、R、RP 的器件坐标/层/网络一律未改动；`plan.json` 只含目标信号网的走线，无任何器件操作。
- 未使用 `pcb autoroute` / `route-short` / GUI 自动布线；未运行任何 EDA 命令。
- `plan.json` 自检通过：JSON 数组，230 项，每项含 `net/width/lines/vias/failed`；`width=10`、`failed=false`；Layer 索引 0–5 全部合法（对应实际层 1/2/15/16/17/18）；不含 GND/+5V/+VLED；不含 needs.json 之外的网；无重复网；全部 3364 段走线的 X1/X2、Y1/Y2 均落在本板 `outline.bbox` 内，越界 0 个。

## 六、产物路径

- `tools/routing_batch/plans/B07-1_POOL2/needs.json`（238 个目标网，从 board_index`signal_nets` 提取）
- `tools/routing_batch/plans/B07-1_POOL2/plan.json`（**主产物**：230 网 / 3364 线 / 400 过孔 / 361510.1 mil）
- `tools/routing_batch/plans/B07-1_POOL2/report.md`（本文件）
- `tools/routing_batch/plans/B07-1_POOL2/route.log`（主规划离线日志）
- `tools/routing_batch/plans/B07-1_POOL2/needs8.json`、`augmented_dump.json`、`plan8.json`、`route8.log`（8 个失败网的 300 万状态补证重试记录，仅供留档；`plan8.json` 为空数组，未并入主产物）

## 七、异常

- 无 EDA 异常（本代理全程未接触 EDA）。
- 主规划 round 1 因拆线重布出现 1 网净损失（220→219），round 2 恢复并超过初始水平（230 网），属离线 A* 拆线重布的随机性，最终方案为三轮中的最优结果。
- 8 个失败网集中在 POOL2 输出/控制总线区域，为通道几何拥塞所致；已按铁律标记「留待用户处理」，建议主控后续结合 EDA 现场 DRC 与人工调整评估是否需要对这几网局部让线。
