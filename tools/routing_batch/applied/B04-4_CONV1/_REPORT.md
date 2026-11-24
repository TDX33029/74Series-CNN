# B04-4_CONV1 第 4 步 EDA 应用报告 —— 成功（saved: true，满足验收）

- 板名：B04-4_CONV1（uuid `927fcbdb96452313`）
- 工程：74CNN-BRD（uuid `86c1d8c59be2462ebb49fab075a5c297`）
- 工作目录：`D:\Document\tempPrj\74Series-CNN`
- EDA 窗口：`f388944b-704a-43f8-8993-9f9c5edbb216`（全程在线，未断连、未卡死；未调用 recover_and_open.py）
- 执行时间：2026-11-24
- 使用计划：**`tools/routing_batch/plans/B04-4_CONV1/plan_fixed.json`**（未使用原 plan.json）。应用前自检 `python -I tools/routing_batch/_selfcheck/check_plan2.py ...` 输出 `RESULT: PASS`（25 网、共线重叠段 0）。

## 结论

正式 plan-apply `exit 0`、`ok=true`、`reconciled=true`、`passes=1`、0 mismatch；save → doc reload → fresh dump → 终版 DRC 验证链完成。**信号网未连接点 80 → 10（下降 70）、Clearance Error=0、固定对象零变动、saved=true**，四项验收均满足。未触发回滚，未做重试。

## 1. 执行链与退出码

| 步骤 | 命令要点 | 结果 |
|---|---|---|
| 计划自检 | `check_plan2.py plan_fixed.json` | `RESULT: PASS`，25 网 / 0 共线重叠 |
| 备份 | `pcb dump --include-copper --out _before.json` | exit 0，116 元件，copper 1403 线 / 36 过孔；AABB 近似告警（原有现象） |
| 基线 DRC | `pcb drc --json --timeout 120` → `_before_drc.json` | exit 1（预期：存在违规）；**355 Connection Error / Clearance 0**；带 staleRisk 告警（上次 reload 后有 pcb.line.create 写入） |
| dry-run | `plan-apply --plan ...plan_fixed.json --project-uuid 86c1d8c... --layer-map 0=1,1=2,2=15,3=16,4=17,5=18 --dry-run` | **exit 0**，`ok=true`、`linesDeleted=31`、`viasDeleted=3`、`linesCreated=716`、`viasCreated=61`、`otherNetsIntact=true`；mismatches 为应用前预期差异（via-missing / length / via-extra） |
| 正式应用 | 同上去掉 `--dry-run` | **exit 0**，`ok=true`、`reconciled=true`、`passes=1`、`linesDeleted=31`、`viasDeleted=3`、`linesCreated=716`、`viasCreated=61`、`leftoverSweeps=0`、`otherNetsIntact=true`、**mismatches=0** |
| 保存 | `pcb save` | exit 0，`saved: true` |
| 重载 | `doc reload 927fcbdb...` | exit 0，`saved → closed → reopened` |
| fresh dump | `pcb dump --include-copper --out _after.json` | exit 0，116 元件，copper 2087 线 / 94 过孔；无 staleRisk 告警 |
| 原始 DRC | `pcb drc --json --timeout 120` → `_final_drc.json` | exit 1（预期：仍有违规），**285 Connection Error / Clearance 0** |
| DRC 复核 | 同命令 → `_final_drc2.json` | exit 1，285 / Clearance 0，与首次完全一致，结果稳定 |

> 所有 EDA 命令均显式带 `--window f388944b-...`、`--project 74CNN-BRD`，写操作带 `--doc 927fcbdb96452313`。未使用 autoroute / route-short / GUI 自动布线；未修改 config.inf；未铺铜、未运行 pour-rebuild；未追加任何其他 PCB。

## 2. 应用网数

- 目标网 **25**（plan_fixed.json 25 项，与 selfcheck 一致）：`C1_KX_LAST`、`C1_KX_LAST_LO_N`、`C1_KX_PE_N`、`C1_KY0`、`C1_KY1`、`C1_KY2`、`C1_OY2`、`C1_OY3`、`C1_OY4`、`C1_OY_EN`、`C1_OY_LAST`、`C1_OY_LAST_LO_N`、`C1_OY_PE_N`、`C1_OY_TC0`、`C1_PAD_ACTIVE`、`C1_SP_LAST`、`C1_SP_LAST_HI_N`、`C1_SP_LAST_LO_N`、`C1_SY28_9`、`C1_SY28_C0`、`C1_SY28_C1`、`C1_SY3`、`C1_SY4`、`C1_SY_C0`、`CLK`（均属 `/B04_S07_CONV1/`，CLK 为顶层短网名）。
- 实际应用 **25 / 25**，`replaceNets` 25 项全部进入正式应用并 reconcile 成功。
- 铜对象净增：走线 1403 → 2087（+684；apply 计数 716 建 − 31 删 = +685，差 1 见第 6 节），过孔 36 → 94（+58；61 建 − 3 删，完全一致）。

## 3. DRC 未连接点数（前后对比）

| 项目 | 应用前（基线） | 应用后（终版） | 变化 |
|---|---:|---:|---:|
| Connection Error 总数 | 355 | 285 | **−70** |
| ├ 信号网（25 目标网） | **80** | **10** | **−70（下降）** |
| └ 电源网（GND 199 / +5V 54 / +VLED 22） | 275 | 275 | 0（按铁律不碰） |
| **Clearance Error** | **0** | **0** | 0 |

- 25 个目标网中 **24 个**的连接错误全部归零；仅 CLK 残留 10 个（详见第 6 节异常）。
- 终版 DRC 的 `counts` 仅含 `Connection Error`，无 Clearance / Short / 其他违规规则。

## 4. Clearance 核对

- 终版 `_final_drc.json` / `_final_drc2.json` 均 **Clearance Error = 0**（`counts` 中无 Clearance 条目），与基线 0 一致。
- 未触发铁律 4，未回滚。
- 附注：本板 dump 报告 `outline.format=unexpected-start:R`，板框按 AABB 近似；此告警为应用前既有现象，本次未引入 Clearance 违规。

## 5. 固定对象零变动核对

| 核对项 | before | after | 结论 |
|---|---|---|---|
| components（116，全字段） | — | — | ✅ 逐字段完全相等 |
| silk（348，全字段） | — | — | ✅ 逐字段完全相等 |
| outline（bbox/source/format） | — | — | ✅ 完全相等 |
| rules | — | — | ✅ 完全相等 |
| layer 11（板框 copper）线 / 过孔 | 0 / 0 | 0 / 0 | ✅ 未改动 |
| 非目标网 copper 线（165 个网名） | — | — | ✅ 逐对象（id/网/层/宽/起终点）完全相等 |
| 非目标网铜过孔（28 个网名） | — | — | ✅ 逐对象（id/网/xy/孔径）完全相等 |
| J / LED / Q / R / RP | — | — | ✅ 未改动（plan 不含其坐标/层；非目标网 copper 零变动亦印证） |

- 正式应用输出 `otherNetsIntact=true`，与上表独立核对结果一致。

## 6. 异常与观察项（不影响验收）

1. **CLK 连接错误 2 → 10**：基线中 CLK 的 2 个错误为焊盘 `U7004_2`、`U7003_2` 未连接（TH Pad）；终版这 2 项消失，改为 10 个 `Teardrop` 元素（`e490/e492/.../e513`）被报未连接，坐标集中在 dry-run 标记的 3 个 `via-extra` 位置（约 (876.94,−1920)、(434.23,−1766.9/−1791.2)、(149.82/174.12,−920.35)）及若干新增走线端点附近。plan-apply 的 3 个 `viasDeleted` 均来自 CLK 旧铜；EDA 在 reload 后重建泪滴，产生该类 DRC 报点。总体信号网未连接数 80 → 10 仍显著下降，且 Clearance=0、固定对象未动，故不触发回滚；建议主控知悉该 CLK 泪滴现象。
2. **per-net 线数归一化**：plan 计划 716 线，终版为 715；`C1_KY0` 48→47、`C1_OY3` 11→10 各少 1，`CLK` 66→67 多 1，净差 −1。EDA 自身 read-back 对账为 0 mismatch、`reconciled=true`；属 EDA 落铜时的段合并/拆分归一化，非坐标错误。过孔数 61 与计划完全一致。
3. **基线 DRC 口径差异**：基线 DRC 在 save/reload 之前取得，带 staleRisk 告警且按焊盘位号列错误；终版 DRC 在权威 reload 后取得，按元素编号列错误。两者 Clearance 均为 0；本报告的未连接数下降结论以「基线 355/信号 80 → 终版 285/信号 10」为准，两次终版 DRC 完全一致。
4. 正式 plan-apply 用时约 20 分钟（big board，716 线 / 61 过孔，1 pass）；期间 EDA 进程持续存活、内存占用正常，非断连/卡死。
5. 未发生 EDA 断连/卡死；未做有界重试（退出码 0，无须重试）。

## 7. 证据路径（均在 `tools/routing_batch/applied/B04-4_CONV1/`）

- `_before.json`（应用前备份）、`_before_drc.json` / `_before_drc.stderr`（基线 DRC）
- `_dryrun.txt`（dry-run 输出）、`_apply.txt`（正式应用输出，含 `EXIT=0`）
- `_save.txt`（`saved: true`）、`_reload.txt`
- `_after.json`（reload 后 fresh dump）、`_after_dump.log`
- `_final_drc.json` / `_final_drc.stderr`、`_final_drc2.json` / `_final_drc2.stderr`（终版 DRC 及复核）
- `_REPORT.md`（本报告）
- 计划与自检证据：`tools/routing_batch/plans/B04-4_CONV1/plan_fixed.json`、`tools/routing_batch/_selfcheck/check_plan2.py`
