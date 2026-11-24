# B04-1_CONV1 第 4 步 EDA 应用报告 —— 失败并已回滚（未达验收）

- 板名：B04-1_CONV1（uuid `57b3a17d097a9dc8`）
- 工程：74CNN-BRD（uuid `86c1d8c59be2462ebb49fab075a5c297`）
- 工作目录：`D:\Document\tempPrj\74Series-CNN`
- EDA 窗口：`f388944b-704a-43f8-8993-9f9c5edbb216`（全程有效，未断连、未卡死；EDA 4.1.105 / 连接器 v1.19.0）
- 执行时间：2026-11-24
- 结论：**plan-apply 本身成功（exit 0、reconciled=true、7 网全应用），但终版真 DRC 出现 Clearance Error=3，按 APPLY_PLAYBOOK 铁律 4 立即从 before dump 回滚该板并停止。当前 EDA 中本板已恢复至应用前几何基线（Clearance=0、固定对象零变动），未保留任何本次布线。未做有界重试（重试仅适用于 plan-apply 退出码非 0，本板不适用；且铁律 4 要求停下、不自行大改）。**

## 1. 执行链与退出码

| 步骤 | 命令要点 | 结果 |
|---|---|---|
| 备份 | `pcb dump --include-copper --out _before.json` | exit 0，116 元件，copper 2080 线 / 73 过孔 |
| 基线 DRC | `pcb drc --json --timeout 120` → `_before_drc.json` | exit 1（预期：存在违规），199 Connection Error / Clearance 0 |
| dry-run | `plan-apply --plan ... --project-uuid 86c1d8c... --layer-map 0=1,1=2,2=15,3=16,4=17,5=18 --doc 57b3a17d... --dry-run` | exit 0，`ok=true`、`linesCreated=167`、`viasCreated=6`、`linesDeleted=2`、`viasDeleted=0`、`otherNetsIntact=true` |
| 正式应用 | 同上去掉 `--dry-run` | exit 0，`ok=true`、`reconciled=true`、`passes=1`、167 线 + 6 过孔新建、2 线删除、`otherNetsIntact=true` |
| 保存 | `pcb save --doc 57b3a17d...` | exit 0，`saved: true` |
| 重载 | `doc reload 57b3a17d...` | exit 0，`saved → closed → reopened` |
| fresh dump | `pcb dump --include-copper --out _after.json` | exit 0，116 元件，copper 2244 线 / 79 过孔 |
| 原始 DRC | `pcb drc --json --timeout 120` → `_final_drc.json` | exit 1（预期：仍有违规），**181 Connection Error + 3 Clearance Error** → 触发铁律 4 |
| 回滚（写） | `pcb track-delete --ids <166 新增线>` + `pcb via-delete --ids <6 新增过孔>` + `pcb track` ×2（恢复 plan-apply 删除的 2 条 DATA5 线） | 三命令均 exit 0；166 线 / 6 过孔删除成功，`notFound=[]`、`skippedLocked=[]`；2 条 DATA5 原线按原坐标/层/线宽/网重建 |
| 回滚后保存/重载 | `pcb save` + `doc reload` | exit 0，`saved: true`、`saved → closed → reopened` |
| 回滚后验证 | `_rolledback.json` + `_rolledback_drc.json`、`_rolledback_drc2.json` | copper 2080 线 / 73 过孔；**215 Connection Error / Clearance 0**，连续两次 DRC 一致 |

> 所有 EDA 命令均显式带 `--window f388944b-...`、`--project 74CNN-BRD`，写操作带 `--doc 57b3a17d...`。未使用 autoroute / route-short / GUI 自动布线；未修改 config.inf；未铺铜、未运行 pour-rebuild。

## 2. 应用网数

- 规划目标网（7）：`C1_REQ_QSTB`、`C1_REQ_START`、`DATA3`、`DATA4`、`DATA5`、`DATA6`、`DATA7`（167 线 / 6 过孔）。
- 实际应用网数：**7 / 7**（`replaceNets` 7 项、`reconciled=true`、`passes=1`）；新增 167 线 + 6 过孔、删除 2 条既有 DATA5 线、`otherNetsIntact=true`。
- 规划 report 中标记「留待用户处理」的 `C1_ACC21`、`DATA1` 未纳入 plan.json，符合预期，未触碰。
- **但最终 DRC 不通过，以上 7 网布线已全部回滚，未留在板上。**

## 3. 应用前后 DRC 未连接点数（回滚前对比）

| 项目 | 应用前 | 应用后 | 变化 |
|---|---|---|---|
| Connection Error | 199 | 181 | **-18** |
| 信号网未连接点 | 26 | 8 | **-18（7 个目标网全部布通）** |
| 电源网未连接点（GND/+VLED/+5V） | 173 | 173 | 0（按铁律不碰） |
| **Clearance Error** | **0** | **3** | **+3 → 触发铁律 4 回滚** |

信号网细分（应用后）：仅 `C1_ACC21`=4、`DATA1`=4 残留，均为规划 report 明确标记留待用户处理的网络；7 个目标网连接错误全部归零。

## 4. Clearance 违规详情（回滚直接原因）

终版 `_final_drc.json` 中 3 条 `Clearance Error` 全部为 `Board Outline to Track`：

| 规则 | 位置 | 实测 | 要求 |
|---|---|---|---|
| copperThickness1oz | x=1060, y=-6.67, Top Layer | 8.3 mil | ≥ 11.8 mil |
| copperThickness1oz | x=1060, y=-6.67, Top Layer | 8.3 mil | ≥ 11.8 mil |
| copperThickness1oz | x=3170, y=-6.67, Top Layer | 8.3 mil | ≥ 11.8 mil |

均属 `DATA7`。根因：离线规划使用 `outline.bbox` 的 AABB 矩形近似（bbox maxY=5），而本板实际板框为非矩形（`outline.format` 报告 `unexpected-start:R`；dump 亦告警 "board outline is an AABB approximation … edge distances on a non-rectangular board are approximate"）。plan.json 中 DATA7 在 y=-13.3465 处有一条 x=1060→3170 的长横线（10 mil 线宽），在真实板框凹入处距板边仅约 8.3 mil，低于 11.8 mil 要求。基线 Clearance=0，违规由本次应用引入，故按铁律 4 回滚，未自行改坐标重试。

## 5. 固定对象零变动核对

| 核对项 | before | after | 结论 |
|---|---|---|---|
| 元件总数与全字段（116） | — | — | ✅ 完全一致 |
| silk（348） | — | — | ✅ 完全一致 |
| outline / rules | — | — | ✅ 完全一致 |
| layer 11（板框 copper）对象 | 0 | 0 | ✅ 未改动 |
| J / LED / Q / R / RP | — | — | ✅ 未改动（plan 不含其坐标/层） |

回滚后逐项复验：`_before.json` 与 `_rolledback.json` 的 components / silk / outline / rules 全等；copper 均为 **2080 线 / 73 过孔**，逐对象几何（net/layer/width/起终点、过孔 x/y/孔径）**完全一致**。回滚忠实还原备份基线。

## 6. 回滚触发与最终状态

- 回滚触发条件：**Clearance 0 → 3（>0）**，铁律 4。固定对象变动：无。
- 回滚后终态：`_rolledback_drc.json` / `_rolledback_drc2.json` 均 **Connection Error=215、Clearance=0**；连续两次 DRC 结果稳定。
- `saved: true`（回滚后已保存并重载）。
- 板框 AABB 近似告警为原有现象，非本次引入。

## 7. 异常与待主控决策事项

1. **基线 DRC 计数不一致（需主控知悉）**：应用前未先 `doc reload` 直接取 DRC 得 199（错误按焊盘位号列示，如 `J20301_53`、`U14004_13`）；回滚并经 `save → doc reload → DRC` 权威读回后为 215（错误按元素编号列示，如 `e828`），两次数值稳定但口径不同。两者的 Connection Error 均全为电源网 + 规划标记留待用户的网 + 该 7 个未布通信号网，Clearance 均为 0；**几何快照 `_before.json` 与 `_rolledback.json` 完全相同**，故该差异判为 DRC 引擎在重载前后的陈旧/口径差异，而非本代理造成的几何变化。权威基线以后重载后的 215 为准。
2. **plan-apply 退出码全程为 0**，未触发铁律 3；dry-run 的 `via-missing`/`length` mismatches 为应用前预期差异（与已成功落地的 B03-8 同类），正式应用 `reconciled=true` 后消失。
3. **未做有界重试**：用户允许的一次重试仅针对 plan-apply 退出码非 0；本板失败原因为真 DRC Clearance，且铁律 4 要求回滚并停下、不自行大改，故未拆分为单网批次重试。若主控希望处理本板，需先修正离线规划对非矩形板框的间距判定（AABB → 真实板框），再重新出规划；本报告不构成对该板继续应用的授权。
4. 未发生 EDA 断连/卡死，未调用 recover_and_open.py。

## 8. 证据路径（均在 `tools/routing_batch/applied/B04-1_CONV1/`）

- `_before.json`（应用前备份）、`_before_drc.json` / `_before_drc.err`
- `_dryrun.log`、`_apply.log`
- `_after.json`（应用后/回滚前）、`_final_drc.json` / `_final_drc.err`
- `_rb_line_ids.txt`（回滚删除的 166 线 ID）、`_rb_via_ids.txt`（回滚删除的 6 过孔 ID）
- `_rolledback.json`、`_rolledback_drc.json` / `.err`、`_rolledback_drc2.json`（回滚后权威复核）

规划与失败原因原始证据：`tools/routing_batch/plans/B04-1_CONV1/report.md`（C1_ACC21、DATA1 留待用户处理）。
