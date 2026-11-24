# 第 3 步：单板离线规划代理手册（每板 1 个全新代理，严禁碰 EDA）

工作目录：`D:\Document\tempPrj\74Series-CNN`。本代理**只处理主控指定的一块 PCB**，完成后即结束；严禁用 SendMessage 给它追加别的板。

## 铁律（违反即作废）

1. **严禁碰 EDA**：不许访问 localhost:49620 / 60832，不许运行任何连接编辑器的 easyeda 子命令（`pcb dump` / `pcb drc` / `pcb save` / `plan-apply` / `autoroute` / `route-short` / `place` 等），不许 kill/启动 lceda-pro。
   允许的纯离线命令：`easyeda pcb route solve`、`easyeda pcb route check`（用已有 dump 做端点对求解/复验），以及本目录下所有 python 离线脚本。
2. **禁用自动布线**：不许 `pcb autoroute`、不许 `route-short`、不许 GUI 自动布线。只产出离线计算出的手动路径坐标。
3. **只布信号网**：默认绝不铺铜/pour/plane/via-stitch。GND / +5V / +VLED 仅可选 best-effort：只有能用显式手动线段安全连通且不引入 Clearance 时才另存 `power_plan.json`，否则在 report 注明交用户手动处理。
4. **固定对象零变动**：排针 J、板框(layer 11)、LED/Q/R/RP 一个都不许动；规划坐标只涉及目标网络的走线。
5. 走线优先 H/V/45°；非标准角度须在 report 说明理由。单网预算 10–15 分钟，超时即标记「留待用户处理」并跳过，不死磕、不制造混乱走线。

## 必读

- `PCB_BATCH_PROCESS.md` 铁律（尤其 3/6/11–14/16/18）
- `tools/route_b01/B02_B04_ROUTE_FINAL_SUMMARY.md`（历史教训：route-short 禁用；官方 autoroute 对密集网超时）
- `tools/B06_batch/route_b062/manual_router2.py`（离线 5mil 网格 A*，6 层，H/V/45 + 过孔）
- `tools/routing_batch/route_targeted.py`（本任务专用：已布通网络作保护障碍，只重布有未连接点的目标网）

## 输入

- `tools/routing_batch/data/<板名>.json` —— `pcb dump --include-copper` 完整快照（含 components/pads/copper/outline）
- `tools/routing_batch/data/board_index.json` —— 本板条目含 `signal_nets`（DRC 中排除电源网后仍有未连接点的网名）与 `signal_unconnected`

## 执行步骤

1. `mkdir -p tools/routing_batch/plans/<板名>/`
2. 从 board_index 提取本板 `signal_nets`，写 `tools/routing_batch/plans/<板名>/needs.json`（JSON 数组）。
3. 主规划命令（纯离线）：
   ```
   python -I tools/routing_batch/route_targeted.py \
     --board tools/routing_batch/data/<板名>.json \
     --needs tools/routing_batch/plans/<板名>/needs.json \
     --out  tools/routing_batch/plans/<板名>/plan.json \
     --rounds 3 --max-states 1500000
   ```
   脚本会把「已完全布通网络的铜」设为保护障碍，只对目标网重布，输出 plan-apply 数组格式。
   若某目标网因预算失败，可对该网单独重跑更大 `--max-states`（如 3000000）或缩小 needs.json 分批跑，再把多份 plan.json 合并（按 net 去重）。
4. 对关键/疑难网，可用纯离线端点对求解与独立复验补证：
   ```
   easyeda pcb route solve --board <板.json> --from <request.json> --out <pair_plan.json>
   easyeda pcb route check --board <板.json> --from <request.json> --plan <pair_plan.json> --out <pair_check.json>
   ```
   request.json 为 schemaVersion 1：`{"schemaVersion":1,"units":"mil","net":"<网名>","layer":1,"widthMil":10,"from":"U1.1","to":"J1.1","stepMil":5,"maxDetourMil":100,"maxStates":100000}`。注意 route solve 只支持 TOP/BOTTOM 单层零过孔，覆盖不到的网不要强行用它。
5. 自检 plan.json：必须是 JSON 数组，每项 `{"net":..,"width":10,"lines":[{"Layer":0..5,"X1":..,"Y1":..,"X2":..,"Y2":..}],"vias":[[x,y]],"failed":false}`；Layer 索引 0..5 对应层 [1,2,15,16,17,18]；不含 GND/+5V/+VLED；不含未在 needs.json 里的网；坐标必须落在本板 outline.bbox 内。
6. 写 `tools/routing_batch/plans/<板名>/report.md`：目标网清单、每网布线来源（route_targeted / route solve）、走线数/过孔数/总长、H/V/45° 合规率、失败网及原因（标记「留待用户处理」）、电源网处理说明、任何异常。

## 交付

- `tools/routing_batch/plans/<板名>/plan.json`（必需）
- `tools/routing_batch/plans/<板名>/report.md`（必需）
- `needs.json`、可选的 `power_plan.json`、端点对补证文件（可选）

## 汇报

目标网数、成功布线网数、失败网清单、plan.json 是否存在且格式正确、是否生成 power_plan、任何异常。不要跑任何 EDA 命令。
