# B07-2_POOL2 信号网离线布线规划报告

- 板名：B07-2_POOL2
- 工程目录：`D:\Document\tempPrj\74Series-CNN`
- 阶段：第 3 步纯离线规划（未访问 EDA，未运行任何 easyeda 子命令）
- 输入快照：`tools/routing_batch/data/B07-2_POOL2.json`
- 目标网来源：`tools/routing_batch/data/board_index.json` → `boards[B07-2_POOL2].signal_nets`
- 规划时间预算：单网 10–15 分钟；实际两网共 1.6 秒完成，无超时、无跳过。

## 1. 目标网清单（signal_nets）

| 网名 | DRC 未连点 | 端点（器件.焊盘 @ x,y mil / 层） |
|---|---|---|
| LEDPWR_A | 2 | LEDP1.2 @ (3895, -3162) TH；RP1.2 @ (3535, -3145) BOTTOM |
| RESET_N | 2 | J20602.55 @ (145, -470) TH；R7018.2 @ (3492, -2980) BOTTOM |

目标网数 **2**，信号网未连接点合计 **4**（与 board_index 的 `signal_unconnected: 4` 一致）。

## 2. 规划命令与来源

仅使用纯离线脚本 `route_targeted.py`（基于 manual_router2 的 5 mil 网格 A*，6 层，H/V/45° + 过孔）：

```
python -I tools/routing_batch/route_targeted.py \
  --board tools/routing_batch/data/B07-2_POOL2.json \
  --needs tools/routing_batch/plans/B07-2_POOL2/needs.json \
  --out  tools/routing_batch/plans/B07-2_POOL2/plan.json \
  --rounds 3 --max-states 1500000
```

- 已完全布通的 178 个网络的铜（1645 条 line + 137 via）被设为保护障碍（seed 1782 铜对象），只对上述 2 个目标网重布。
- 两网均由 **route_targeted** 求解，未使用 `route solve` 补证（RESET_N 跨 2 层含过孔，超出 route solve 的单层零过孔能力；LEDPWR_A 为短直连，无补证必要）。
- 未运行 `autoroute` / `route-short` / 任何连接编辑器的命令。
- 原始日志：`tools/routing_batch/plans/B07-2_POOL2/route.log`

## 3. 布线结果

| 网名 | 来源 | 走线数 | 过孔数 | 长度 (mil) | 使用层 (plan 索引→实际层) | H/V/45° 合规 | 状态 |
|---|---|---:|---:|---:|---|---|---|
| LEDPWR_A | route_targeted | 4 | 0 | 389 | 1→BOTTOM(2) | 4/4 (100%) | OK |
| RESET_N | route_targeted | 26 | 2 | 4616 | 0→TOP(1), 1→BOTTOM(2) | 26/26 (100%) | OK |
| **合计** | | **30** | **2** | **5005** | | **30/30 (100%)** | **全通** |

- 层索引说明：plan 中 `Layer` 0..5 对应实际层 [1, 2, 15, 16, 17, 18]；本板仅用到 0(TOP) 与 1(BOTTOM)。
- 两网端点均与焊盘中心对齐（网格吸附偏差 ≤2 mil，落在焊盘内），LEDPWR_A 全程 BOTTOM 层短直连；RESET_N 为左上(J20602)→右下(R7018)的长距离跨板连线，经 TOP/BOTTOM 两层共 2 个过孔绕开已有铜障碍。
- 所有走线宽度 10 mil，所有线段方向均为水平/竖直/45°，无非标准角度，无需额外说明。

## 4. 失败网清单

**无。** 两网均在预算内布通，`plan.json` 中两项 `failed` 均为 `false`。

## 5. 自检结果（plan.json）

`tools/routing_batch/plans/B07-2_POOL2/plan.json` 为 JSON 数组，逐项校验：

- 每项含 `net` / `width` / `lines` / `vias` / `failed` 字段；`width=10`，`failed=false`。
- 不含 GND / +5V / +VLED；不含 needs.json 以外的网（仅 LEDPWR_A、RESET_N）。
- 所有 `Layer` 均在 0..5；所有线段端点与过孔坐标均落在板框 bbox 内：
  x ∈ [-5, 3942.01]，y ∈ [-3233.35, 5] mil。
- 角度合规率 100%（30/30 段）。
- 自检全部通过，bad_net / bad_field / bad_layer / bad_coord / bad_angle 计数均为 0。

## 6. 电源网处理说明

- GND / +5V / +VLED 三个电源网**未布线、未铺铜、未造过孔**。
- 未生成 `power_plan.json`（按规则只有能用显式手动线段安全连通且不引入 Clearance 时才另存；本板 DRC 中电源网仍有大量未连点，按分工交用户在 EDA GUI 手动处理）。
- pours / power-plane / via-stitch 数量均为 0。

## 7. 固定对象与异常

- 排针 J、板框(layer 11)、LED/Q/R/RP：本规划只输出目标网络的走线坐标，不含任何器件位置变更，固定对象零变动。
- 已布通网络的铜仅作为保护障碍参与计算，其几何不被修改。
- 异常：无。
