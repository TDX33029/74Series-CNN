# B04-4_CONV1 单板信号网离线布线规划报告

日期：2026-11-24
模式：第 3 步纯离线规划（route_targeted.py，已布通网络铜作保护障碍）
工程目录：`D:\Document\tempPrj\74Series-CNN`

## 一、结果概览

| 指标 | 结果 |
|---|---|
| 目标信号网数（board_index.signal_nets） | 25 |
| 成功布线网数 | **25**（100%） |
| 失败 / 留待用户处理网数 | **0** |
| 走线段总数 | 721 |
| 过孔总数 | 61 |
| 走线总长 | 78903.5 mil |
| H/V/45° 合规率 | **100.0%**（H/V 366 段，45° 355 段，非标准角度 0 段） |
| 布线来源 | 全部 route_targeted.py（pass1，未触发 rip-up） |
| 运行耗时 | 初始化 + pass1 30.8s；rip-up 轮次 0 |

输入依据：`tools/routing_batch/data/B04-4_CONV1.json`（pcb dump --include-copper 快照）；
`tools/routing_batch/data/board_index.json` 中本板条目 `signal_nets`（signal_unconnected=80）。

## 二、执行命令（纯离线，无 EDA）

```
python -I tools/routing_batch/route_targeted.py \
  --board tools/routing_batch/data/B04-4_CONV1.json \
  --needs tools/routing_batch/plans/B04-4_CONV1/needs.json \
  --out  tools/routing_batch/plans/B04-4_CONV1/plan.json \
  --rounds 3 --max-states 1500000
```

运行日志：`tools/routing_batch/plans/B04-4_CONV1/route_run.log`
关键输出：`seeded 1405 copper objects, protected 165 nets; targets 25` → `pass1 30.8s routed=25 failed=0` → `FAILED 0`。
全部 25 网在 pass1 即布通，未使用 `route solve` 端点对补证，未进入 rip-up 重试。

## 三、目标网清单与逐网统计

来源列均为 `route_targeted`（离线 5mil 网格 A*，6 层，H/V/45° + 过孔）。

| net | 来源 | lines | vias | length(mil) |
|---|---|---:|---:|---:|
| /B04_S07_CONV1/C1_KX_LAST | route_targeted | 34 | 0 | 3944.7 |
| /B04_S07_CONV1/C1_KX_LAST_LO_N | route_targeted | 44 | 1 | 4788.1 |
| /B04_S07_CONV1/C1_KX_PE_N | route_targeted | 28 | 2 | 3610.2 |
| /B04_S07_CONV1/C1_KY0 | route_targeted | 48 | 1 | 4718.5 |
| /B04_S07_CONV1/C1_KY1 | route_targeted | 35 | 4 | 4267.0 |
| /B04_S07_CONV1/C1_KY2 | route_targeted | 46 | 5 | 4106.4 |
| /B04_S07_CONV1/C1_OY2 | route_targeted | 13 | 1 | 1362.3 |
| /B04_S07_CONV1/C1_OY3 | route_targeted | 11 | 1 | 1240.8 |
| /B04_S07_CONV1/C1_OY4 | route_targeted | 23 | 1 | 1964.8 |
| /B04_S07_CONV1/C1_OY_EN | route_targeted | 16 | 2 | 1290.6 |
| /B04_S07_CONV1/C1_OY_LAST | route_targeted | 24 | 4 | 3413.7 |
| /B04_S07_CONV1/C1_OY_LAST_LO_N | route_targeted | 25 | 2 | 4274.2 |
| /B04_S07_CONV1/C1_OY_PE_N | route_targeted | 20 | 3 | 2048.0 |
| /B04_S07_CONV1/C1_OY_TC0 | route_targeted | 16 | 4 | 1270.1 |
| /B04_S07_CONV1/C1_PAD_ACTIVE | route_targeted | 8 | 0 | 713.3 |
| /B04_S07_CONV1/C1_SP_LAST | route_targeted | 40 | 4 | 3956.4 |
| /B04_S07_CONV1/C1_SP_LAST_HI_N | route_targeted | 34 | 0 | 3829.9 |
| /B04_S07_CONV1/C1_SP_LAST_LO_N | route_targeted | 33 | 3 | 3857.1 |
| /B04_S07_CONV1/C1_SY28_9 | route_targeted | 20 | 2 | 2414.0 |
| /B04_S07_CONV1/C1_SY28_C0 | route_targeted | 16 | 3 | 2554.3 |
| /B04_S07_CONV1/C1_SY28_C1 | route_targeted | 33 | 2 | 3434.4 |
| /B04_S07_CONV1/C1_SY3 | route_targeted | 27 | 2 | 3181.1 |
| /B04_S07_CONV1/C1_SY4 | route_targeted | 40 | 5 | 4561.4 |
| /B04_S07_CONV1/C1_SY_C0 | route_targeted | 17 | 3 | 1618.5 |
| CLK | route_targeted | 70 | 6 | 6483.9 |
| **合计** | | **721** | **61** | **78903.5** |

## 四、失败网与原因

无。25 个目标网全部在 pass1 布通，`FAILED 0`，没有网被标记「留待用户处理」。

## 五、电源网处理

GND / +5V / +VLED 三个电源网**未做任何布线**：未铺铜、未建 power plane、未做过孔阵列、未生成 `power_plan.json`。
按铁律 11/手册第 3 条，这三个电源网全部交用户在 EDA GUI 中手动处理。

## 六、合规自检

- plan.json 为 JSON 数组，25 项，每项含 `net/width/lines/vias/failed`，`width=10.0`、`failed=false`。
- net 集合与 needs.json 完全一致（25/25，无多余、无遗漏、无重复）。
- 不含 GND / +5V / +VLED，不含任何未在 needs.json 中的网。
- 所有 `Layer` ∈ [0,5]（对应层 [1,2,15,16,17,18]）；所有线段端点与过孔坐标均落在本板 `outline.bbox`
  （minX=-5, minY=-3233.3465, maxX=3942.0079, maxY=5）内；无零长度线段、无异常坐标。
- 角度合规率 100%：全部线段为水平/竖直/45°，无非标准角度段，故无需角度例外说明。
- 固定对象零变动：规划产物仅含 25 个目标信号网的走线/过孔坐标，不涉及任何元件、排针 J、板框(layer 11)、
  LED/Q/R/RP 的坐标或属性；已布通网络的 1405 个铜对象作为保护障碍参与寻路，未被修改。
- 未使用任何 EDA 命令；未使用 autoroute / route-short / 铺铜。

## 七、异常

无。产物：`tools/routing_batch/plans/B04-4_CONV1/plan.json`（必需）、`needs.json`（本文件同目录）、本报告。
