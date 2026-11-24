# B03-2_MEMORY 第 4 步 EDA 应用报告

- 板名：B03-2_MEMORY（uuid `7f08bbdec72478d8`）
- 工程：74CNN-BRD（uuid `86c1d8c59be2462ebb49fab075a5c297`）
- 工作目录：`D:\Document\tempPrj\74Series-CNN`
- EDA 窗口：`36fc9ca0-bd1d-41fa-977e-35bbf7a7fe2c`（全程有效，未断连、未卡死）
- 执行时间：2026-11-24
- 严格按 `tools/routing_batch/APPLY_PLAYBOOK.md` 铁律执行；未使用 autoroute / route-short / GUI 自动布线；未修改 config.inf；未铺铜、未运行 pour-rebuild。

## 1. 执行链与退出码

| 步骤 | 命令要点 | 结果 |
|---|---|---|
| 备份 | `pcb dump --include-copper --out _before.json` | ✅ exit 0，92 元件，copper 1387 线 / 67 过孔 |
| 基线 DRC | `pcb drc --json --timeout 120` → `_before_drc.json` | exit 1（预期：存在违规），90 条 Connection Error |
| dry-run | `plan-apply --plan ... --layer-map 0=1,1=2,2=15,3=16,4=17,5=18 --dry-run` | ✅ exit 0，`linesCreated=107`、`viasCreated=7`、`linesDeleted=0`、`viasDeleted=0`、`otherNetsIntact=true` |
| 正式应用 | 同上去掉 `--dry-run` | ✅ exit 0，`ok=true`、`reconciled=true`、`passes=1`、107 线 + 7 过孔、0 删除、`otherNetsIntact=true` |
| 保存 | `pcb save --doc 7f08bbdec72478d8` | ✅ exit 0，`saved: true` |
| 重载 | `doc reload 7f08bbdec72478d8` | ✅ exit 0，`saved → closed → reopened` |
| fresh dump | `pcb dump --include-copper --out _after.json` | ✅ exit 0，copper 1494 线 / 74 过孔 |
| 原始 DRC | `pcb drc --json --timeout 120` → `_final_drc.json` | exit 1（预期：仍有电源网违规），77 条 Connection Error |

> 注：所有 EDA 命令均显式带 `--window 36fc9ca0-...`、`--project 74CNN-BRD`，写操作带 `--doc 7f08bbdec72478d8`；plan-apply 显式传 `--project-uuid 86c1d8c...` 与完整 `--layer-map`（CLI 默认 `0=1,1=2,2=16` 会漏内层，已覆盖）。

## 2. 应用网数

- 规划目标网（5）：`ADDR6`、`ADDR7`、`FC2_ADDR2`、`FC2_ADDR3`、`FC2_ADDR5`
- 实际应用网数：**5 / 5**（`replaceNets` 全列，`reconciled=true`）
- 新增走线 **107** 条（ADDR6 25 / ADDR7 25 / FC2_ADDR2 23 / FC2_ADDR3 18 / FC2_ADDR5 16），新增过孔 **7** 个（FC2_ADDR3 3 / FC2_ADDR2 2 / ADDR7 1 / FC2_ADDR5 1）
- 删除走线 0、删除过孔 0；规划 report 的「每网布线统计」与实际新增数量逐项吻合。

## 3. DRC 前后未连接点数

| 项目 | 应用前 | 应用后 | 变化 |
|---|---|---|---|
| Connection Error 总数 | 90 | 77 | **-13** |
| **信号网未连接点** | **16** | **3** | **-13（下降）** |
| 电源网未连接点（GND/+VLED/+5V） | 74 | 74 | 0（按铁律不碰） |

信号网细分：

| 网 | 前 | 后 |
|---|---|---|
| ADDR6 | 6 | **3** |
| ADDR7 | 4 | 0 |
| FC2_ADDR2 | 2 | 0 |
| FC2_ADDR3 | 2 | 0 |
| FC2_ADDR5 | 2 | 0 |

**剩余网（留待用户处理）**：`ADDR6` 仍有 3 个未连接点，均为板载既有 teardrop 孤立铜对象（非目标网 pad）：
- e671 @ (2675.6, -294.79)
- e670 @ (2694.92, -301.96)
- e672 @ (2600.14, -296.46)

这 3 个对象在应用前后 DRC 中几何一致、非本次新增，不属 plan 负责范围，按铁律不自行大改，已在 `tools/routing_batch/plans/B03-2_MEMORY/report.md` 第 5 节明确标记**留待用户手动处理**。

## 4. Clearance

- **Clearance = 0**：`_before_drc.json` 与 `_final_drc.json` 的全部违规均为 `Connection Error`；DRC 输出中 `clearance` 关键字出现 0 次，无 `Clearance Error` / `Clearance Violation` 类违规。
- 未触发铁律 4 回滚条件。

## 5. 固定对象零变动核对（before vs after 逐对象对比）

| 核对项 | before | after | 结论 |
|---|---|---|---|
| 元件总数 | 92 | 92 | ✅ 无增删 |
| 元件几何/字段（designator/x/y/rotation/layer/pads）逐对象 canon 对比 | — | — | ✅ **0 个元件变动** |
| J / LED / Q / R / RP 类元件（83 个） | — | — | ✅ **0 个变动** |
| 板框 outline（bbox minX=-5,minY=-3233.3465,maxX=3942.0079,maxY=5） | 一致 | 一致 | ✅ 未改动（layer 11 未触碰） |
| 丝印 silk | 277 条 | 277 条 | ✅ 逐对象一致 |
| 非目标网铜（lines/vias 按对象 canon 集合对比） | — | — | ✅ **移除 0、新增 0** |
| 目标网铜变化 | — | — | 仅新增规划的 107 线 + 7 过孔；0 删除 |
| arc / pour / region / fill | 0 | 0 | ✅ 未铺铜 |

**固定对象零变动确认通过。**

## 6. saved 状态

- `pcb save` 返回 `saved: true`（exit 0），随后 `doc reload` 成功（saved → closed → reopened），fresh dump 反映新增铜箔。为权威已保存状态。

## 7. 异常

- **EDA 连接**：全程正常，无 `windows=[]`、无命令无响应；未触发 recover_and_open.py。
- **staleRisk 提示**：plan-apply 输出出现两次 `staleRisk: PCB was mutated by pcb.via.create since the last reload`（因本命令刚改铜、尚未 reload 时的预期提示）；已按手册 save + doc reload 处理，fresh dump 与 DRC 均为权威结果，非异常。
- **回滚条件**：Clearance=0、固定对象零变动、退出码全为 0（DRC exit 1 仅表示仍有违规而非命令失败），**未触发回滚**。
- **dry-run mismatches**：dry-run 阶段的 length/via-missing mismatches 属应用前预期（网尚未布线）；正式应用 `reconciled=true` 后消失。
- 其他异常：无。

## 8. 证据路径

- 备份：`tools/routing_batch/applied/B03-2_MEMORY/_before.json`
- 基线 DRC：`tools/routing_batch/applied/B03-2_MEMORY/_before_drc.json`
- dry-run 日志：`tools/routing_batch/applied/B03-2_MEMORY/_dryrun.log`
- 正式应用日志：`tools/routing_batch/applied/B03-2_MEMORY/_apply.log`
- fresh dump：`tools/routing_batch/applied/B03-2_MEMORY/_after.json`
- 最终原始 DRC：`tools/routing_batch/applied/B03-2_MEMORY/_final_drc.json`（stderr：`_final_drc.err`）
- 规划报告（已标注 ADDR6 留待用户处理）：`tools/routing_batch/plans/B03-2_MEMORY/report.md`
- 本报告：`tools/routing_batch/applied/B03-2_MEMORY/_REPORT.md`
