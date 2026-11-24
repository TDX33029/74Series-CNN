# B01_SUPERVISOR 单板离线信号布线报告

日期：2026-11-24
板名：B01_SUPERVISOR（uuid 564310954c577de3）
模式：第 3 步纯离线规划；**未运行任何 EDA 命令**（未访问 localhost，未运行任何连接编辑器的 easyeda 子命令，未运行 autoroute / route-short，未 kill/启动 lceda-pro）。

## 1. 输入与约束

- 板快照：`tools/routing_batch/data/B01_SUPERVISOR.json`（125 个元件，2060 条已有铜线，131 个过孔）
- 目标网来源：`tools/routing_batch/data/board_index.json` → B01_SUPERVISOR.signal_nets（signal_unconnected=11）
- 板框 bbox：minX=-5, minY=-3233.3465, maxX=3942.0079, maxY=5
- 固定对象（排针 J、板框 layer 11、LED/Q/R/RP）：零变动；plan 仅含目标网的 lines/vias，不含任何元件或板框坐标。
- 电源网 GND / +5V / +VLED：未规划、未铺铜、未造过孔（交用户手动处理）。

## 2. 目标网与结果

目标网数 **5**，成功 **3**，失败 **2**。

| 目标网 | 焊盘数 | 结果 | 走线数 | 过孔数 | 长度(mil) | 来源 |
|---|---|---|---|---|---|---|
| `$1N2388` | 2 | 失败（留待用户处理） | 0 | 0 | 0 | route_targeted（两级预算均失败） |
| `/B01_S01_SUPERVISOR/RESULT_VALID_CLEAR_N` | 3 | 成功 | 29 | 5 | 2596.7 | route_targeted |
| `/B01_S01_SUPERVISOR/TC4` | 2 | 成功 | 39 | 0 | 3000.0 | route_targeted |
| `DONE` | 3 | 失败（留待用户处理） | 0 | 0 | 0 | route_targeted（两级预算均失败） |
| `ERROR` | 3 | 成功 | 40 | 3 | 3945.8 | route_targeted |

合计：成功 3 网，**108 条走线，8 个过孔，总长 9542.5 mil**。

## 3. 角度合规

- 108/108 段为 H/V/45°，合规率 **100%**；无非标准角度段，无需理由说明。
- 网格 5 mil，层索引 0..5 对应实物层 [1,2,15,16,17,18]。

## 4. 失败网与原因（留待用户处理）

1. **`$1N2388`**（LED_READY_I.2 @ (3895.5,-1961.5) ↔ R1037.2 @ (3177,-1961.5)）
   - 主规划 `--max-states 1500000` → `budget`；单独重跑 `--max-states 3000000` → `unreachable`。
   - 诊断：从 R1037.2 出发，在全部 6 层、8 方向及合法过孔条件下仅能到达 **70 个网格节点**（ ix 631–647、iy 242–255 的小口袋），目标焊盘位于 ix=780，相距约 144 格。该 SMD 电阻焊盘已被其它网络的既有保护铜/焊盘包围，无 Clearance 合法出线通道。
2. **`DONE`**（J20001.19 @ (150,-2265) → U1009.17 @ (1757,-2247.7) → R1010.2 @ (3092,-1586.5)）
   - 主规划 `--max-states 1500000` → `budget`；单独重跑 `--max-states 3000000` → `unreachable`。
   - 诊断：第一段 J20001→U1009 在 3M 状态下可达；第二段 U1009→R1010 不可达——从 U1009 出发可遍历约 168 万节点（几乎全板），但始终到不了 R1010.2（ix=619, iy=329）。R1010.2 是被既有保护铜围死的 SMD 焊盘，无合法通道。
   - 主规划内的 3 轮 rip-up 重试也无法解决：`route_targeted`/`route_driver` 的 `remove_net()` 对已布通网络的保护铜直接返回（`protected` 集合不可拆），因此不能通过拆掉既有铜来给这两网让路；强行拆改会违反「固定对象零变动 / 已布通网络作保护障碍」铁律。

按手册铁律 5 与 13，这两网**标记「留待用户处理」并跳过**，不死磕、不制造混乱走线、不引入 Clearance 违规。DONE 网在板快照中已有的 8 条铜线保持原样，未作改动。

## 5. 电源网说明

GND / +5V / +VLED 未做任何处理：无 pour、无 plane、无 via-stitch、无电源网走线；不生成 `power_plan.json`。按铁律 11，电源网 Connection Error 属用户手动铺设范围，不计入本次布线失败。

## 6. 自检

- `plan.json` 为 JSON 数组，3 项；每项含 net/width=10/lines/vias/failed=false，Layer 均在 0..5，坐标全部落在 outline.bbox 内。
- 不含 GND/+5V/+VLED；不含 needs.json 之外的网络。
- 跨网最小同层线间距 24.75 mil；跨网 Clearance 违规（线-线<16 / 过孔-线<23 / 过孔-过孔<30 mil）= **0**。
- 执行纯离线：`python -I tools/routing_batch/route_targeted.py`（seeded 2170 铜对象、197 个保护网），未调用任何 EDA 接口。

## 7. 异常

- 第一次失败网重跑（`needs_retry.json`，仅 2 网）因 seed 语义变化把 ERROR 网的 13 条既有铜线当成障碍（保护网 197→198、种子 2170→2183），与首轮条件不一致，结果作废；随后用「全部 5 网排除 seed、仅重布 2 网」的等价调用重跑，确认两网仍为 unreachable。`plan.json` 仅采用首轮 3 个成功网，retry 产物 `plan_retry.json`/`plan_retry2.json` 均为空数组，未并入。
- 无其它异常。

## 8. 交付物

- `tools/routing_batch/plans/B01_SUPERVISOR/plan.json`（必需，已生成并通过自检）
- `tools/routing_batch/plans/B01_SUPERVISOR/report.md`（本文件）
- `tools/routing_batch/plans/B01_SUPERVISOR/needs.json`
- 留档：`route_run.log`、`route_retry.log`、`route_retry2.log`、`needs_retry.json`、`plan_retry.json`、`plan_retry2.json`
