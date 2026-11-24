# B03-8_MEMORY 第 4 步 EDA 应用报告

- 板名：B03-8_MEMORY（PCB16，uuid `c03b63553aa7180b`）
- 工程：74CNN-BRD（uuid `86c1d8c59be2462ebb49fab075a5c297`）
- 工作目录：`D:\Document\tempPrj\74Series-CNN`
- EDA 窗口：`f388944b-704a-43f8-8993-9f9c5edbb216`（全程有效，未断连、未卡死；EDA 4.1.105 / 连接器 v1.19.0）
- 执行时间：2026-11-24
- 严格按 `tools/routing_batch/APPLY_PLAYBOOK.md` 铁律执行；未使用 autoroute / route-short / GUI 自动布线；未修改 config.inf；未铺铜、未运行 pour-rebuild。
- plan-apply 显式传 `--project-uuid 86c1d8c...` 与完整 `--layer-map 0=1,1=2,2=15,3=16,4=17,5=18`（CLI 默认 `0=1,1=2,2=16` 会漏内层）；本板全部走线用 Layer 0 → EDA 层 1（TOP）。

## 1. 执行链与退出码

| 步骤 | 命令要点 | 结果 |
|---|---|---|
| 备份 | `pcb dump --include-copper --out _before.json` | ✅ exit 0，87 元件，copper 841 线 / 50 过孔 |
| 基线 DRC | `pcb drc --json --timeout 120` → `_before_drc.json` | exit 1（预期：存在违规），62 条 Connection Error |
| dry-run | `plan-apply --plan ... --layer-map 0=1,1=2,2=15,3=16,4=17,5=18 --dry-run` | ✅ exit 0，`linesCreated=8`、`viasCreated=0`、`linesDeleted=0`、`viasDeleted=0`、`otherNetsIntact=true` |
| 正式应用 | 同上去掉 `--dry-run` | ✅ exit 0，`ok=true`、`reconciled=true`、`passes=1`、8 线 + 0 过孔、0 删除、`otherNetsIntact=true` |
| 保存 | `pcb save --doc c03b63553aa7180b` | ✅ exit 0，`saved: true` |
| 重载 | `doc reload c03b63553aa7180b` | ✅ exit 0，`saved → closed → reopened` |
| fresh dump | `pcb dump --include-copper --out _after.json` | ✅ exit 0，copper 849 线 / 50 过孔 |
| 原始 DRC | `pcb drc --json --timeout 120` → `_final_drc.json` | exit 1（预期：仍有电源网违规），60 条 Connection Error |

> 所有 EDA 命令均显式带 `--window f388944b-...`、`--project 74CNN-BRD`，写操作带 `--doc c03b63553aa7180b`。

## 2. 应用网数

- 规划目标网（1）：`POOL2_OUT_ADDR7`
- 实际应用网数：**1 / 1**（`replaceNets=["POOL2_OUT_ADDR7"]`，`reconciled=true`）
- 新增走线 **8** 条（全部 Layer 0 → EDA 层 1/TOP，线宽 10 mil，总长约 1192.1 mil），新增过孔 **0** 个
- 删除走线 0、删除过孔 0；fresh dump 中新增铜的几何（起终点/层/线宽）与 plan.json 8 段逐项完全一致；规划 report 的「8 段 / 0 过孔 / 全 TOP」与实际吻合。

## 3. DRC 前后未连接点数

| 项目 | 应用前 | 应用后 | 变化 |
|---|---|---|---|
| Connection Error 总数 | 62 | 60 | **-2** |
| **信号网未连接点** | **2** | **0** | **-2（下降，全部消除）** |
| 电源网未连接点（GND/+VLED/+5V） | 60 | 60 | 0（按铁律不碰） |

信号网细分：

| 网 | 前 | 后 |
|---|---|---|
| POOL2_OUT_ADDR7 | 2（J20208_64 @ 47.07,-75.04；U4053_9 @ 1030,-570.9） | **0** |

**剩余网（留待用户处理）**：无剩余信号网。应用后 60 条 Connection Error 全部为电源网——GND **29**、+VLED **22**、+5V **9**；按铁律 AI 不碰电源网（未铺铜 / 未建 plane / 未做过孔缝合），已在 `tools/routing_batch/plans/B03-8_MEMORY/report.md` 第八节明确标记**留待用户在 EDA GUI 手动铺铜处理**。

## 4. Clearance

- **Clearance = 0**：`_before_drc.json` 与 `_final_drc.json` 的全部违规均为 `Connection Error`（DRC 输出中 `clearance` 类违规 0 条），无 `Clearance Error` / `Clearance Violation`。
- 未触发铁律 4 回滚条件。

## 5. 固定对象零变动核对（before vs after 逐对象对比）

| 核对项 | before | after | 结论 |
|---|---|---|---|
| 元件总数 | 87 | 87 | ✅ 无增删 |
| 元件几何/字段（designator/x/y/rotation/layer/bbox/pads）逐对象 canon 对比 | — | — | ✅ **0 个元件变动** |
| J / LED / Q / R / RP（及 U 等全部器件，共 87 个） | — | — | ✅ **0 个变动** |
| 板框 outline（bbox minX=-5, minY=-3238.3465, maxX=3942.0079, maxY=0） | 一致 | 一致 | ✅ 未改动（layer 11 未触碰） |
| 丝印 silk | 262 条 | 262 条 | ✅ 逐对象一致（移除 0 / 新增 0） |
| 非目标网铜（lines/vias 按对象 canon 集合对比） | — | — | ✅ **移除 0、新增 0** |
| 目标网铜变化 | 0 线 / 0 过孔 | 8 线 / 0 过孔 | 仅新增规划的 8 线；0 删除；层/线宽/几何与 plan 完全一致 |
| arc / pour / poured / region / fill | 0 | 0 | ✅ 未铺铜 |

**固定对象零变动确认通过。**

## 6. saved 状态

- `pcb save` 返回 `saved: true`（exit 0），随后 `doc reload` 成功（saved → closed → reopened），fresh dump 反映新增的 8 条铜线。为权威已保存状态，**saved: true**。

## 7. 异常

- **EDA 连接**：全程正常，无 `windows=[]`、无命令无响应；未触发 `recover_and_open.py`，未使用旧窗口硬跑。
- **staleRisk 提示**：plan-apply 输出出现两次 `staleRisk: PCB was mutated by pcb.line.create / pcb.via.create since the last reload`（因刚改铜、尚未 reload 的预期提示）；已按手册 save + doc reload 处理，fresh dump 与 DRC 均为权威结果，非异常。
- **回滚条件**：Clearance=0、固定对象零变动、plan-apply/dump/save/reload 退出码全为 0（DRC exit 1 仅表示仍有违规而非命令失败），**未触发回滚**。
- **dry-run mismatches**：dry-run 阶段的 length mismatch（expectedMil 1192.1）属应用前预期（目标网尚无铜）；正式应用 `reconciled=true` 后消失。
- **板框 AABB 近似提示**：dump 报告 outline 为 AABB 近似（连接器返回格式 `unexpected-start:R`），此提示在 before/after 两次 dump 中一致，为平台既有特性，非本次引入。
- 其他异常：无。

## 8. 证据路径

- 备份：`tools/routing_batch/applied/B03-8_MEMORY/_before.json`
- 基线 DRC：`tools/routing_batch/applied/B03-8_MEMORY/_before_drc.json`（stderr：`_before_drc.err`）
- dry-run 日志：`tools/routing_batch/applied/B03-8_MEMORY/_dryrun.log`
- 正式应用日志：`tools/routing_batch/applied/B03-8_MEMORY/_apply.log`
- fresh dump：`tools/routing_batch/applied/B03-8_MEMORY/_after.json`
- 最终原始 DRC：`tools/routing_batch/applied/B03-8_MEMORY/_final_drc.json`（stderr：`_final_drc.err`）
- 规划报告（第八节已标注电源网留待用户处理）：`tools/routing_batch/plans/B03-8_MEMORY/report.md`
- 本报告：`tools/routing_batch/applied/B03-8_MEMORY/_REPORT.md`
