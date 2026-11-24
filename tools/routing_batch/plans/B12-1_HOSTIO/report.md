# B12-1_HOSTIO 离线信号布线规划报告

## 一、执行方式（铁律遵守情况）

- 本代理只处理 **B12-1_HOSTIO** 一块 PCB，完成后即结束。
- **全程纯离线**：仅运行 `python -I tools/routing_batch/route_targeted.py`（基于 `manual_router2.py` 的 5 mil 网格 A*，6 层，H/V/45° + 过孔）。
- **未访问 localhost / 未运行任何 easyeda 或 EDA 相关子命令 / 未 kill 或启动 lceda-pro**。
- **未使用 autoroute / route-short / GUI 自动布线**；仅产出离线计算的手动路径坐标。
- 只布信号网；未生成 power_plan，未铺铜 / 铺平面 / via-stitch。
- 固定对象（排针 J21101、板框 layer 11、LED/Q/R/RP）零变动；规划只涉及目标网络的走线坐标。

## 二、目标网清单

来源：`tools/routing_batch/data/board_index.json` → 本板 `signal_nets`（DRC 排除电源网后仍有未连接点的网络）。

| 目标网 | 基线未连接点数 | 焊盘数 | 布线来源 |
|---|---:|---:|---|
| `/B12_S10_TOP_IO/H_MEM_SEL4` | 9 | 4 | route_targeted |
| `LOAD_EN` | 8 | 4 | route_targeted |
| `MEM_SEL3` | 3 | 4 | route_targeted |
| **合计** | **20** | **12** | — |

基线 DRC 总未连接点 139（信号 20 + GND 74 + +VLED 22 + +5V 23）。

## 三、布线结果

主命令（已布通网络的铜作为保护障碍，只重布目标网）：

```
python -I tools/routing_batch/route_targeted.py \
  --board tools/routing_batch/data/B12-1_HOSTIO.json \
  --needs tools/routing_batch/plans/B12-1_HOSTIO/needs.json \
  --out  tools/routing_batch/plans/B12-1_HOSTIO/plan.json \
  --rounds 3 --max-states 1500000
```

执行日志要点：`seeded 832 copper objects, protected 109 nets; targets 3`；三网在 pass1 即全部布通，未进入 rip-up 轮次，耗时 2.8 s，`FAILED 0`。

| 目标网 | 走线数 | 过孔数 | 总长 (mil) | H/V 段 | 45°段 | 非标准角 | 使用层 (plan Layer) |
|---|---:|---:|---:|---:|---:|---:|---|
| `/B12_S10_TOP_IO/H_MEM_SEL4` | 25 | 2 | 3534.1 | 13 | 12 | 0 | 0, 1 |
| `LOAD_EN` | 32 | 4 | 4285.2 | 16 | 16 | 0 | 0, 1 |
| `MEM_SEL3` | 26 | 0 | 4303.5 | 13 | 13 | 0 | 0, 1 |
| **合计** | **83** | **6** | **12122.8** | **42** | **41** | **0** | 0, 1 |

- plan Layer 0/1 对应物理层 1/2（TOP/BOTTOM）；跨层通过 6 个过孔完成。
- **H/V/45° 合规率 = 83/83 = 100%**，无非标准角度段，无需额外理由说明。
- 12 个目标焊盘均有规划走线端点落在 5 mil 网格吸附容差内（最近端点距离 0.3–3.1 mil），连通性覆盖完整。

## 四、失败网清单

**无。** 3 个目标网全部布通，未触发任何单网超时，无「留待用户处理」的信号网。

## 五、电源网处理说明

- GND（74 点）、+VLED（22 点）、+5V（23 点）属于用户手动处理范围，本规划**完全未触碰**：未生成任何电源网铜线/过孔，未生成 `power_plan.json`。
- 这些电源网的 Connection Error 基线既有，按铁律 11 不判 AI 布线 FAIL，交用户在 EDA 手动铺铜。

## 六、plan.json 自检

- 顶层为 JSON 数组，含 3 项，每项字段 `{net, width:10, lines, vias, failed:false}` 齐全。
- `net` 全部且仅来自 needs.json；不含 GND/+5V/+VLED 等电源网。
- 所有 `Layer` 为 0..5 范围内的整数（本方案实际只用 0、1）；所有坐标落在 `outline.bbox` `[−5, −3233.3465] – [3942.0079, 5]` 内。
- 无零长度线段；无越界点。自检全部通过。

## 七、异常与备注

- 无 EDA 交互、无异常中断。
- `/B12_S10_TOP_IO/H_MEM_SEL4` 与 `LOAD_EN` 在快照中无既有铜线；`MEM_SEL3` 有既有铜线（23 段 + 3 过孔），route_targeted 未把目标网自身铜设为障碍，规划对其全部 4 个焊盘重布；应用时既有铜保持不变、只叠加本规划路径（同网铜不产生 Clearance 冲突）。
- 基线 DRC 的未连接对象多为 Teardrop（泪滴）与 SMD 焊盘；按历史经验，泪滴残留属既有现象，非本次规划引入的 Clearance 违规。
- 未做端点对 `route solve/check` 补证：本批网跨层且需过孔，而 route solve 仅支持单层零过孔，且其属于 easyeda 命令，本代理按用户要求一律不运行任何 EDA 命令。

## 八、产物

- `tools/routing_batch/plans/B12-1_HOSTIO/plan.json`（必需，已生成并通过自检）
- `tools/routing_batch/plans/B12-1_HOSTIO/report.md`（本文件）
- `tools/routing_batch/plans/B12-1_HOSTIO/needs.json`
- `tools/routing_batch/plans/B12-1_HOSTIO/route_run.log`（离线规划运行日志）
