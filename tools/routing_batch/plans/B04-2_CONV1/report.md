# B04-2_CONV1 信号网纯离线布线规划报告

- 板名：B04-2_CONV1（uuid `1595c28f09776867`）
- 工程目录：`D:\Document\tempPrj\74Series-CNN`
- 阶段：第 3 步**纯离线规划**。全程未访问 localhost / 未运行任何连接编辑器的 easyeda 子命令（含 `pcb dump` / `pcb drc` / `pcb save` / `plan-apply` / `autoroute` / `route-short` / `route solve` / `route check`）、未 kill/启动 lceda-pro、未运行任何 EDA 命令。
- 输入快照：`tools/routing_batch/data/B04-2_CONV1.json`（`pcb dump --include-copper` 完整快照；现有铜 **0 line / 0 via**，全部目标网从零起布），108 个元件 / 718 焊盘。
- 目标网来源：`tools/routing_batch/data/board_index.json` → `boards[B04-2_CONV1].signal_nets`（基线信号未连接 **719 点 / 203 网**；基线 `Connection Error=856` / `Clearance Error=243` / 其它 0）。
- 板框 bbox（mil）：minX=-5，minY=-3233.3465，maxX=3942.0079，maxY=5。
- 单网预算：1,500,000 states（恢复遍 3,000,000）；`unreachable` 即标记「留待用户处理」并跳过，不死磕、不制造混乱走线。

## 1. 目标网清单

目标网 **203** 个，全部写入 `needs.json`，与 board_index 的 `signal_nets` 完全一致（203 个网名均为本板焊盘上实际存在的网，去重后 203）。原始顺序留档于 `needs_original_order.json`。

网名前缀分布（合计 203）：
- `$2N2544`…`$2N2833` 自动命名网 **40** 个
- `/B04_S07_CONV1/` 下：`C1_A*` **41**、`C1_B*` **33**、`C1_P1_*` **16**、`C1_P2_*` **16**、`C1_S12_*` **22**、`C1_A_LAT*` **8**、`C1_B_LAT*` **16**、`C1_PAD_ACTIVE`/`C1_SHIFT_EN` **2**
- 顶层网：`CLK` **1**、`DATA0`~`DATA7` **8**

## 2. 规划命令与布线来源

全部由纯离线脚本 `tools/routing_batch/route_targeted.py`（基于 `manual_router2.py` 的 5 mil 网格 A*，6 层 `[1,2,15,16,17,18]`，H/V/45° + 过孔；已布通网络的铜自动设为保护障碍）求解。

- **未使用 `route solve` / `route check`**（用户明确禁止任何 EDA 命令；且本板多数目标网为跨层/多焊盘网，超出其单层零过孔能力）。
- **未运行 `autoroute` / `route-short` / 任何 GUI 自动布线。**

按大板经验全程采用 `--rounds 0`（禁用耗时且常净损失的 rip-up 轮），共 3 遍 + 1 次恢复：

1. **首遍**（`route_pass1.log`，难网优先：按焊盘数降序、跨度降序）：134/203 通，69 网失败（均 `unreachable`，通道被前置大网抢占）。`plan_pass1.json` 留档。
2. **第二遍**（`route_pass2.log`，把首遍 69 个失败网置于 `needs.json` 最前，即失败网优先）：**158/203 通**，45 网失败。该遍单独结果保存在 `plan_pass2.json`。
3. **合并**：按手册「多份 plan.json 按 net 去重合并」，取两遍并集 → **202/203 网有解**（交集 90 网，首遍独有 44 网，第二遍独有 68 网）。合并结果写入 `plan.json`。
4. **恢复遍**（`recovery.log`）：把合并后 202 网的铜（4631 line / 648 via）注入快照作保护障碍，对唯一剩余网 `/B04_S07_CONV1/C1_P2_10` 以 3,000,000 states 补布；0.5s 内仍 `unreachable`（焊盘被已布铜 Clearance 包完全密封），无可行路径，按手册标记跳过，不制造混乱走线。

主规划命令形式（两次仅 `needs`/`out` 不同）：
```
python -I tools/routing_batch/route_targeted.py \
  --board tools/routing_batch/data/B04-2_CONV1.json \
  --needs tools/routing_batch/plans/B04-2_CONV1/needs[_pass2].json \
  --out  tools/routing_batch/plans/B04-2_CONV1/plan[_pass2].json \
  --rounds 0 --max-states 1500000
```

## 3. 布通率与几何指标（最终 `plan.json`）

| 指标 | 数值 |
|---|---|
| 目标网数 | 203 |
| 成功规划网数 | **202** |
| 未布通（留待用户处理） | **1** |
| 成功率 | **99.5%** |
| 走线段数 | 4631 |
| 过孔数 | 648 |
| 走线总长 | 634881.1 mil |
| H/V/45° 合规率 | **100%**（45° 2308 / H 1438 / V 885；非标准角 0） |
| 层分布（Layer 索引） | L0 1369 / L1 1177 / L2 544 / L3 524 / L4 537 / L5 480（对应物理层 1/2/15/16/17/18） |
| 线宽 | 全部 10 mil |

plan.json 自检 **PASS**：JSON 数组、202 项，每项 `{"net","width":10,"lines":[{"Layer","X1","Y1","X2","Y2"}],"vias":[[x,y]],"failed":false}`；无重复网（0）；不含 `GND`/`+5V`/`+VLED`；不含 needs.json 之外的网；Layer 索引全在 0..5；所有端点落在 outline.bbox 内（越界 0，坐标范围 X 20~3895、Y -3218.3~-23.3）；无非标准角度段。

## 4. 失败网清单（1 网，留待用户处理）

| 网名 | 焊盘数 | 原因 |
|---|---|---|
| /B04_S07_CONV1/C1_P2_10 | 5 | `unreachable`：首遍与第二遍均失败；恢复遍中以 3,000,000 states 在 202 网保护障碍下 0.5s 内不可达，焊盘被已布铜 Clearance 包完全密封，无合法 5 mil 网格路径。按铁律 13 标记「留待用户处理」并跳过。 |

两遍中出现的其它失败网（首遍 69 网、第二遍 45 网）经难网优先重排/合并已全部获得解，不列入最终失败清单。

## 5. 电源网处理

按铁律 3/11，`GND` / `+5V` / `+VLED` 一律不碰：未生成 `power_plan.json`，未铺铜、未 power-plane、未 via-stitch、未给电源网造任何铜/过孔。电源网由用户在 EDA GUI 手动处理，其 Connection Error 不判本规划 FAIL。

## 6. 异常与处置记录

1. 快照既有铜为 0，无保护障碍可继承，全部 203 目标网从零起布。
2. 本板规模极大（718 焊盘 / 203 网，板框约 3947×3238 mil），首遍 27.6 分钟、第二遍 19.6 分钟；全程 `--rounds 0`，未做耗时且常净损失的 rip-up 轮。
3. 大量 `unreachable` 失败源于通道抢占而非真实几何封堵：把失败网前置后第二遍布通率由 134 升至 158；两遍并集达 202/203，故按手册「按 net 去重合并」取并集为最终方案（跨遍走线在应用时由主控 DRC 复核，若有局部 Clearance 冲突交主控裁决）。
4. 唯一剩余网恢复遍证实为真实密封（0.5s 内 3M states 不可达），按铁律 13 标记跳过。
5. **基线 Clearance Error=243** 为应用前既有违规（主控已标记基线阻塞），本规划不试图修复、不改动任何固定对象；是否应用由主控裁决。
6. 固定对象（排针 J、板框 layer 11、LED/Q/R/RP）零变动——本规划只输出目标信号网走线坐标，不含任何器件/板框改动。
7. 本报告为离线坐标规划，尚未经 plan-apply / 重新导出 DRC 复核（该步骤属阶段 3 应用代理，本代理严禁碰 EDA）。

## 7. 产物

- `tools/routing_batch/plans/B04-2_CONV1/plan.json`（必需，202 网手动走线坐标，格式自检通过）
- `tools/routing_batch/plans/B04-2_CONV1/report.md`（本报告）
- `tools/routing_batch/plans/B04-2_CONV1/needs.json`（203 目标网，最终难网优先顺序）、`needs_original_order.json`（原始顺序留档）
- `tools/routing_batch/plans/B04-2_CONV1/_pass1_failed_nets.json`、`needs_pass2.json`、`needs_recovery.json`（失败网留档/各遍 needs）
- `tools/routing_batch/plans/B04-2_CONV1/plan_pass1.json`、`plan_pass2.json`、`plan_merged.json`（各遍中间产物；最终采用合并方案）
- `tools/routing_batch/plans/B04-2_CONV1/route.log`、`route_pass1.log`、`route_pass2.log`、`recovery.log`（离线求解原始日志）
- `tools/routing_batch/plans/B04-2_CONV1/_aug_board.json`（恢复遍注入已布铜的中间快照）
- `plan_recovery.json` 为空数组（恢复遍 0 网成功，未采用）
