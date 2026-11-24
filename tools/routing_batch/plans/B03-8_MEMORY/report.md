# B03-8_MEMORY 信号网离线布线规划报告

日期：2026-11-24
模式：第 3 步纯离线规划（未进行任何 EDA 连接、未运行 autoroute / route-short）

## 一、输入与目标

- 板数据包：`tools/routing_batch/data/B03-8_MEMORY.json`（`pcb dump --include-copper` 快照）
- 板索引：`tools/routing_batch/data/board_index.json`，本板 `signal_unconnected = 2`，`signal_nets = ["POOL2_OUT_ADDR7"]`
- 目标网清单（`needs.json`）：`POOL2_OUT_ADDR7`（共 1 网）
- 原始 DRC 未连接点：`J20208_64`（dump 中焊盘 x=47.1, y=-75）与 `U4053_9`（dump 中焊盘 x=1030, y=-570.9）
- 板框 bbox（mil）：x ∈ [-5, 3942.0079]，y ∈ [-3238.3465, 0]

## 二、规划命令与结果

```
python -I tools/routing_batch/route_targeted.py \
  --board tools/routing_batch/data/B03-8_MEMORY.json \
  --needs tools/routing_batch/plans/B03-8_MEMORY/needs.json \
  --out  tools/routing_batch/plans/B03-8_MEMORY/plan.json \
  --rounds 3 --max-states 1500000 --verbose
```

- 已布通网络的铜作为保护障碍导入：**891 个铜对象 / 114 个保护网**
- 布线来源：`route_targeted`（离线 5mil 网格 A*，6 层，H/V/45° + 过孔），pass1 一次成功，无需 rip-up 轮次
- 目标网数 **1**，成功 **1**，失败 **0**

| 网络 | 来源 | 走线数 | 过孔数 | 总长(mil) | 层 | 结果 |
|---|---|---|---|---|---|---|
| POOL2_OUT_ADDR7 | route_targeted | 8 | 0 | 1192.11 | 全部 Layer 0 (= EDA 层 1, TOP) | OK |

## 三、角度与端点自检

- 8/8 段为 H / V / 45°（水平 4 段、竖直 0 段、45° 4 段），合规率 **100%**，无非标准角度段。
- 全部 8 段的 Layer 均为 0（TOP 层），无过孔；端点落在板框 bbox 内。
- 端点落盘检查：起点 (45, -73.3465) 位于 J20208_64 焊盘铜内（距铜边 -28.8mil，焊盘半径 31.5mil）；终点 (1030, -573.3465) 位于 U4053_9 焊盘铜内（距铜边 -26.3mil）。两端均可靠接入焊盘。
- `plan.json` 结构自检：JSON 数组；每项 net/width=10/lines(Layer 0..5, X1/Y1/X2/Y2)/vias/failed=false；仅含 needs.json 内的网；不含 GND/+5V/+VLED；坐标均在 bbox 内。全部通过。

## 四、失败网与留待处理

- 失败网：**无**。无需标记「留待用户处理」的信号网。

## 五、电源网处理

- 未生成 `power_plan.json`。按铁律 3/11，GND / +5V / +VLED 全部由用户在 EDA GUI 手动处理；本次未铺铜、未建 power-plane、未做过孔缝合，也未给电源网造任何铜。

## 六、固定对象与异常

- 固定对象零变动：本次仅输出目标网走线坐标，未触碰排针 J、板框(layer 11)、LED/Q/R/RP 的任何坐标/层/连线。
- 异常：无。全程纯离线，未访问 localhost、未运行任何连接编辑器的 easyeda 子命令、未调用自动布线、未 kill/启动 lceda-pro。

## 七、产物

- `tools/routing_batch/plans/B03-8_MEMORY/plan.json`（必需）
- `tools/routing_batch/plans/B03-8_MEMORY/report.md`（本文件）
- `tools/routing_batch/plans/B03-8_MEMORY/needs.json`

## 八、应用后复核（第 4 步 EDA 应用后追加）

- **应用结果**：`plan-apply` 按计划完整写入目标网 `POOL2_OUT_ADDR7`（8 线 + 0 过孔，0 删除，`reconciled=true`，`otherNetsIntact=true`），fresh dump 中该网铜箔几何与 plan.json 逐段一致（全部 Layer 1 / TOP，线宽 10 mil）。
- **信号网未连接点**：应用前 **2**（J20208_64、U4053_9）→ 应用后 **0**（下降）。**无剩余信号网**。
- **留待用户处理**：DRC 应用后仍有 **60** 条 Connection Error，全部为电源网——GND **29**、+VLED **22**、+5V **9**；按铁律 AI 不碰电源网（未铺铜 / 未建 plane / 未做过孔缝合），这些点**留待用户在 EDA GUI 手动铺铜处理**。
- **Clearance = 0**：应用前后 DRC 全部违规均为 Connection Error，无 Clearance 类违规。
- **固定对象零变动**：应用前后 87 个元件逐对象一致（含 J / LED / Q / R / RP / U），板框 bbox 一致、丝印 262 条一致、非目标网铜移除 0 / 新增 0；未铺铜（pours / poured / regions / fills / arcs 均为 0）。
- **saved**：`pcb save` 返回 `saved: true`，`doc reload` 成功（saved → closed → reopened）。
