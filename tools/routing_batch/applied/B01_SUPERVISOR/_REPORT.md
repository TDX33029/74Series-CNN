# B01_SUPERVISOR 布线应用报告（第 4 步单板 EDA 应用）

日期：2026-11-24
板名：B01_SUPERVISOR（board uuid `564310954c577de3`）
工程：74CNN-BRD（`86c1d8c59be2462ebb49fab075a5c297`）
窗口：`36fc9ca0-bd1d-41fa-977e-35bbf7a7fe2c`
模式：严格按 `APPLY_PLAYBOOK.md`；仅 `pcb plan-apply`（显式坐标队列），未运行 autoroute / route-short / GUI 自动布线。

## 1. 应用结果

- 计划文件：`tools/routing_batch/plans/B01_SUPERVISOR/plan.json`（3 网，均 `failed:false`）。
- 应用网数 **3**：
  - `/B01_S01_SUPERVISOR/RESULT_VALID_CLEAR_N`（29 线 / 5 过孔）
  - `ERROR`（40 线 / 3 过孔）
  - `/B01_S01_SUPERVISOR/TC4`（39 线 / 0 过孔）
- 计划目录无 `power_plan.json`，按手册不生成/不铺铜；电源网 GND / +5V / +VLED 保持原样，属用户手动处理范围。
- 规划报告 `tools/routing_batch/plans/B01_SUPERVISOR/report.md` 中标记「留待用户处理」的 2 网：`$1N2388`、`DONE`（被既有保护铜围死的 SMD 焊盘，离线求解不可达）；本次未对其作任何铜改动。

### Dry-run（只读）

`ok:true, dryRun:true`，`linesDeleted=13, viasDeleted=0, linesCreated=108, viasCreated=8, otherNetsIntact:true, leftoverSweeps=0`，退出码 0。mismatches 为「当前状态尚未匹配计划」的预期项。

### 正式应用

`ok:true, dryRun:false, reconciled:true, passes=1`，`linesDeleted=13, viasDeleted=0, linesCreated=108, viasCreated=8, otherNetsIntact:true, leftoverSweeps=0`，退出码 0，无 mismatches。

注：CLI 默认 `--layer-map 0=1,1=2,2=16` 不覆盖本计划使用的层索引 3、4。依据规划器 `route_targeted.py` 中 `LAYERS = [1, 2, 15, 16, 17, 18]`（索引 0..5 → 实物层 1,2,15,16,17,18），显式传入 `--layer-map 0=1,1=2,2=15,3=16,4=17,5=18`；未修改 plan.json、config.inf 或任何脚本。

## 2. DRC 前后（原始 `pcb drc --json --timeout 120`）

| 指标 | 应用前 | 应用后 | 变化 |
|---|---|---|---|
| Connection Error（未连接点） | 274 | 267 | **-7** |
| Clearance 违规 | 0 | **0** | 0 |
| DRC 规则集合 | 仅 `Connection Error` | 仅 `Connection Error` | 无新增规则 |

应用前按网分布：`$1N2388` 2、`+5V` 66、`+VLED` 23、`RESULT_VALID_CLEAR_N` 3、`TC4` 2、`DONE` 2、`ERROR` 2、`GND` 174。
应用后按网分布：`$1N2388` 2、`+5V` 66、`+VLED` 23、`DONE` 2、`GND` 174。
3 个应用网的 7 个未连接点全部消除；剩余 267 项全部属于规划报告已标记留待用户处理的 2 个信号网（`$1N2388`、`DONE`）与电源网，符合预期。DRC 原生 `passed:false` 即由这些预期 Connection Error 造成，非 Clearance 或新增违规。

## 3. 固定对象零变动核对（before/after dump 逐对象比对）

- 元件：125 → 125，`primitiveId` 集合相同，**全部 125 个对象逐字段完全一致**（含 99 个 J / LED / Q / R / RP 固定位号对象），改动数 **0**。
- 板框 outline：bbox `{minX:-5, minY:-3233.3465, maxX:3942.0079, maxY:5}` 与 `format` 前后完全一致；无 layer 11 变更。
- 非计划网的铜：所有非计划网的 lines 与 vias 逐条规范化比对完全一致，改动网 **0**（含 `DONE` 网既有 8 条线原样保留，`GND` 24 线/24 过孔、`+5V`、`+VLED` 等均原样）。
- 计划网铜变化量合计：+108 线 / +8 过孔（2060→2155 线，131→139 过孔），与 plan 完全一致。

## 4. 保存与证据

- `easyeda pcb save` → **`saved: true`**（响应 `result.saved = true`，外层 `ok:true`）。
- `easyeda doc reload 564310954c577de3` → `✓ reloaded pcb ... (saved → closed → reopened)`，退出码 0。
- 重载后重新 dump 并跑原始 DRC，证据均落盘：
  - `tools/routing_batch/applied/B01_SUPERVISOR/_before.json`（改动前备份）
  - `tools/routing_batch/applied/B01_SUPERVISOR/_baseline_drc.json` / `.err`（应用前原始 DRC）
  - `tools/routing_batch/applied/B01_SUPERVISOR/_apply_result.json` / `.err`（dry-run 之外的正式应用响应）
  - `tools/routing_batch/applied/B01_SUPERVISOR/_save_result.json` / `.err`（保存响应，saved:true）
  - `tools/routing_batch/applied/B01_SUPERVISOR/_after.json`（save + reload 后新鲜 dump）
  - `tools/routing_batch/applied/B01_SUPERVISOR/_final_drc.json` / `.err`（最终原始 DRC）

## 5. 异常

- 无 EDA 断连/卡死：`windows` 持续包含目标窗口，所有命令退出码符合预期（DRC 因原生 `passed:false` 返回 1，属预期且已保留完整 JSON）。
- 无 Clearance 违规、无固定对象变动、无回滚触发。
- 未修改 `config.inf`；未触碰其它板。
