# B03-2_MEMORY 纯离线信号网布线规划报告

- 板名：B03-2_MEMORY（uuid 7f08bbdec72478d8）
- 阶段：第 3 步单板离线规划（仅本板，未处理其他 PCB）
- 工程目录：`D:\Document\tempPrj\74Series-CNN`
- 数据来源：`tools/routing_batch/data/B03-2_MEMORY.json`（阶段 1 导出的 `pcb dump --include-copper` 快照）
- 目标网来源：`tools/routing_batch/data/board_index.json` → 本板条目 `signal_nets`
- 执行方式：纯离线；**全程未访问 localhost、未运行任何连接 EDA 的 easyeda 子命令、未 kill/启动 lceda-pro、未使用 autoroute / route-short / GUI 自动布线**。

## 1. 铁律遵守情况

| 铁律 | 状态 |
|---|---|
| 严禁碰 EDA（localhost / easyeda 连接子命令 / lceda-pro 进程） | 遵守，本次仅运行 `python -I` 离线脚本 |
| 禁用自动布线（autoroute / route-short） | 遵守，仅用离线 A* 手动路径坐标 |
| 只布信号网，不铺铜/plane/via-stitch | 遵守；plan.json 仅含 5 个信号网，无电源网、无 pour |
| 固定对象零变动（J / 板框 layer11 / LED/Q/R/RP） | 遵守；plan.json 只含目标网走线坐标，不含任何元件/板框/pad 改动 |
| 走线优先 H/V/45°，单网超时即跳过 | 遵守；H/V/45° 合规率 100%，无超时网、无失败网 |

## 2. 目标网清单与来源

本板 DRC 前共有 90 条 Connection Error：GND 38、+VLED 22、+5V 14（均为电源网，交用户手动处理）；**信号网 16 条**，全部集中在下列 5 个网（与 board_index 的 `signal_nets` 完全一致，`signal_unconnected=16`）：

| 目标网 |  Pad 数 | DRC 前信号未连接点 |
|---|---|---|
| ADDR6 | 3 | 6 |
| ADDR7 | 3 | 4 |
| FC2_ADDR2 | 2 | 2 |
| FC2_ADDR3 | 2 | 2 |
| FC2_ADDR5 | 2 | 2 |
| **合计** | **12** | **16** |

`needs.json` 内容：`["ADDR6","ADDR7","FC2_ADDR2","FC2_ADDR3","FC2_ADDR5"]`

## 3. 布线来源

- 主规划命令（离线）：
  ```
  python -I tools/routing_batch/route_targeted.py \
    --board tools/routing_batch/data/B03-2_MEMORY.json \
    --needs tools/routing_batch/plans/B03-2_MEMORY/needs.json \
    --out  tools/routing_batch/plans/B03-2_MEMORY/plan.json \
    --rounds 3 --max-states 1500000
  ```
- 脚本将非目标网的已布通铜设为保护障碍：seed 1454 个铜对象、保护 108 个网络；只对上述 5 个目标网重布。
- 一次通过（pass1 0.9s），routed=5、failed=0，无需 rip-up 重排或提高 `--max-states`。
- 未使用 `route solve`（本次 5 网均需跨层/过孔，route solve 仅支持 TOP/BOTTOM 单层零过孔，不适用）。
- 运行日志留档：`tools/routing_batch/plans/B03-2_MEMORY/route_run.log`。

## 4. 每网布线统计

Layer 索引 0..5 对应物理层 [1,2,15,16,17,18]；宽度 10 mil。

| 目标网 | 走线数 | 过孔数 | 总长 (mil) | 使用层 | 布线来源 |
|---|---|---|---|---|---|
| ADDR6 | 25 | 0 | 4138.8 | L0(1) | route_targeted |
| ADDR7 | 25 | 1 | 4049.2 | L0(1), L1(2) | route_targeted |
| FC2_ADDR2 | 23 | 2 | 2984.8 | L0(1), L1(2) | route_targeted |
| FC2_ADDR3 | 18 | 3 | 2864.1 | L0(1), L1(2) | route_targeted |
| FC2_ADDR5 | 16 | 1 | 3281.8 | L0(1), L1(2) | route_targeted |
| **合计** | **107** | **7** | **17318.7** | — | — |

角度合规率：H=43、V=12、45°=52，共 **107/107 = 100% H/V/45°**；无非标准角度段（无需理由说明）。

## 5. 失败网 / 留待用户处理

**规划阶段：无失败网，5/5 目标网全部布通，plan.json 中每项 `failed=false`。**

**应用后复核（第 4 步 EDA 应用后追加）：留待用户处理的信号网 = ADDR6。**

- plan-apply 已按计划完整写入 5 网（107 线 + 7 过孔，0 删除，`reconciled=true`，`otherNetsIntact=true`），铜箔与 plan.json 完全一致。
- 但 DRC 复核显示 ADDR6 仍有 **3 个未连接点**，均为板载既有 teardrop 铜对象（非目标网 pad，plan 不负责改动这些固定/既有对象）：
  - e671 @ (2675.6, -294.79)
  - e670 @ (2694.92, -301.96)
  - e672 @ (2600.14, -296.46)
- 这 3 个 teardrop 在应用前后 DRC 中均存在且几何一致，属规划范围外的既有孤立铜形，按铁律不自行大改，**标记留待用户手动处理**（GUI 手动补齐/删除孤立 teardrop）。
- 信号网未连接点合计由应用前 **16** 下降至应用后 **3**（ADDR6 3；ADDR7/FC2_ADDR2/FC2_ADDR3/FC2_ADDR5 均归零）。
- 电源网 GND(38)/+VLED(22)/+5V(14) 仍全部留待用户手动铺铜处理，符合铁律。

## 6. 电源网处理说明

GND / +5V / +VLED 按铁律 11 全部不碰：未生成 `power_plan.json`，未铺铜、未加 power-plane / via-stitch、未造任何电源网铜或过孔。其 DRC Connection Error 属用户手动处理范围（GUI 手动铺铜），不计入 AI 布线失败。

## 7. 自检结果（全部 PASS）

1. **格式自检**：plan.json 为 JSON 数组，5 项；每项 `{"net","width":10,"lines":[{"Layer":0..5,"X1","Y1","X2","Y2"}],"vias":[[x,y]],"failed":false}` 齐全。
2. **网络白名单**：仅含 needs.json 中 5 个网，无 GND/+5V/+VLED，无重复、无越界网。
3. **板框内**：所有走线端点与过孔坐标均落在本板 `outline.bbox`（minX=-5, minY=-3233.3465, maxX=3942.0079, maxY=5）内，越界点 0。
4. **连通性**：每网走线为单一连通分量；每个 pad 焊盘中心均落在走线 9 mil 邻域内（12/12 pad 全部可达），覆盖 DRC 前 16 个信号未连接点。
5. **角度合规**：107/107 段为 H/V/45°。
6. **净空（独立复算）**：
   - 目标网在基线快照中无既有铜（lines=0, vias=0），不存在重复/残线冲突。
   - 规划走线 vs 保护网既有走线最小中心线距 **25.86 mil** ≥ 16 mil（10 mil 线宽 + 6 mil 净空），违规 0。
   - 规划过孔 vs 既有过孔最小中心距 **59.16 mil** ≥ 30 mil；vs 既有走线最小距 **26.51 mil** ≥ 23 mil，违规 0。
7. **固定对象**：plan.json 无任何元件坐标、板框（layer 11）、pad、J/LED/Q/R/RP 改动项。

## 8. 异常

无。目标网均在单网预算内完成，未触发超时跳过，无需端点对补证文件。

## 9. 交付物

- `tools/routing_batch/plans/B03-2_MEMORY/plan.json`（必需，已生成且格式正确）
- `tools/routing_batch/plans/B03-2_MEMORY/report.md`（本文件）
- `tools/routing_batch/plans/B03-2_MEMORY/needs.json`
- `tools/routing_batch/plans/B03-2_MEMORY/route_run.log`（运行留档）
- 未生成 `power_plan.json`（按铁律，电源网交用户手动处理）
