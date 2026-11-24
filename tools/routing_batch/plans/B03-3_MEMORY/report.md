# B03-3_MEMORY 信号网离线布线规划报告

- 板名：`B03-3_MEMORY`（uuid `7ce97899ea288f46`）
- 阶段：第 3 步 · 纯离线规划（未访问 EDA / localhost，未跑任何连接编辑器的 easyeda 子命令，未 kill/启动 lceda-pro）
- 规划器：`tools/routing_batch/route_targeted.py`（基于 `manual_router2.py` 5 mil 网格 A*，6 层，H/V/45° + 过孔）
- 数据基线：`tools/routing_batch/data/B03-3_MEMORY.json`（`pcb dump --include-copper` 快照）
- 板框 bbox：`minX=-5, minY=-3233.3465, maxX=3942.008, maxY=5`（mil）；所有规划坐标均落在框内

## 1. 目标网清单（来自 board_index.json 的 signal_nets）

| # | 网名 | 来源 | 结果 |
|---|---|---|---|
| 1 | `/B03_S04_MEMORIES/MEM_D6` | route_targeted | 成功 |
| 2 | `/B03_S04_MEMORIES/MEM_NOE_INT` | route_targeted | 成功 |
| 3 | `/B03_S04_MEMORIES/NCS_LUT0_LO` | route_targeted | 成功 |
| 4 | `DATA3` | route_targeted | **失败 → 留待用户处理** |
| 5 | `FC2_ADDR10` | route_targeted | 成功 |

目标网数 **5**，成功 **4**，失败 **1**。

## 2. 布线来源与统计

最终 `plan.json` 由主规划命令一次性生成（5 网同批，保证网间冲突由 Router 统一仲裁）：

```
python -I tools/routing_batch/route_targeted.py \
  --board tools/routing_batch/data/B03-3_MEMORY.json \
  --needs tools/routing_batch/plans/B03-3_MEMORY/needs.json \
  --out  tools/routing_batch/plans/B03-3_MEMORY/plan.json \
  --rounds 3 --max-states 3000000
```

脚本把已完全布通网络的铜设为保护障碍（seeded 1256 个铜对象，protected 109 个网络），只对目标网重布。

| 网名 | 走线段数 | 过孔数 | 总长(mil) | 使用层(物理层号) | failed |
|---|---|---|---|---|---|
| `/B03_S04_MEMORIES/MEM_D6` | 42 | 2 | 6658.5 | 1, 2 | false |
| `/B03_S04_MEMORIES/MEM_NOE_INT` | 64 | 2 | 11204.8 | 1, 2 | false |
| `/B03_S04_MEMORIES/NCS_LUT0_LO` | 24 | 1 | 4027.7 | 1, 2 | false |
| `FC2_ADDR10` | 22 | 0 | 3722.9 | 1, 2 | false |
| **合计** | **152** | **5** | **25613.8** | — | — |

Layer 索引 0..5 对应物理层 [1, 2, 15, 16, 17, 18]；本次规划实际只用到层 1、2。

## 3. 走线角度合规

- 水平 / 竖直 / 45° 段：**152 / 152 = 100%**
- 非标准角度段：**0**（无需说明理由）
- 越出板框的坐标点：**0**；非法层索引：**0**

## 4. 失败网及原因（留待用户处理）

**`DATA3`** —— 标记「留待用户处理」，跳过，未制造混乱走线。

- 端点：`J20203.52`（x=45, y=-670，63×63 通孔焊盘，全 6 层）→ `R3008.2`（x=3427, y=-1664，22.3×21.3 表贴焊盘，**仅物理层 1**）。
- 基线中该网无任何已有铜（0 走线、0 过孔），是一条横跨整板的长距离两端网，终点为右侧密集 LED/Q/R 模块区内的顶层小焊盘。
- 排查过程（均为纯离线）：
  1. 全 5 网同批、`--max-states 1500000`：DATA3 报 `budget`（状态预算耗尽），其余 4 网成功。
  2. 全 5 网同批、`--max-states 3000000` + 3 轮 rip-up（每轮拆最多 6 条相交目标网重试）：DATA3 报 `unreachable`，仍不通。
  3. 单独只布 DATA3、`--max-states 3000000`、仅以静态已布铜为障碍：仍报 `unreachable`，确认终点焊盘周边已被邻近焊盘/铜的 Clearance 封闭，5 mil 网格上不存在可达通路。
- 结论：非预算不足，而是几何上不可达；按手册铁律 5/13 不在此死磕、不引入 Clearance 违规，交由用户在 EDA 中手动处理（必要时调整 R3008 周边走线或手动补一段）。

## 5. 电源网处理

- GND / +5V / +VLED **一律未触碰**：未铺铜、未 power-plane、未 via-stitch、未生成任何电源网铜或过孔。
- **未生成 `power_plan.json`**。电源网按用户既定规则由用户在 EDA GUI 手动处理。
- 本次规划不改动任何固定对象：排针 J、板框（layer 11）、LED / Q / R / RP 的位置/角度/层/网络全部保持基线原值；规划仅涉及上述目标网的走线坐标。

## 6. 产物与异常

- `tools/routing_batch/plans/B03-3_MEMORY/plan.json`（必需，JSON 数组，4 项，格式自检通过）
- `tools/routing_batch/plans/B03-3_MEMORY/report.md`（本报告）
- `tools/routing_batch/plans/B03-3_MEMORY/needs.json`（5 个目标网）
- `tools/routing_batch/plans/B03-3_MEMORY/plan_15m.json`（1.5M 状态首轮留档，结果与最终版同为 4 网）
- 异常：仅 DATA3 一网不可达（见第 4 节）；无其他异常。全程未执行任何 EDA 命令。

## 7. 自检结论

- plan.json 为 JSON 数组，每项含 `net/width/lines/vias/failed`，`failed` 均为 false。
- 不含 GND / +5V / +VLED；不含 needs.json 之外的网络；所有坐标在本板 outline.bbox 内；层索引合法。
- 自检脚本核验：越界点 0、非法层 0、非标准角度段 0。
