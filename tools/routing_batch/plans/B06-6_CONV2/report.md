# B06-6_CONV2 信号网离线布线规划报告

- 板名：B06-6_CONV2（uuid 55d63dec0f1ca079）
- 作业性质：第 3 步纯离线规划；**未运行任何 EDA 命令**（未访问 localhost，未执行 easyeda 子命令，未 kill/启动 lceda-pro）
- 输入：`tools/routing_batch/data/B06-6_CONV2.json`、`tools/routing_batch/data/board_index.json`
- 基线 DRC（board_index）：信号网未连接点 8，Clearance 0

## 1. 目标网清单（4 网，来自 board_index.signal_nets）

| 网名 | 焊盘数 | 说明 |
|---|---|---|
| `$5N8047` | 2 | Q21039.1 → R2.1（右侧 LED/Q/R 密集区，均 layer2） |
| `$5N8080` | 2 | Q21044.1 → R31086.1（右侧密集区，均 layer2） |
| `$5N8090` | 2 | LED_OY_PE_N.1(layer12) → Q21046.3(layer2) |
| `/B06_S08_CONV2/C2_OY3` | 3 | U8003.11 / U8004.9 / U8021.12（贯穿全板的 THT 网） |

## 2. 方法与执行

- 主命令（手册规定的纯离线命令）：
  `python -I tools/routing_batch/route_targeted.py --board tools/routing_batch/data/B06-6_CONV2.json --needs tools/routing_batch/plans/B06-6_CONV2/needs.json --out tools/routing_batch/plans/B06-6_CONV2/plan.json --rounds 3 --max-states 1500000`
  - 种子：1327 个既有铜对象，保护 128 个已布通网络；仅对 4 个目标网重布。
  - pass1：2 通 / 2 败；rip-up 第 1/2/3 轮无改善。
- 失败网加预算重试（手册允许）：
  `python -I tools/routing_batch/route_targeted.py --board ... --needs needs_retry.json --out plan_retry.json --rounds 2 --max-states 3000000`
  - 种子：1343 个对象、保护 129 网；两网均由 `FAIL:budget` 转为 `FAIL:unreachable`（全空间搜索后确认无合法路径）；重试新增 0 条走线，`plan_retry.json` 为空数组。
- 未使用 `route solve` / `route check` 补证：用户明确要求“不要运行任何 EDA 命令”，故一律不执行 easyeda 子命令。
- 未使用 autoroute / route-short / GUI 自动布线；未铺铜、未加电源过孔。

## 3. 成果统计（`plan.json`，2 网）

| 网名 | 布线来源 | 走线段数 | 过孔数 | 长度(mil) |
|---|---|---:|---:|---:|
| `/B06_S08_CONV2/C2_OY3` | route_targeted | 23 | 2 | 2720.7 |
| `$5N8080` | route_targeted | 5 | 2 | 189.9 |
| **合计** | | **28** | **4** | **2910.6** |

- 角度合规率：28/28 = **100% H/V/45°**，无非标准角度段。
- 自检（脚本校验）：JSON 数组 ✓；每项含 `net/width/lines/vias/failed` 且 `failed=false` ✓；Layer 索引 0–5 ✓；无 GND/+5V/+VLED ✓；无 needs.json 之外的网 ✓；全部坐标落在 outline.bbox `[-5,3942.01] × [-3233.35,5]` 内 ✓。

## 4. 失败网（留待用户处理）

| 网名 | 失败原因 | 诊断 |
|---|---|---|
| `$5N8047` | 首次 `budget`，加预算后 `unreachable` | Q21039.1(3497.6,-2176.6) 与 R2.1(3603,-2233) 均 layer2；焊盘被相邻网（$5N8050、$5N8049、GND、C2_MEM_NCE_W 等）铜箔/焊盘在 34–75 mil 内包围，10 mil 线宽 + 6 mil 间隙下无可行通道。 |
| `$5N8090` | 首次 `budget`，加预算后 `unreachable` | LED_OY_PE_N.1(3795.5,-1606,layer12) → Q21046.3(3535,-1645.4,layer2)；Q 侧焊盘被 $5N8072/$5N8071/GND/+VLED 等既有走线及焊盘封死，换层过孔亦无合法落点。 |

两网均按要求标记「**留待用户处理**」，未强行制造混乱走线或引入 Clearance 违规。

## 5. 电源网处理

GND / +5V / +VLED 一律未触碰：未铺铜、未做 power-plane、未加过孔、未生成 `power_plan.json`。按铁律交用户手动处理。

## 6. 固定对象与异常

- 排针 J、板框(layer 11)、LED/Q/R/RP 坐标/层/角度均未改动；plan 只含目标网的走线与过孔坐标。
- 异常提示：`/B06_S08_CONV2/C2_OY3` 在原 dump 中已有 14 段铜 + 2 过孔但仍被 DRC 判为未连接；route_targeted 从零重布生成 23 段 + 2 过孔。**旧铜不会被规划删除**，实际应用后请主控复核 DRC 是否仍有孤岛/泪滴残项（属用户手动清理范围）。
- 结论：目标 4 网，成功 2 网，失败 2 网（留待用户处理）。
