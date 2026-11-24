# B06-2_CONV2 纯离线信号网布线规划报告

- 板名：B06-2_CONV2（uuid b4821cc3c9ac1c41）
- 阶段：第 3 步单板离线规划（**只处理本板，未处理任何其他 PCB**）
- 工程目录：`D:\Document\tempPrj\74Series-CNN`
- 数据来源：`tools/routing_batch/data/B06-2_CONV2.json`（阶段 1 导出的 `pcb dump --include-copper` 快照；108 元件 / 718 焊盘 / 1039 既有走线 / 101 既有过孔）
- 目标网来源：`tools/routing_batch/data/board_index.json` 本板条目 `signal_nets`
- 基线 DRC：Connection Error 513，其中信号网未连接点 `signal_unconnected=376`，Clearance=0
- 执行方式：纯离线；**全程未访问 localhost、未运行任何连接 EDA 的 easyeda 子命令、未 kill/启动 lceda-pro、未使用 autoroute / route-short / GUI 自动布线、未运行 pcb dump/drc/save/plan-apply**。

## 1. 铁律遵守情况

| 铁律 | 状态 |
|---|---|
| 严禁碰 EDA（localhost / easyeda 连接子命令 / lceda-pro 进程） | 遵守；仅运行 `python -I` 离线脚本及本地文件读写 |
| 禁用自动布线（autoroute / route-short / GUI 自动布线） | 遵守；仅用离线 5 mil 网格 A* 计算出的手动路径坐标 |
| 只布信号网，不铺铜 / plane / via-stitch | 遵守；plan.json 仅含目标信号网，无电源网、无 pour |
| 固定对象零变动（J / 板框 layer11 / LED/Q/R/RP） | 遵守；plan.json 只有目标网走线/过线坐标，不含任何元件/焊盘/板框改动 |
| 走线优先 H/V/45° | 遵守；1868/1868 段全部为标准角度（100%），无需非标准角度理由 |
| 单网超时跳过、标记「留待用户处理」 | 遵守；5 个 budget 失败网、68 个 unreachable 失败网均标记交用户处理，未死磕、未制造混乱走线 |

## 2. 目标网清单与来源

- 目标网总数：**137**（与 board_index 的 `signal_nets` 完全一致，无增删、无重复）；对应信号未连接点 376。
- 构成：`$5N7929` 等 5 个局部网、`/B06_S08_CONV2/C2_*` 系列 126 个卷积密集网、`C2_ACC31`、`DATA1/2/3/4/7`。
- `needs.json` 为上述 137 个网名的 JSON 数组，由 board_index 原样导出。

## 3. 布线来源与运行过程

主规划命令（纯离线，最终采用 `--rounds 0`）：

```
python -I tools/routing_batch/route_targeted.py \
  --board tools/routing_batch/data/B06-2_CONV2.json \
  --needs tools/routing_batch/plans/B06-2_CONV2/needs.json \
  --out  tools/routing_batch/plans/B06-2_CONV2/plan.json \
  --rounds 0 --max-states 1500000
```

- 脚本将「非目标网的已布通铜」设为保护障碍：seed 1140 个铜对象、保护 86 个网络，只对上述 137 个目标网重布。
- pass1 结果：1785.4s，routed=64、failed=73。plan.json 由 `dump_plan` 直接产出，64 项。
- 曾按手册先以 `--rounds 3` 运行：pass1 routed=64 / failed=73；rip-up round 1 曾把 plan 提升到 77 网（failed=60），但后台任务在 round 2 期间被运行环境强制终止（exit 137），该进程**在 dump_plan 之前**死亡，未留下可提取的 plan.json。其运行日志留档于 `route_run_rounds3_partial.log`。为交付确定性产物，改用 `--rounds 0` 完整重跑并成功落盘。
- 未使用 `easyeda pcb route solve`：本板目标网大多需跨层/过孔，而 route solve 仅支持 TOP/BOTTOM 单层零过孔，覆盖不到；且全部 137 网均由离线 A* 处理，无需端点对补证。
- 运行日志：`tools/routing_batch/plans/B06-2_CONV2/route_run.log`（最终 pass1 运行）、`route_run_rounds3_partial.log`（被终止的 rounds=3 试验）。

## 4. 布线统计（plan.json）

Layer 索引 0..5 对应物理层 [1,2,15,16,17,18]；线宽 10 mil。

| 指标 | 数值 |
|---|---|
| 成功布线网数 | **64 / 137**（46.7%） |
| 走线段总数 | **1868** |
| 过孔总数 | **297** |
| 走线总长 | **283325.1 mil** |
| 单网走线数范围 | 5 ~ 61 |
| 单网过孔数范围 | 0 ~ 14 |
| 最长网 | `/B06_S08_CONV2/C2_A1_7`（55 段 / 14 过孔 / 11791.4 mil） |

角度合规：**H=562、V=417、45°=889，共 1868/1868 = 100% H/V/45°**；无非标准角度段。

64 个成功网：
`$5N` 无；`/B06_S08_CONV2/C2_A0_0`~`C2_A0_7`、`C2_A0_D0`~`C2_A0_D7`、`C2_A1_0`、`C2_A1_3`~`C2_A1_7`、`C2_A1_D0`~`C2_A1_D7`、`C2_A_LAT4`~`C2_A_LAT7`、`C2_B0_0`、`C2_B0_4`、`C2_B0_6`、`C2_B0_7`、`C2_B0_D0`~`C2_B0_D2`、`C2_B0_D4`~`C2_B0_D7`、`C2_B1_D0`、`C2_B1_D1`、`C2_B1_D4`~`C2_B1_D7`、`C2_BM2`、`C2_P1_10`、`C2_P1_2`、`C2_S12_2`、`C2_S12_3`、`C2_S12_C0`~`C2_S12_C2`、`DATA1`、`DATA2`、`DATA3`、`DATA4`、`DATA7`。
（完整精确清单即 plan.json 中 64 项的 `net` 字段。）

## 5. 失败网 / 留待用户处理（共 73 个）

全部标记「**留待用户处理**」，未写入 plan.json，未引入任何绕行/混乱走线或 Clearance 违规。

### 5.1 budget 失败（5 个，单网 1.5M 状态预算耗尽）
`$5N7929`、`$5N8062`、`$5N8101`、`$5N8136`、`/B06_S08_CONV2/C2_A_LAT2`

### 5.2 unreachable（68 个，密集卷积网在净空/过孔约束下无可行通道；后期网受前序网累积拥塞影响）
`$5N8105`,
`/B06_S08_CONV2/C2_A1_1`、`/B06_S08_CONV2/C2_A1_2`,
`/B06_S08_CONV2/C2_B0_1`、`/B06_S08_CONV2/C2_B0_2`、`/B06_S08_CONV2/C2_B0_3`、`/B06_S08_CONV2/C2_B0_5`、`/B06_S08_CONV2/C2_B0_D3`,
`/B06_S08_CONV2/C2_B1_0`、`/B06_S08_CONV2/C2_B1_1`、`/B06_S08_CONV2/C2_B1_2`、`/B06_S08_CONV2/C2_B1_3`、`/B06_S08_CONV2/C2_B1_4`、`/B06_S08_CONV2/C2_B1_5`、`/B06_S08_CONV2/C2_B1_6`、`/B06_S08_CONV2/C2_B1_7`、`/B06_S08_CONV2/C2_B1_D2`、`/B06_S08_CONV2/C2_B1_D3`、`/B06_S08_CONV2/C2_BM3`,
`/B06_S08_CONV2/C2_B_LAT0`~`C2_B_LAT7`,
`/B06_S08_CONV2/C2_P1_11`~`C2_P1_14`、`/B06_S08_CONV2/C2_P1_3`~`C2_P1_9`,
`/B06_S08_CONV2/C2_P2_10`~`C2_P2_14`、`/B06_S08_CONV2/C2_P2_2`~`C2_P2_9`,
`/B06_S08_CONV2/C2_S12_4`~`C2_S12_15`,
`/B06_S08_CONV2/C2_S34_0`~`C2_S34_3`,
`C2_ACC31`

说明：本板为高密度卷积网板（同类历史板 B04-2 曾因官方 router 对密集网超时而结案）。上述未布通网集中在大跨度总线与局部 Q/R 模块，offline 5 mil 网格在 6 层净空/过孔约束下未能找到合法通道；按铁律 13 不制造混乱走线，交用户在 EDA GUI 手动补布。

## 6. 电源网处理说明

GND / +5V / +VLED 按铁律 11 全部不碰：未生成 `power_plan.json`，未铺铜、未加 power-plane / via-stitch、未造任何电源网铜或过孔。其 DRC Connection Error 属用户手动处理范围（GUI 手动铺铜），不计入 AI 布线失败。

## 7. 自检结果（独立脚本复算，全部 PASS）

1. **格式**：plan.json 为 JSON 数组，64 项；每项 `{"net","width":10,"lines":[{"Layer":0..5,"X1","Y1","X2","Y2"}],"vias":[[x,y]],"failed":false}` 齐全；格式违规 0、重复网 0。
2. **网络白名单**：仅含 needs.json 中的网；无 GND/+5V/+VLED；无越界网。
3. **板框内**：所有走线端点与过孔坐标均落在本板 `outline.bbox`（minX=-5, minY=-3233.3465, maxX=3942.0079, maxY=5）内，越界点 0。
4. **可达性**：所有目标网 pad 焊盘中心均落在本网走线 8 mil 邻域内（未可达 pad 0）。
5. **角度**：1868/1868 段为 H/V/45°（100%）。
6. **净空（独立复算）**：
   - 规划走线 vs 保护网既有走线最小中心线距 **20.00 mil** ≥ 16 mil（10 mil 线宽 + 6 mil 净空），违规 0。
   - 规划走线 vs 规划走线（不同网）最小中心线距 **20.00 mil** ≥ 16 mil，违规 0。
   - 规划过孔 vs 既有过孔最小中心距 **33.54 mil** ≥ 30 mil；vs 既有走线最小距 **28.28 mil** ≥ 23 mil，违规 0。
7. **固定对象**：plan.json 无任何元件坐标、板框（layer 11）、pad、J/LED/Q/R/RP 改动项。

## 8. 异常

1. 按手册以 `--rounds 3` 首次运行时，rip-up round 1 曾把可布网数从 64 提升到 77（failed 60）；但后台进程在 round 2 期间被运行环境强制终止（exit 137），且终止发生在 `dump_plan` 之前，未产生可归档的 plan.json，此 77 网结果不可复用。故最终以 `--rounds 0` 完整重跑交付确定性的 64 网方案。日志两份均留档。
2. 5 个 budget 失败网理论上可用更大 `--max-states` 重试，但受本板整体拥塞与其余下 68 个 unreachable 网相同的通道限制，且单网预算已达 1.5M 状态，按铁律 13 不再死磕，统一交用户手动处理。
3. 未生成端点对补证文件（route solve 不适用于本板跨层网）。

## 9. 交付物

- `tools/routing_batch/plans/B06-2_CONV2/plan.json`（必需，已生成且格式正确）
- `tools/routing_batch/plans/B06-2_CONV2/report.md`（本文件）
- `tools/routing_batch/plans/B06-2_CONV2/needs.json`（137 个目标网）
- `tools/routing_batch/plans/B06-2_CONV2/route_run.log`（最终 pass1 运行留档）
- `tools/routing_batch/plans/B06-2_CONV2/route_run_rounds3_partial.log`（被终止的 rounds=3 试验留档）
- 未生成 `power_plan.json`（按铁律，电源网交用户手动处理）
