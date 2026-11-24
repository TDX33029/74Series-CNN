# B06-2_CONV2 — 单网回退清理报告

- 板：B06-2_CONV2 / PCB86，板 uuid `b4821cc3c9ac1c41`
- 工程：74CNN-BRD，工程 uuid `86c1d8c59be2462ebb49fab075a5c297`
- EDA 窗口 W：`279a74cc-15c7-4567-a465-2e3e2fbbbbb3`（全程未变，reload 后仍是此 UUID，前台为该 PCB）
- 执行时间：2026-11-24 07:55Z–07:57Z
- 结论：**仅回退 1 个网络 `/B06_S08_CONV2/C2_BM2`；Clearance 由 4 归零；其余 63 个已应用网的铜逐对象哈希未变且 DRC 残余 0；save / reload / ready 全部成功。该违规网按要求留待用户手动处理，未重新布线。**

## 1. 操作范围

| 项目 | 值 |
|---|---|
| rip-up 网数 | **1**（唯一参数 `--net /B06_S08_CONV2/C2_BM2`） |
| rip-up 结果 | `ok=true`，`nets=["/B06_S08_CONV2/C2_BM2"]`，lines.requested=38、vias.requested=6、arcs.requested=0、skippedLocked=0 |
| 是否使用裸 rip-up / 全部网 | 否 |
| 是否重新布线 / autoroute / route-short | 否 |
| 是否重新应用任何 plan | 否 |
| 是否修改 config.inf | 否 |
| 是否涉及其它板或网 | 否 |

备份：`_before_cleanup.json`（rip-up 前，含 63 网成果）。当前 DRC 备份沿用 `_final_chunks_drc.json`。

## 2. Copper 计数与逐对象哈希

规范化哈希 = `sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False))`，按网聚合 lines+vias 后计算。

| 快照 | 全板 lines | 全板 vias | C2_BM2 lines | C2_BM2 vias |
|---|---|---|---|---|
| `_before_cleanup.json`（清理前） | 2915 | 395 | 38 | 6 |
| `_readback_after_ripup.json`（rip-up 后即时回读） | 2877 | 389 | **0** | **0** |
| `_after_cleanup.json`（save→reload 后权威回读） | 2877 | 389 | **0** | **0** |

- 全板变化恰为 −38 lines / −6 vias，全部属于 C2_BM2。
- manifest 中 64 个目标网：**除 C2_BM2 外 63 网的 lines/vias 逐对象哈希 63/63 完全一致**；全板发生变化的网集合 = `{/B06_S08_CONV2/C2_BM2}`，无其它网被误改。
- 原始基线 `_before.json` 中 C2_BM2 本就为 0 line / 0 via，故本次回退等同于撤销 chunk_07 对该网的全部加铜。
- 最终 dump 的 availability 全部 `available`，`identityVerified=true`，无 staleRisk。

## 3. DRC 前后（权威 JSON）

| 项目 | 原始基线 `_before_drc.json` | 清理前 `_final_chunks_drc.json` | 清理后 `_final_cleanup_drc.json` |
|---|---|---|---|
| passed | false | false | false（native 仍 false，因存在既有 Connection Error；exit=1，JSON 已保留） |
| total | 513 | 330 | 339 |
| Connection Error | 513 | 326 | 339 |
| **Clearance Error** | **0** | **4** | **0** ✅ |
| 信号未连接点（Connection Error 排除 GND/+5V/+VLED） | 376 | 189 | **202** |
| 主控口径「total−电源」 | 376 | 193 | **202** |
| GND / +5V / +VLED | 81 / 34 / 22 | 81 / 34 / 22 | 81 / 34 / 22（无变化） |
| C2_BM2 未连接点 | 2 | 0 | 13（全部为 Teardrop 断连提示） |
| 其余 63 目标网残余未连接点 | 每网 5 | 0 | **0（63/63 保持连通）** |

算术对账：
- Clearance 4→0，违规项消失使 total −4。
- C2_BM2 未连接点 0→13（相对原始基线 2 为 +11），使 Connection Error +13。
- 故 total 330−4+13=339；两种「信号未连接」口径在 Clearance=0 后收敛为同一值 202 = 189+13 = 193−4+13。
- 主控给出的「193」等于 `total 330 − 电源 137`，其中含 4 条 Clearance；清理后该口径亦为 202。
- DRC 变化网集合 = `{/B06_S08_CONV2/C2_BM2}`，其余网逐网计数不变。

## 4. 固定对象核对（sort_keys SHA-256，前后一致）

| 对象 | 清理前 = 清理后 | 结果 |
|---|---|---|
| components | `31c524163c1c4e1270f88cfface37c64ed4a9f5db7f289ef93f7c92141eedd87` | MATCH |
| outline | `785f2eecddfcdf2cbf0a0d8ce8fc551fffc6fa8611bf2d27c373954e8b099bc5` | MATCH |
| silk | `ad081c8065ca4f764e4d75f04b529b656e8252793528661dc66ededf085b8acc` | MATCH |
| 器件数 | 108 | MATCH |

与 17 批报告中的前 16 位哈希 `31c524163c1c4e12` / `785f2eecddfcdf2c` / `ad081c8065ca4f76` 一致。

## 5. 保存与重载

- `pcb save`：`ok=true`、`saved=true`（`_cleanup_save.log`）。
- `doc reload b4821cc3c9ac1c41 --json`：`status=passed`、`saved=true`、`closed=true`、`reloaded=b4821cc3c9ac1c41`、`ready=true`、componentCount=108、stableSamples=2（`_cleanup_reload.log`）。reload 内部 save/close/reopen/ready 各步均成功，未触发 18s 超时，未需要 `doc open` 恢复。
- **saved = true**。
- 窗口 UUID：`279a74cc-15c7-4567-a465-2e3e2fbbbbb3`（与执行前一致，未产生新窗口）。

## 6. 异常与说明

1. **Git Bash 路径转义**：首次用 `--net=/B06_S08_CONV2/C2_BM2` 在 Git Bash 下被调用，网名被改写为 `C:/Program Files/Git/B06_S08_CONV2/C2_BM2`，返回 `lines.requested=0 / vias.requested=0`，未产生任何写入（见 `_cleanup_ripup.log` 首段）。已改用 Python `subprocess` argv 列表传参重做，网名正确且实际删除 38 line / 6 via；最终日志为成功那次。
2. **staleRisk**：rip-up 后即时 dump 报告引擎状态陈旧；已按权威流程 save → doc reload → 再次 dump/DRC，最终快照无 staleRisk。
3. **C2_BM2 断连点 13 vs 原始基线 2**：整网 rip-up 后 DRC 报 13 个 Teardrop 断连提示；这正是留待用户手动处理的网络，未尝试修复。
4. **板框 AABB 近似**：dump 仍提示非矩形板框的 AABB 近似，属既有退化，非本次引入；Clearance 归零后不再触发该违规。
5. `pcb drc` 以 exit=1 结束属预期（native `passed=false`，因仍有 339 条 Connection Error：C2_BM2 13 条 + 其余网 326 条（含电源 137 条）），结果 JSON 完整保留。

## 7. 证据路径（相对 `D:\Document\tempPrj\74Series-CNN`）

- 清理前备份：`tools/routing_batch/applied/B06-2_CONV2/_before_cleanup.json`（+`.capture.json`）
- rip-up：`.../_cleanup_ripup.log`
- 即时回读：`.../_readback_after_ripup.json`
- 保存/重载：`.../_cleanup_save.log`、`.../_cleanup_reload.log`
- 清理后权威回读：`.../_after_cleanup.json`（+`.capture.json`、`_after_cleanup.stdout.log`、`_after_cleanup.stderr.log`）
- 清理后 DRC：`.../_final_cleanup_drc.json`（+`.stderr.log`）
- 本报告：`.../_CLEANUP_REPORT.md`
