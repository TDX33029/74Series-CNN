# B06-5_CONV2 — 6 违规网回退清理报告

- 板：B06-5_CONV2（PCB88），板 uuid `8f37d401e8303546`
- 工程：74CNN-BRD，工程 uuid `86c1d8c59be2462ebb49fab075a5c297`
- EDA 窗口 W：`90e25c0d-fd1b-40f5-8159-62668a3751d9`（全程未变；rip-up / save / reload / dump / DRC / 终检 health 均为同一 UUID，活动文档始终为 `8f37d401e8303546`）
- 结论：**仅回退 6 个违规网；Clearance 由 8 归零；其它 179 个已应用网的 copper 逐网 lines/vias 哈希与清理前 179/179 完全一致、DRC 残余 0；6 目标网铜归零；固定对象（元件/板框/丝印/规则/层数）前后哈希 MATCH；saved=true、reload=passed。6 网留待用户手动处理，未重新布线、未重新应用任何 plan。**

## 1. 操作范围

| 项目 | 值 |
|---|---|
| rip-up 网数 | **6** |
| 目标网 | `/B06_S08_CONV2/C2_MX1_9`、`/B06_S08_CONV2/C2_SP_LAST`、`/B06_S08_CONV2/C2_T1_4`、`/B06_S08_CONV2/C2_T1_6`、`/B06_S08_CONV2/C2_WA_C0`、`C2_ACC17`（注意最后一个无 `/B06_` 前缀） |
| rip-up 结果 | `ok=true`、`skippedLockedTotal=0`、`lines.requested=145`、`vias.requested=21`、`arcs.requested=0`，`nets` 数组恰为上述 6 网 |
| 是否裸 rip-up / 全板 rip-up | 否（显式 6 个 `--net`，无省略） |
| 是否重新布线 / autoroute / route-short | 否 |
| 是否重新应用任何 plan | 否 |
| 是否修改 config.inf | 否 |
| 是否涉及其它板或网 | 否 |

执行前在 fresh dump（`_before_cleanup.json`，capture window/doc 与目标一致、`identityVerified=true`）中逐网核验：6 网名精确匹配均唯一；相似名检查发现 `/B06_S08_CONV2/C2_SP_LAST` 存在前缀相近网 `/B06_S08_CONV2/C2_SP_LAST_LO_N`（该网不在回退名单，事后单独核验其 copper 哈希未变）。manifest（185 网唯一）中 6 网各出现 1 次。使用 Python `subprocess` argv 列表逐项传 `--net`，规避 Git Bash 把 `/B06_...` 转义为 `C:/Program Files/Git/...`；dry-run 与正式执行的 argv 均经断言校验（见 `_cleanup_ripup_dryrun.log`、`_cleanup_ripup.log`、`_cleanup_ripup_result.json`、`_ripup_cleanup.py`）。

## 2. Copper 计数与逐对象哈希

规范化哈希 = `sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False))`；逐网对 lines+vias 先规范化再聚合计算，同时核对计数。

| 快照 | 全板 lines | 全板 vias | arcs | 6 目标网 lines | 6 目标网 vias |
|---|---|---|---|---|---|
| `_before_cleanup.json`（清理前） | 2505 | 259 | 0 | 145（7+38+17+24+30+29） | 21（0+7+2+3+4+5） |
| `_readback_after_ripup.json`（rip-up 后即时回读） | 2360 | 238 | 0 | **0** | **0** |
| `_after_cleanup.json`（save→reload 后权威回读） | 2360 | 238 | 0 | **0** | **0** |

- 全板变化恰为 −145 lines / −21 vias，全部属于 6 个回退网；无额外铜被改动。
- 185 目标网中：**除回退网外 179 网的 lines/vias 逐对象哈希 179/179 完全一致**（计数与哈希双校验）；全板所有非回退网（含 3 个计划外网、前缀相近的 `C2_SP_LAST_LO_N` 及 netless 铜）哈希也全部一致，0 个被误改。
- 即时回读有 `staleRisk`（rip-up 后预期）；按权威流程 save→doc reload 后 `_after_cleanup.json` 无 staleRisk，availability 全部 available、`identityVerified=true`。
- 板框仍为既有 AABB 近似告警（`unexpected-start:R`），非本次引入。

## 3. DRC 前后（权威 JSON）

| 项目 | 原始基线 `_before_drc.json` | 清理前 `_final_chunks_drc.json` | 清理后 `_final_cleanup_drc.json` |
|---|---|---|---|
| passed | false | false | false（native 仍 false，因仍有 Connection Error；exit=1，JSON 已完整保留） |
| total | 671 | 256 | 298 |
| Connection Error | 671 | 248 | 298 |
| Clearance Error | 0 | **8** | **0 ✅** |
| 信号未连接点（Connection Error，排除 GND/+5V/+VLED） | 430 | 7 | **57** |
| 电源未连接点 | 241 | 241 | 241（无变化） |

算术对账（权威 DRC）：
- Clearance 8→0，8 项全部为 `Board Outline to Track/Via`（0.127/0.203mm<0.3mm，AABB 板框近似）。
- 信号未连接点 7→57，新增 **50** 点全部来自 6 个回退网：`C2_MX1_9` 2、`C2_SP_LAST` 16、`C2_T1_4` 4、`C2_T1_6` 6、`C2_WA_C0` 10、`C2_ACC17` 12（其中 48 项为 Teardrop 断连提示、2 项为 TH Pad 断连：`C2_WA_C0/J20505_46`、`C2_ACC17/J20505_48`）。
- 主控口径「信号未连接 15」与实际权威 DRC 清理前值 **7** 不符：实测基线为 7（3 个计划外网 `C2_SP_TC0` 3 + `C2_W_ADDR4` 2 + `C2_W_ADDR5` 2），报告采用实测值；最终实测 57 = 7 + 50。
- DRC 变化网集合 = 上述 6 网，其余网逐网计数不变；其它 179 目标网残余违规 **0/179**。
- `pcb drc` exit=1 属预期（native passed=false，因仍有 298 条 Connection Error）。

## 4. 固定对象核对（sort_keys SHA-256，前后一致）

| 对象 | 清理前 = 清理后 | 结果 |
|---|---|---|
| components（111 器件） | `f9da2ea7f7818d9c…` | MATCH |
| outline（AABB 近似板框） | `785f2eecddfcdf2c…` | MATCH |
| silk（333 项） | `6a1937cd1e60083f…` | MATCH |
| rules | `4d48420623a64bc0…` | MATCH |
| copperLayers | 6 → 6 | MATCH |

与 `_after_chunks.json` 的对应哈希逐项一致；`config.inf` 未修改。

## 5. 保存与重载

- `pcb save`：`ok=true`、`result.saved=true`（`_cleanup_save.log`）。
- `doc reload 8f37d401e8303546 --json`：`status=passed`、`saved=true`、`closed=true`、`reloaded=8f37d401e8303546`、`activeRestored=8f37d401e8303546`、`ready=true`、componentCount=111、stableSamples=2（`_cleanup_reload.log`）。save/close/reopen/ready 各步成功，未触发超时，**无需 `force-recover`**。
- **saved = true**。
- 终检 health（`_final_health.log`）：窗口 `90e25c0d-fd1b-40f5-8159-62668a3751d9` 在线、`connectorVersionOk=true`、活动文档仍为 `8f37d401e8303546`、工程 `74CNN-BRD`。

## 6. 异常与说明

1. 回退脚本 dry-run 初次因 argv 前缀切片索引写错（`[:8]` 应为 `[:9]`）及 manifest 顺序断言过严而退出；两处均在 dry-run 阶段修正，**未发出任何写命令**；修正后 dry-run 与正式执行均 PASS，`--net` 参数完整正确。
2. rip-up 后即时回读的 `staleRisk` 属预期；已按权威流程 save → doc reload → 再次 dump/DRC，最终快照无 staleRisk。
3. 前缀相近网 `/B06_S08_CONV2/C2_SP_LAST_LO_N` 未回退，其 copper 哈希与清理前一致，未被误伤。
4. 报告给定的「信号未连接 15」与权威 DRC 实测基线 7 不符，按实测数据对账（7 + 50 = 57）；3 个计划外网 `C2_SP_TC0`/`C2_W_ADDR4`/`C2_W_ADDR5` 的 7 个真实断点属基线既有，保持未动。
5. 未使用 autoroute / route-short / GUI 自动布线，未追加任何其它板或网，未重新应用任何 plan，未修改 config.inf。6 个回退网按要求留待用户手动处理。

## 7. 证据路径（相对 `D:\Document\tempPrj\74Series-CNN`）

- 清理前备份：`tools/routing_batch/applied/B06-5_CONV2/_before_cleanup.json`（+`.capture.json`）
- rip-up 脚本 / dry-run / 执行日志 / 结果：`.../_ripup_cleanup.py`、`.../_cleanup_ripup_dryrun.log`、`.../_cleanup_ripup.log`、`.../_cleanup_ripup_result.json`
- rip-up 后即时回读与核对：`.../_readback_after_ripup.json`（+`.capture.json`、stderr）、`.../_verify_readback.log`
- 保存 / 重载：`.../_cleanup_save.log`、`.../_cleanup_reload.log`
- 清理后权威回读：`.../_after_cleanup.json`（+`.capture.json`、stderr）
- 清理后 DRC：`.../_final_cleanup_drc.json`（+`.stderr.log`）
- 独立终检：`.../_verify_cleanup.py`、`.../_verify_final.log`
- 终检 health：`.../_final_health.log`
- 本报告：`.../_CLEANUP_REPORT.md`
