# B08-2_FC1 收尾清理报告（仅回退 2 个 Clearance 违规网）

- 板名：B08-2_FC1，板 uuid `74569a84d897032a`
- 工程：74CNN-BRD，工程 uuid `86c1d8c59be2462ebb49fab075a5c297`
- EDA 窗口 W：`4491a8b3-45e0-4e5b-b277-fa1d322d44f7`（终检 force-recover 后新窗口；本次全程沿用，未变）
- 操作边界：仅 rip-up 2 网；无重新布线、无 autoroute/route-short、无 plan 重新应用、未追加其它板/网、未修改 config.inf。

## rip-up 网数 = 2

| 网名 | 违规项 | rip-up 前铜 | rip-up 后铜 |
|---|---|---:|---:|
| `/B08_S09_FC1/FC_BM5` | Clearance 3 项（Bottom Layer，y=-3223.35） | 25 线 / 4 过孔 | **0 线 / 0 过孔** |
| `/B08_S09_FC1/FC_BM8` | Clearance 3 项（Top Layer，y=-3223.35） | 37 线 / 6 过孔 | **0 线 / 0 过孔** |

执行方式：Python `subprocess.run(argv)` 列表传参（`_ripup_cleanup.py`），先 dry-run 核验 argv 再执行。实际 argv 完整网名：
`easyeda pcb rip-up --window 4491a8b3-... --project 74CNN-BRD --doc 74569a84d897032a --net /B08_S09_FC1/FC_BM5 --net /B08_S09_FC1/FC_BM8`
未裸 rip-up，`--net` 仅此 2 项。命令返回 `ok=true`，`lines.requested=62`（=25+37），`vias.requested=10`（=4+6），`skippedLockedTotal=0`，与 2 网基线铜精确吻合。

## 前后 copper 计数

| 项 | 清理前 `_before_cleanup.json` | 清理后 `_after_cleanup.json` | 差 |
|---|---:|---:|---:|
| 铜线（lines） | 3581 | 3519 | -62 |
| 过孔（vias） | 479 | 469 | -10 |
| arcs / pours / poured / regions / fills | 0 | 0 | 0 |
| routedLines | 3581 | 3519 | -62 |
| 194 目标网中有铜网数 | 194 | 192 | -2（仅回退的 2 网） |
| 非目标网铜 | 0 | 0 | 0 |

逐网核对：其余 **192 个已应用网**的 lines/vias 逐对象规范化哈希（sha256 前 16 位）与 `_before_cleanup.json` 100% 一致，mismatch = 0；无网铜（netless）前后均 0。该核对在 rip-up 后即时回读（`_after_ripup_check.json`）和 reload 后权威回读（`_after_cleanup.json`）各做一次，均 PASS。

## 固定对象核对（前后一致）

| 对象 | 前 | 后 | hash |
|---|---|---|---|
| 元件 components | 109 | 109 | `0eebf0efcb022021` MATCH |
| 板框 outline | bbox | bbox | `785f2eecddfcdf2c` MATCH |
| 丝印 silk | 327 | 327 | `b2afe9a2348b2fe7` MATCH |
| DRC 规则 rules | — | — | `4d48420623a64bc0` MATCH |
| 铜层数 copperLayers | 6 | 6 | MATCH |

注：板框仍为 AABB 近似（`unexpected-start:R`），与 B04-1/B06-2 同类；这是 6 项 Clearance 的根因，本次按决策回退 2 网而不改板框。

## DRC 前后对比

计数口径：信号未连接 = `Connection Error` 中排除 GND/+5V/+VLED；基线任务所述「121」= 115 信号未连接 + 6 Clearance（非电源 DRC 点总数）。

| 指标 | 清理前 `_final_chunks_drc.json` | 清理后 `_final_cleanup_drc.json` |
|---|---:|---:|
| 违规总数 | 265 | 284 |
| Clearance Error | **6**（FC_BM5 3 + FC_BM8 3，Board Outline to Track 0.127mm<0.3mm） | **0** |
| Connection Error | 259 | 284 |
| 其中 GND / +5V / +VLED | 87 / 35 / 22（未变） | 87 / 35 / 22（未变） |
| 信号未连接点（排除电源） | 115 | **140** |
| 信号未连接网数（排除电源） | 40 | 42 |
| 非电源 DRC 点合计（信号未连接 + Clearance） | 121 | 140 |

- 新增断线点：仅出现在 `@/B08_S09_FC1/FC_BM5`（11 点）与 `@/B08_S09_FC1/FC_BM8`（14 点），共 25 点；其它非目标网的断线点数量与分布未变。
- 140 = 115（原信号未连接）+ 25（回退 2 网新增断线）；非电源 DRC 点 140 = 121 − 6（Clearance 消除）+ 25（新增断线）。
- 其余 192 个目标网在清理后 DRC 中连接错误**残余仍为 0**；非目标网铜仍为 0。

## saved 与窗口

- `pcb save`（`_cleanup_save.stdout`）：`ok=true, result.saved=true`。
- `doc reload 74569a84d897032a`（`_cleanup_reload.stdout`）：`✓ reloaded pcb 74569a84d897032a (saved → closed → reopened)`，退出码 0；未发生超时/断连，无需 force-recover。
- reload 后 `health`：窗口仍为 `4491a8b3-45e0-4e5b-b277-fa1d322d44f7`，project 74CNN-BRD，doc `74569a84d897032a`，writeHealth failureRate=0；无连接器降级。
- reload 后 dump（`_after_cleanup.json`）无 staleRisk 警告，`identityVerified=true`，为权威回读。
- 最终窗口 UUID：`4491a8b3-45e0-4e5b-b277-fa1d322d44f7`（与任务给定 W 相同）。

## 异常

- 无异常。rip-up、save、reload、dump、DRC 均一次成功；无超时、无断连、无 force-recover、无 skippedLocked。
- DRC 退出码 1 系原生 `passed:false`（仍有 140 信号未连接点）所致，结果 JSON 完整有效，非命令故障。
- 板框 AABB 近似仍在（仅报告、不修改）；2 网留待用户手动处理。

## 证据路径（相对 `tools/routing_batch/applied/B08-2_FC1/`）

- 备份：`_before_cleanup.json`（+ `.capture.json`）
- rip-up：`_ripup_cleanup.py`、`_ripup_cleanup_result.json`
- 即时回读与核对：`_after_ripup_check.json`、`_verify_cleanup.log`
- 保存与重载：`_cleanup_save.stdout`、`_cleanup_reload.stdout`
- 权威回读：`_after_cleanup.json`（+ `.capture.json`）
- 终检 DRC：`_final_cleanup_drc.json`、`_final_cleanup_drc.stderr`
- 独立复核：`_verify_cleanup.py`、`_verify_cleanup_final.log`
- 前序基线：`_after_chunks.json`、`_final_chunks_drc.json`、`_CHUNKS_REPORT.md`
