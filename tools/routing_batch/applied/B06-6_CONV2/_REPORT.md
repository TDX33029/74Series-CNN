# B06-6_CONV2 — plan-apply 应用报告

- 板名：B06-6_CONV2（EDA 文档 PCB89），板 uuid：`55d63dec0f1ca079`
- 工程：74CNN-BRD，工程 uuid `86c1d8c59be2462ebb49fab075a5c297`
- EDA 窗口 W：`279a74cc-15c7-4567-a465-2e3e2fbbbbb3`（全程未变，结束前台仍为本板）
- 执行时间：2026-11-24 16:00–16:03（本地）
- 结论：**应用成功并保存。** 2 网按 plan_fixed.json 精确落地；reconciled=true、otherNetsIntact=true；Clearance=0；固定对象逐哈希未变；4 条残余 Connection Error 全部为 Teardrop 对象，3 个焊盘经几何复核已连通，按约定记为特例、不重试。

## 1. 规划与自检

- 使用文件：`tools/routing_batch/plans/B06-6_CONV2/plan_fixed.json`（未使用 plan.json）
- 自检命令：`python -I tools/routing_batch/_selfcheck/check_plan2.py tools/routing_batch/plans/B06-6_CONV2/plan_fixed.json`
- 自检结果：`RESULT: PASS`，NET NAMES 2 个，COLLINEAR OVERLAPPING PAIRS 0 对
  - `/B06_S08_CONV2/C2_OY3`：22 lines / 2 vias
  - `$5N8080`：5 lines / 2 vias
- 规划目录无 `power_plan.json`（仅有 needs.json / needs_retry.json / plan.json / plan_fixed.json / plan_retry.json / report.md / 两份 route 日志），故无第二次应用。
- 未使用 autoroute / route-short / GUI 自动布线；未修改 config.inf。

## 2. 备份与基线

| 项目 | 值 |
|---|---|
| 备份 dump | `_before.json`（96 components，identityVerified=true，全部 availability=available） |
| 基线 DRC | `_before_drc.json` → total=151，全部 Connection Error，Clearance=0 |
| 基线信号未连接点（排除 GND/+5V/+VLED） | **8**（GND 98 / +5V 23 / +VLED 22；信号：$5N8047 2、$5N8080 2、$5N8090 2、/B06_S08_CONV2/C2_OY3 2） |

备份 dump 提示 board outline 为 AABB 近似（既有退化，非本次引入）。

## 3. dry-run（只读）

- 退出码 **0**；`ok=true`、`dryRun=true`、`reconciled=false`（dry-run 不 reconcile，预期）
- `replaceNets=["$5N8080","/B06_S08_CONV2/C2_OY3"]`，`passes=0`
- `linesDeleted=14`、`viasDeleted=2`、`linesCreated=27`、`viasCreated=4`、`leftoverSweeps=0`
- `otherNetsIntact=true`；`mismatches=12`（应用前 via-missing / via-extra / length 差异，属预期清单）
- 证据：`_dryrun.log`、`_dryrun.stderr.log`

## 4. 正式 plan-apply

- 命令：去掉 `--dry-run` 的同参数命令，单一进程，未中断、未重复启动
- 退出码 **0**；`ok=true`、`dryRun=false`、`reconciled=true`、`passes=1`
- `linesDeleted=14`、`viasDeleted=2`、`linesCreated=27`、`viasCreated=4`、`leftoverSweeps=0`
- `otherNetsIntact=true`，mismatches 为空（对账通过）
- 应用后 stderr 出现 staleRisk（route.delete / via.create 后引擎状态未刷新），属 save+reload 前的预期告警，已由后续权威回读消除。
- 证据：`_apply.log`、`_apply.stderr.log`、`_apply.exit`（内容 0）

## 5. 验证链

| 步骤 | 结果 |
|---|---|
| `pcb save` | exit 0，`saved=true` |
| `doc reload 55d63dec0f1ca079 --json` | status=passed、`saved=true`、`closed=true`、`reloaded=55d63dec0f1ca079`、`ready=true`、componentCount=96、stableSamples=2 |
| `pcb dump --include-copper` `_after.json` | exit 0，96 components，identityVerified=true，全部 availability=available，无 staleRisk |
| `pcb drc --json --timeout 120` `_final_drc.json` | exit 1（native passed=false，因仍有既有 Connection Error；JSON 完整） |
| `verify_applied.py <applied dir>` | **RESULT: PASS**，exit 0 |

- **saved = true**（save 与 reload 内部 save 均成功，未触发超时，未需要 `doc open` 恢复，未产生新窗口 UUID）
- 权威回读铜计数：全板 lines 1215→1228、vias 128→130；C2_OY3 14→22 lines / 2→2 vias；$5N8080 0→5 lines / 0→2 vias，与 plan_fixed.json 逐项一致。

## 6. DRC 前后对比

| 项目 | `_before_drc.json` | `_final_drc.json` |
|---|---|---|
| passed / total | false / 151 | false / 151 |
| Connection Error | 151 | 151 |
| **Clearance Error** | **0** | **0** |
| 信号未连接点（排除 GND/+5V/+VLED） | **8** | **8**（delta +0） |
| GND / +5V / +VLED | 98 / 23 / 22 | 98 / 23 / 22（无变化） |

应用网残余（权威 DRC）：

| 网 | 前 | 后 | 说明 |
|---|---|---|---|
| `$5N8080` | 2 | **0** ✅ | 归零（Q21044_1、R31086_1 已连通） |
| `/B06_S08_CONV2/C2_OY3` | 2 | 4 | 4 条全为 `objType=Teardrop`（e475/e573/e478/e498）；无 Pad/Track 断连项，见第 7 节特例说明 |

未应用的两网 `$5N8047`(2)、`$5N8090`(2) 保持原样，未受影响。

## 7. Teardrop 残余特例说明（不重试）

4 条残余均为 `Connection Error / objType=Teardrop`，坐标分别约 (765.66,-922.08)、(765,-905.48)、(737.49,-1800.10)、(744.66,-1780.78)，位于 C2_OY3 走线/过孔生成的泪滴对象上，非焊盘断连。

独立几何复核（`_after.json`，基于 22 lines + 2 vias + 3 pads，含"过孔落在走线中段"的导通判定）：

- 该网 3 个焊盘：`U8004.9` (545.5,-1092.5)、`U8003.11` (633.7,-410.0)、`U8021.12` (640.0,-2066.6) 与最近铜箔距离分别为 0.98 / 2.10 / 1.75 mil，均落在焊盘/走线连接范围内；
- 22 条 line、2 个 via、3 个 pad 合并为 **1 个连通分量**（V0/V1 均落在 x=765 的 L21 走线中段，桥接顶/底层）。

结论：焊盘已连通，残余为泪滴对象的 DRC 提示，按约定写明特例、**不回退、不重试、不重布**。

## 8. 固定对象核对（前后 sort_keys SHA-256）

| 对象 | 前 = 后 | 数量变化 | 结果 |
|---|---|---|---|
| components | `f5f288eb2fa82c11` | 96 → 96 | MATCH |
| outline（含 layer 11 板框） | `785f2eecddfcdf2c` | 3 → 3 | MATCH |
| silk | `ec7de0e2b90d7b26` | 288 → 288 | MATCH |

排针 J / LED / Q / R / RP 等器件及其焊盘均未改动；Clearance=0；未触发铁律 3 回滚条件。

## 9. 异常与连接状态

- 无断连、无卡死：结束时 `easyeda health` status=found、connector ok、windows=1、W 仍为 `279a74cc-15c7-4567-a465-2e3e2fbbbbb3`、前台文档为本板；未调用 `recover_and_open.py`，未上报新窗口 UUID。
- 既有退化：dump 的 outline 为 AABB 近似（non-rectangular board），前后一致，非本次引入。
- 正式 apply 的 staleRisk 告警经 save → reload → after dump 后已消除（availability 全 available、identityVerified=true）。
- DRC exit=1 属预期（native passed=false，因板上仍有 151 条既有 Connection Error），结果 JSON 已保留。

## 10. 证据路径（相对 `D:\Document\tempPrj\74Series-CNN`）

- 规划自检：命令输出 `RESULT: PASS`；规划文件 `tools/routing_batch/plans/B06-6_CONV2/plan_fixed.json`
- `tools/routing_batch/applied/B06-6_CONV2/_before.json`（+ `_before.stdout.log`、`_before.stderr.log`）
- `tools/routing_batch/applied/B06-6_CONV2/_before_drc.json`（+ `_before_drc.stderr.log`）
- `tools/routing_batch/applied/B06-6_CONV2/_dryrun.log`、`_dryrun.stderr.log`
- `tools/routing_batch/applied/B06-6_CONV2/_apply.log`、`_apply.stderr.log`、`_apply.exit`
- `tools/routing_batch/applied/B06-6_CONV2/_save.log`、`_save.stderr.log`
- `tools/routing_batch/applied/B06-6_CONV2/_reload.log`、`_reload.stderr.log`
- `tools/routing_batch/applied/B06-6_CONV2/_after.json`（+ `_after.stdout.log`、`_after.stderr.log`）
- `tools/routing_batch/applied/B06-6_CONV2/_final_drc.json`（+ `_final_drc.stderr.log`）
- `tools/routing_batch/applied/B06-6_CONV2/_verify_applied.log`
- `tools/routing_batch/applied/B06-6_CONV2/_final_health.log`
- 本报告：`tools/routing_batch/applied/B06-6_CONV2/_REPORT.md`
