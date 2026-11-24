# B04-3_CONV1 第 4 步 EDA 应用报告 —— 修正后重试（成功）

- 板名：B04-3_CONV1（uuid `63e51bbf27830514`）
- 工程：74CNN-BRD（uuid `86c1d8c59be2462ebb49fab075a5c297`）
- 工作目录：`D:\Document\tempPrj\74Series-CNN`
- EDA 窗口：`f388944b-704a-43f8-8993-9f9c5edbb216`（全程在线，未断连、未卡死，未调用 recover_and_open.py）
- 执行时间：2026-11-24
- 规划文件：`tools/routing_batch/plans/B04-3_CONV1/plan_fixed.json`（按手册优先选用，未使用原始 plan.json）
- 结论：**正式 plan-apply 退出码 0，`ok=true`、`reconciled=true`、passes=1、0 mismatches；已 save（saved=true）、doc reload、fresh dump、终版 DRC。Clearance=0，固定对象全部未改动，应用 65 网。本板重试成功并已保存。**

## 1. 应用前自检与备份

| 项目 | 结果 |
|---|---|
| `python -I .../_selfcheck/check_plan2.py <plan_fixed.json>` | `RESULT: PASS`；65 网；共线重叠对 **0**（原 plan.json 的 3 处重叠已清零） |
| 备份 dump | `_before_retry.json`：111 元件、**1168 线 / 46 过孔**，与主控 rip-up + 基线 plan 还原后的现场及原 `_before.json` 完全一致（保留原 `_before.json` 未覆盖） |
| 基线 DRC | `_before_retry_drc.json`：exit 1（预期：存在违规）；**392 Connection Error**（254 信号 + 138 电源），**Clearance 0**；无 Board Outline to Track 违规 |

> 所有 EDA 命令均显式带 `--window f388944b-...`、`--project 74CNN-BRD`，写操作带 `--doc 63e51bbf27830514`。未使用 autoroute / route-short / GUI 自动布线；未修改 config.inf；未铺铜、未运行 pour-rebuild。

## 2. 执行链与退出码

| 步骤 | 命令要点 | 结果 |
|---|---|---|
| dry-run | `plan-apply --plan plan_fixed.json --project-uuid 86c1d8c... --layer-map 0=1,1=2,2=15,3=16,4=17,5=18 --dry-run` | **exit 0**，`ok=true`、`dryRun=true`、`replaceNets=65`、`linesCreated=1932`、`viasCreated=293`、`linesDeleted=14`、`viasDeleted=0`、`otherNetsIntact=true`；512 项为应用前预期差异（via-missing / length） |
| 正式应用 | 同上去掉 `--dry-run` | **exit 0**，`ok=true`、`reconciled=true`、**passes=1**、65 网、`linesCreated=1932`、`viasCreated=293`、`linesDeleted=14`、`viasDeleted=0`、`leftoverSweeps=0`、`otherNetsIntact=true`、**mismatches=0** |
| 保存 | `pcb save` | **exit 0**，`ok=true`、`saved=true`（seq 6245） |
| 重载 | `doc reload 63e51bbf...` | **exit 0**，`✓ reloaded pcb`（saved → closed → reopened） |
| fresh dump | `pcb dump --include-copper --out _after_retry.json` | exit 0；111 元件、**3091 线 / 339 过孔**（净增 +1923 线 / +293 过孔） |
| 终版 DRC | `pcb drc --json --timeout 120` → `_final_retry_drc.json` | exit 1（预期：仍有违规）；**239 Connection Error**、**Clearance 0** |

## 3. 应用网数

- 自检确认 65 网、0 共线重叠。
- dry-run 与正式应用均为 **65 网全部纳入**（`replaceNets=65`），正式应用对账通过、0 mismatch、`reconciled=true`。
- 规划 report 中「留待用户处理」的 34 网未纳入 plan，未触碰。
- 离线复核：终版 dump 中 65 个目标网**全部有铜**（65/65）。

## 4. DRC 未连接点数

| 项目 | 应用前（基线） | 应用后（终版） | 变化 |
|---|---:|---:|---:|
| Connection Error 合计 | **392** | **239** | **-153** |
| ├ 信号网未连接点 | 254 | **101** | -153 |
| └ 电源网未连接点（GND 85 / +5V 29 / +VLED 24） | 138 | 138 | 0（按铁律不碰） |
| **Clearance Error** | **0** | **0** | 0 |
| Board Outline to Track | 0 | 0 | 0 |

DRC exit 1 由残余 Connection Error 所致，属预期；Clearance 始终为 0，未触发铁律 4。

## 5. 固定对象核对（铁律 4）

- 元件：前后均 **111** 个，`primitiveId` 集合一致，逐对象全字段（designator / device / layer / x / y / rotation / bbox / pads / locked）**0 处变化**，含排针 J20303 及全部 LED/Q/R/RP。
- 板框 `outline` 前后完全一致；铜层使用仅 1/2/15/16/17/18，**layer 11 无任何走线/过孔变动**。
- pours / poured / regions / fills 前后均为 0（未铺铜、未 pour-rebuild）。
- 离线逐对象对账：非目标网铜对象前后完全一致（**1154 线 / 46 过孔，逐项 key 全等**），与 plan-apply 的 `otherNetsIntact=true` 一致。
- 结论：**无排针 J / 板框(layer 11) / LED/Q/R/RP 被改动**，无需回滚。

## 6. 异常与说明

1. 正式 plan-apply 耗时约 45–50 分钟（big board，1932 线 / 293 过孔，1 pass 但 read-back 比对慢）；期间 EDA 心跳持续、lceda-pro CPU 持续攀升，非断连/卡死，未启用铁律 5。
2. 终版 DRC 仍有 239 个 Connection Error：其中 138 为电源网（GND/+5V/+VLED，按铁律不碰），101 为信号网残余（规划 report 标记「留待用户处理」的 34 网及相关未连接点）。本板 plan 目标仅是 65 网，未要求清零全部未连接点。
3. 未保存风险已消除：save 返回 `saved=true`，并已 doc reload + fresh dump + 终版 DRC 取证。
4. 未追加任何其他 PCB；未发生断连；未修改 config.inf。

## 7. 证据路径（均在 `tools/routing_batch/applied/B04-3_CONV1/`）

- `_selfcheck_fixed.txt`（plan_fixed 自检 RESULT: PASS）
- `_before_retry.json` / `_before_retry_dump.err`（本轮备份，原 `_before.json` 保留）
- `_before_retry_drc.json` / `_before_retry_drc.err`（基线 DRC）
- `_dryrun_retry.log`（dry-run 输出）
- `_apply_retry.log` / `_apply_retry.exit`（正式应用输出与退出码 0）
- `_after_retry.json` / `_after_retry_dump.err`（reload 后 fresh dump）
- `_final_retry_drc.json` / `_final_retry_drc.err`（终版 DRC）
- `_RETRY_REPORT.md`（本报告；原 `_REPORT.md` 为首次失败记录，未覆盖）
