# B06-7_CONV2 离线信号网布线规划报告

- 板名：B06-7_CONV2（uuid `a2e6de1206f77143`）
- 输入快照：`tools/routing_batch/data/B06-7_CONV2.json`（`pcb dump --include-copper`）
- 目标网来源：`tools/routing_batch/data/board_index.json` → 本板条目 `signal_nets`
- 规划方式：**纯离线**，未访问 localhost:49620 / 60832，未运行任何 easyeda 子命令（含 `route solve` / `route check`），未运行 autoroute / route-short / GUI 自动布线，未 kill/启动 lceda-pro；全程仅使用本工程内 Python 离线脚本。
- 主规划命令：
  ```
  python -I tools/routing_batch/route_targeted.py \
    --board tools/routing_batch/data/B06-7_CONV2.json \
    --needs tools/routing_batch/plans/B06-7_CONV2/needs.json \
    --out  tools/routing_batch/plans/B06-7_CONV2/plan.json \
    --rounds 3 --max-states 1500000
  ```
  已布通的 151 个网络的铜箔（共 1009 个铜对象）被设为保护障碍，仅对目标网重布。运行日志见 `route.log`。

## 一、目标网与结果汇总

| 指标 | 数值 |
|---|---|
| 目标信号网数 | **1** |
| 成功布线网数 | **1** |
| 失败/留待用户处理网数 | **0** |
| 走线总数 | 12 |
| 过孔总数 | 0 |
| 走线总长 | 1606.8 mil |
| H/V/45° 合规率 | **100.0%**（H 6 / V 0 / 45° 6 / 其它 0）|

目标网（1 个）：`/B06_S08_CONV2/C2_MX1_15`（board_index 记录 `signal_unconnected=2`）。

## 二、逐网布线结果（来源：route_targeted 离线 A*）

| 网络 | 结果 | 走线数 | 过孔数 | 长度(mil) | 布线来源 | 使用层 |
|---|---|---:|---:|---:|---|---|
| /B06_S08_CONV2/C2_MX1_15 | 成功 | 12 | 0 | 1606.8 | route_targeted | 仅 Layer 索引 0（实际层 1 / TOP）|

端点核对：

| 焊盘 | 原始坐标 (mil) | 规划路径端点 (mil) | 偏差 |
|---|---|---|---|
| U8127.12 | (2035.1, -1958.9) | (2035.0, -1958.3465) | < 0.6 mil（5 mil 网格吸附）|
| U8131.14 | (685.1, -2577.3) | (685.0, -2578.3465) | < 1.1 mil（5 mil 网格吸附）|

路径 12 段首尾完全连续；段角度依次为 180°/135° 交替（水平 + 45° 斜线），无任意角度段，无需角度例外说明。

## 三、失败网与原因（留待用户处理）

**无失败网。** 主规划 pass1 即以 0 失败完成，无需重跑或分批重试。

## 四、电源网处理

GND / +5V / +VLED 三个电源网**未布线、未铺铜、未打 stitching 过孔**，全部交用户在 EDA GUI 手动处理（铁律 3/11）。本板**未生成 `power_plan.json`**。

## 五、固定对象与合规检查

- 排针 J、板框（layer 11）、LED、Q、R、RP 的器件坐标/层/网络一律未改动；`plan.json` 只含目标网络的走线。
- 未使用 autoroute / route-short / GUI 自动布线；未运行任何 EDA 命令。
- `plan.json` 自检通过：JSON 数组，1 项，含 `net/width/lines/vias/failed`；`width=10`、`failed=false`；Layer 索引 0 在 0..5 内；不含电源网；不含 needs.json 之外的网；全部 12 段走线的 X1/X2 与 Y1/Y2 均落在本板 `outline.bbox`（minX=-5, minY=-3233.3465, maxX=3942.0079, maxY=5）内，越界坐标 0 个；路径首尾与两个目标焊盘对齐。

## 六、产物路径

- `tools/routing_batch/plans/B06-7_CONV2/needs.json`（1 个目标网）
- `tools/routing_batch/plans/B06-7_CONV2/plan.json`（**主产物**，1 网 / 12 线 / 0 过孔）
- `tools/routing_batch/plans/B06-7_CONV2/report.md`（本文件）
- `tools/routing_batch/plans/B06-7_CONV2/route.log`（离线规划日志）

## 七、异常

无 EDA 异常（本代理全程未接触 EDA）。原始快照中本网已有 15 段层 17 残线，首尾分别接 U8131.14 与 U8127.12，中间存在约 100 mil 缺口（对应 `signal_unconnected=2`）；本次规划输出的是覆盖两焊盘的完整新路径，且全段落在实际层 1（TOP）、无过孔，与原残线所在层 17 不同——实际应用时由主控按目标网替换处理即可。除此之外无其它异常。
