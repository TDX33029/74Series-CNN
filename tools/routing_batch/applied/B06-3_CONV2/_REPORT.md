# B06-3_CONV2 布线应用报告

- 板名：B06-3_CONV2
- 板 uuid：`3faffcdc699b4571`（PCB87，当前活动文档）
- 工程：74CNN-BRD / `86c1d8c59be2462ebb49fab075a5c297`
- EDA 窗口：`b5fe1b22-2f58-40f9-b96c-1c69bf9e3fc4`（连接器 v1.19.0 / EasyEDA 4.1.105，connectorVersionOk=true）
- 计划：`tools/routing_batch/plans/B06-3_CONV2/plan_fixed.json`（未使用 plan.json）

## 计划自检
`python -I tools/routing_batch/_selfcheck/check_plan2.py ...plan_fixed.json`
- 13 网，共线重叠对 0 → `RESULT: PASS`

## 备份
- `_before.json`：`pcb dump --include-copper`（114 器件；板框为 bbox 近似，connector 报告 `unexpected-start:R`）
- `_before_drc.json`：`pcb drc --json --timeout 120`
- 全部 EDA 命令显式带 `--window` / `--project`，写操作带 `--doc 3faffcdc699b4571`

## Dry-run（只读）
- 退出码 0，`ok:true`, `dryRun:true`, `otherNetsIntact:true`
- 将删除 23 lines + 1 via；将创建 417 lines + 34 vias
- 输出：`_dryrun.txt`

## 正式应用（单次，未切批）
- 命令去掉 `--dry-run`，`--layer-map 0=1,1=2,2=15,3=16,4=17,5=18`，超时 1800000 ms
- 退出码 0；`ok:true`, `dryRun:false`, `reconciled:true`, `passes:1`, `leftoverSweeps:0`, `otherNetsIntact:true`
- 删除 23 lines + 1 via；创建 417 lines + 34 vias；mismatches 0
- 应用网数 **13**：
  `/B06_S08_CONV2/C2_OUT_D2`, `/B06_S08_CONV2/C2_SUM28`, `/B06_S08_CONV2/C2_SUM29`, `/B06_S08_CONV2/C2_SUM30`, `/B06_S08_CONV2/C2_SUM31`, `/B06_S15_REQUANT_C2/C2_RQ_BUSY1`, `/B06_S15_REQUANT_C2/C2_RQ_HIGH_L2_0`, `/B06_S15_REQUANT_C2/C2_RQ_NEG_N`, `C2_ACC12`, `C2_ACC14`, `C2_ACC15`, `C2_ACC28`, `C2_ACC29`
- 输出：`_apply.txt`（含 6 条 staleRisk 提示：mutated by pcb.route.delete / pcb.via.create since last reload，属于正常写后未 reload 提示，已在后续 reload 后消除）

## 验证链
- `pcb save` → `ok:true`, `result.saved:true`（`_save.txt`）。**saved = true**
- `doc reload 3faffcdc699b4571` → `✓ reloaded pcb ... (saved → closed → reopened)`（`_reload.txt`），无需 force-recover
- `_after.json`：`pcb dump --include-copper`，114 器件，板框同为 bbox 近似
- `_final_drc.json`：`pcb drc --json --timeout 120`（native verdict passed:false，因板上仍有其他网络的未连接点）

## DRC 前后
| 指标 | 前 | 后 |
|---|---|---|
| 总违规（Connection Error） | 222 | 192 |
| 信号网未连接点（排除 GND/+5V/+VLED） | 51 | 21 |
| 电源网未连接点（GND/+5V/+VLED） | 171 | 171 |
| Clearance 类违规 | 0 | 0 |

- 13 个应用网中 12 个在最终 DRC 已完全无未连接点、信号未连接点净减少 30。
- 唯一残余：`/B06_S15_REQUANT_C2/C2_RQ_HIGH_L2_0` 有 6 条，全部 `objType: Teardrop`（泪滴对象），非 Track/Pad。
- 焊盘连通性独立复核：`pcb net-path --from U15003.8 --to U15004.1 --net /B06_S15_REQUANT_C2/C2_RQ_HIGH_L2_0 --json` → `connected:true`，21 个图元、1 个过孔、长度 2508.5 mil，层序 1→2（`_netpath_rq_high_l2_0.json`）。
- **特例说明**：该网两端焊盘已经通过实际铜箔（走线+过孔）物理连通；DRC 报的 6 处为泪滴形铜片被判为"与其他同网对象断开"，属于 teardrop 几何/判定近似，不是本计划布线的断点。按主指示写明特例，不重试、不回退。
- 其余残余信号网 `C2_ACC13`(4)、`C2_ACC16`(4)、`C2_ACC18`(4)、`C2_ACC30`(3) 不在本板 13 网计划内，属其他板待布网，未改动。

## 独立复核
- `python -I tools/routing_batch/_selfcheck/verify_applied.py tools/routing_batch/applied/B06-3_CONV2` → `RESULT: PASS`
  - fixed components 114→114 hash `1538f55f0b48833c` MATCH
  - fixed outline 3→3 hash `785f2eecddfcdf2c` MATCH
  - fixed silk 342→342 hash `890b9e1e86214f76` MATCH
  - clearance_like 0→0
- 附加带 `--applied-nets` 严格复核：因上述 6 条 Teardrop 报点，`RESULT: FAIL`；该 FAIL 仅反映 teardrop 特例，pad 连通已由 net-path 证明。

## 固定对象核对
- 固定对象 J / 板框(layer 11) / LED / Q / R / RP：按 dump 哈希比对 components、outline、silk 前后完全一致，无改动。
- Clearance = 0，故无 bbox 板框近似 Clearance 违规需要上报。
- `config.inf` 未修改。

## 异常
- 无 18s 连接器单动作超时，无 CLI 被杀、无断连（windows 列表包含目标窗，connectorVersionOk=true），无 100% 降级，无需 rip-up、无需 force-recover。
- `_before.json` / `_after.json` 均提示板框是 AABB 近似（连接器返回 `unexpected-start:R`），但 Clearance=0，不影响本板。

## 证据路径（均相对 `tools/routing_batch/applied/B06-3_CONV2/`）
`_before.json`, `_before_drc.json`, `_dryrun.txt`, `_apply.txt`, `_save.txt`, `_reload.txt`, `_after.json`, `_final_drc.json`, `_netpath_rq_high_l2_0.json`, `_REPORT.md`
