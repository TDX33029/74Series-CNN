# B06-4_CONV2 — 单网回退清理报告

- 板：B06-4_CONV2（PCB28），板 uuid `8b2be0a7c5d0d05d`
- 工程：74CNN-BRD，工程 uuid `86c1d8c59be2462ebb49fab075a5c297`
- EDA 窗口 W：`f207b44c-76a8-42e8-8607-a03725995795`（全程未变；save / reload / DRC / 终检 health 均为同一 UUID，前台为目标 PCB）
- 结论：**仅回退 1 个违规网 `/B06_S08_CONV2/C2_ADD_SEL1`；Clearance 由 1 归零；其它 130 个已应用网的 copper 逐网 lines/vias 哈希 130/130 完全一致、DRC 残余 0；固定对象（元件/板框/丝印/规则/层数）前后哈希 MATCH；save=true、reload=passed。该网按要求留待用户手动处理，未重新布线。**

## 1. 操作范围

| 项目 | 值 |
|---|---|
| rip-up 网数 | **1**（唯一参数 `--net /B06_S08_CONV2/C2_ADD_SEL1`） |
| rip-up 结果 | `ok=true`，`nets=["/B06_S08_CONV2/C2_ADD_SEL1"]`，lines.requested=10、vias.requested=1、arcs.requested=0、skippedLockedTotal=0 |
| 是否裸 rip-up / 全板 rip-up | 否（显式单一 `--net`，无省略） |
| 是否重新布线 / autoroute / route-short | 否 |
| 是否重新应用任何 plan | 否 |
| 是否修改 config.inf | 否 |
| 是否涉及其它板或网 | 否 |

执行前在 fresh dump（`_before_cleanup.json`）中核验：网名精确匹配仅 1 项 `['/B06_S08_CONV2/C2_ADD_SEL1']`，相似名（含 `ADD_SEL1`）同样唯一；该网 copper=10 line / 1 via；manifest 131 网中该网出现且仅出现 1 次（131 网唯一、无重复）。校验通过后才写入（见 `_cleanup_ripup.log` 与 `_cleanup_ripup_dryrun.log`）。使用 Python `subprocess` argv 列表传参，规避 Git Bash 将 `/B06_...` 转义为 `C:/Program Files/Git/...`。

## 2. Copper 计数与逐对象哈希

规范化哈希 = `sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False))`；逐网对 lines+vias 先规范化再聚合计算，同时核对计数。

| 快照 | 全板 lines | 全板 vias | arcs | 目标网 lines | 目标网 vias |
|---|---|---|---|---|---|
| `_before_cleanup.json`（清理前） | 2502 | 307 | 0 | 10 | 1 |
| `_readback_after_ripup.json`（rip-up 后即时回读） | 2492 | 306 | 0 | **0** | **0** |
| `_after_cleanup.json`（save→reload 后权威回读） | 2492 | 306 | 0 | **0** | **0** |

- 全板变化恰为 −10 lines / −1 via，全部属于目标网 C2_ADD_SEL1。
- 131 个目标网中：**除目标网外 130 网的 lines/vias 逐对象哈希 130/130 完全一致**；全板所有非目标网（含计划外网、netless 铜）哈希也全部一致，0 个被误改。
- 原始基线 `_before.json` 中该网为 0 line / 0 via，本次回退等同撤销该网的加铜。
- 最终 dump 的 availability 全部 `available`、`identityVerified=true`，无 staleRisk（即时回读有 staleRisk，属 rip-up 后预期，权威流程处理后消失）；板框仍为既有 AABB 近似告警。

## 3. DRC 前后（权威 JSON）

| 项目 | 原始基线 `_before_drc.json` | 清理前 `_final_chunks_drc.json` | 清理后 `_final_cleanup_drc.json` |
|---|---|---|---|
| passed | false | false | false（native 仍 false，因仍有 Connection Error；exit=1，JSON 已完整保留） |
| total | 624 | 281 | 282 |
| Connection Error | 624 | 280 | 282 |
| **Clearance Error** | **0** | **1** | **0 ✅** |
| 信号未连接点（Connection Error，排除 GND/+5V/+VLED） | 441 | 97 | **99** |
| 主控口径「信号未连接」（上述 + Clearance） | 441 | 98 | **99 = 98 + 1（目标网新增断线点）** |
| 电源未连接点（GND/+5V/+VLED） | 183 | 183 | 183（124/37/22，无变化） |
| C2_ADD_SEL1 违规/断线点 | 2（Connection Error） | 1（Board Outline to Via Clearance，0.203mm<0.3mm） | 2（均为 Teardrop 断连提示，x=71.15/-2555.66 与 617.34/-2420.27 mil） |
| 其它 130 目标网残余 DRC 违规 | 每网 5 | 0 | **0（130/130 保持连通）** |

算术对账：
- Clearance 1→0，清理前 total 281 = 280 CE + 1 Clearance；清理后 281−1+2=282，全部为 Connection Error。
- 目标网 0→2 个 Teardrop 断连点，使信号未连接 CE 97→99；加上 Clearance 归零，主控口径 98（97 CE + 1 Clearance）→99（99 CE + 0 Clearance），即「98 + 该网 1 个新增断线点」。
- DRC 变化网集合 = `{/B06_S08_CONV2/C2_ADD_SEL1}`，其余网逐网计数不变。
- `pcb drc` exit=1 属预期（native passed=false，因仍有 282 条 Connection Error）。

## 4. 固定对象核对（sort_keys SHA-256，前后一致）

| 对象 | 清理前 = 清理后 | 结果 |
|---|---|---|
| components（108 器件） | `9008572c3126abc1…` | MATCH |
| outline（AABB 近似板框） | `785f2eecddfcdf2c…` | MATCH |
| silk（324 项） | `e5ec0a457680f573…` | MATCH |
| rules | `4d48420623a64bc0…` | MATCH |
| copperLayers | 6 → 6 | MATCH |

与 `_after_chunks.json` 的对应哈希逐项一致；`config.inf` 未修改。

## 5. 保存与重载

- `pcb save`：`ok=true`、`result.saved=true`（`_cleanup_save.log`）。
- `doc reload 8b2be0a7c5d0d05d --json`：`status=passed`、`saved=true`、`closed=true`、`reloaded=8b2be0a7c5d0d05d`、`ready=true`、componentCount=108、stableSamples=2（`_cleanup_reload.log`）。save/close/reopen/ready 各步均成功，未触发超时，无需 `force-recover`。
- **saved = true**。
- 窗口 UUID：`f207b44c-76a8-42e8-8607-a03725995795`；终检 health 确认该窗口在线、`connectorVersionOk=true`、活动文档仍为 `8b2be0a7c5d0d05d`（`_final_health.log`）。

## 6. 异常与说明

1. **rip-up 脚本断言调试**：验证脚本初次运行因 argv 前缀切片索引写错（`[:7]`/`[:8]` 与 `argv[8]`）在 dry-run 阶段自校验失败并退出，未发出任何写命令；修正后 dry-run 与正式执行均 PASS，正式 `--net` 参数完整正确。
2. **staleRisk**：rip-up 后即时 dump 报告引擎状态陈旧（预期）；已按权威流程 save → doc reload → 再次 dump/DRC，最终快照无 staleRisk。
3. **目标网断线点 2 vs 原始基线 2**：整网回退后 DRC 报 2 个 Teardrop 断连提示，与原基线数量相同；该网按决策留待用户手动处理，未尝试修复。
4. **板框 AABB 近似**：dump 仍提示非矩形板框的 AABB 近似（`unexpected-start:R`），属既有退化；Clearance 归零后不再触发该违规。
5. 未使用 autoroute / route-short / GUI 自动布线，未追加任何其它板或网，未修改 config.inf。

## 7. 证据路径（相对 `D:\Document\tempPrj\74Series-CNN`）

- 清理前备份：`tools/routing_batch/applied/B06-4_CONV2/_before_cleanup.json`（+`.capture.json`、stdout/stderr 日志）
- rip-up 脚本 / dry-run / 执行日志 / 结果：`.../_ripup_cleanup.py`、`.../_cleanup_ripup_dryrun.log`、`.../_cleanup_ripup.log`、`.../_cleanup_ripup_result.json`
- rip-up 后即时回读：`.../_readback_after_ripup.json`（+stdout/stderr 日志）
- 即时回读核对：`.../_verify_readback.log`
- 保存 / 重载：`.../_cleanup_save.log`、`.../_cleanup_reload.log`
- 清理后权威回读：`.../_after_cleanup.json`（+`.capture.json`、stdout/stderr 日志）
- 清理后 DRC：`.../_final_cleanup_drc.json`（+`.stderr.log`）
- 独立终检：`.../_verify_cleanup.py`、`.../_verify_final.log`
- 终检 health：`.../_final_health.log`
- 本报告：`.../_CLEANUP_REPORT.md`
