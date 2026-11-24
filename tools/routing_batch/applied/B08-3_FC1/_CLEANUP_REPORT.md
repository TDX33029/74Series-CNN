# B08-3_FC1 收尾清理报告（仅回退 2 个违规网）

- 板名：B08-3_FC1（EDA 文档 PCB113），板 uuid：`02934d45a8fe13ce`
- 工程：74CNN-BRD，工程 uuid：`86c1d8c59be2462ebb49fab075a5c297`
- EDA 窗口：`4a330d26-1aca-4d26-b7ee-cb89d4ac36b5`（force-recover 后新窗口，任务开始与结束时均核验有效、project=74CNN-BRD、doc=02934d45a8fe13ce、pageVisibility=visible、connector ok）
- 任务性质：收尾清理。仅回退 2 个 Clearance 违规网，其余 138 个已应用网的布线全部保留；未重新布线、未使用 autoroute/route-short、未重新应用任何 plan、未追加任何其他板或网、未修改 config.inf。

## 回退范围与理由

终检 8 项 Clearance 违规全部为 `Board Outline to Track/Via`，距离 0.212 mm（线）/ 0.034 mm（过孔）< 0.3 mm，根因为本板 outline 为 AABB 近似（连接器报告 `outline format unexpected-start:R`、`board outline is an AABB approximation`），与 B04-1/B06-2/B08-2 同类。按决策仅回退下列 2 网：

| 网名 | 清理前铜 | Clearance 违规项 |
|---|---|---|
| `/B08_S09_FC1/FC_A_LAT5` | 14 线 / 2 过孔 | 3 项 Board Outline to Track |
| `/B08_S09_FC1/FC_B1_D5` | 22 线 / 4 过孔 | 3 项 Board Outline to Track + 2 项 Board Outline to Via |

## 执行与回读

1. **备份**：`pcb dump --include-copper --out _before_cleanup.json`，capture identityVerified=true、doc/window 匹配；semanticSha256 `797409ef7141d3bf1ffe6bb7e37f1ef6fbaa82e56d77dc0927cac1768c1171b6`，与前一终检 `_after_chunks.json` 完全一致（铜逐网哈希、固定对象哈希均 MATCH）。
2. **dry-run 核验网名**：从新备份中精确匹配两网名，确认存在且分别含 14 线/2 过孔与 22 线/4 过孔，无相近歧义名。
3. **rip-up**：用 Python subprocess argv 列表传参（避免 Git Bash 把 `/B08_...` 转义成 `C:/Program Files/Git/...`），执行 `pcb rip-up --net /B08_S09_FC1/FC_A_LAT5 --net /B08_S09_FC1/FC_B1_D5 --window 4a330d26-... --project 74CNN-BRD --doc 02934d45a8fe13ce`。结果 `ok=true`、`req_58037`、删除 36 线 / 6 过孔、`skippedLockedTotal=0`，与两网铜数完全吻合；未裸 rip-up。
4. **回读（`_post_ripup_readback.json`）**：两网铜均为 0；其余 138 个已应用网逐网 lines/vias 哈希 138/138 MATCH；无额外网；固定对象（元件 107、板框 3、丝印 321、规则 10、铜层 6）全部 MATCH。该次 dump 报 staleRisk（rip-up 后未 reload），故仅用于回退即时核对，权威性以 reload 后 dump 为准。
5. **保存与重载**：`pcb save` → `saved=true`；`doc reload 02934d45a8fe13ce` 成功（saved → closed → reopened），无超时/降级，未使用 recover/force-recover；reload 后 `doc ready` 可读 107 个稳定元件，health 仍为同一窗口/同一 doc、visible、ok。
6. **权威终检**：reload 后重新 dump `_after_cleanup.json`（无 staleRisk，capture identityVerified=true）与 DRC `_final_cleanup_drc.json`。

## 前后铜计数

| 状态 | 线 | 过孔 |
|---|---:|---:|
| 清理前（`_before_cleanup.json`） | 2898 | 385 |
| 清理后（`_after_cleanup.json`，reload 后权威） | 2862 | 379 |
| 差值 | -36 | -6 |

`/B08_S09_FC1/FC_A_LAT5`、`/B08_S09_FC1/FC_B1_D5` 清理后均为 0 线 / 0 过孔；其余 138 网逐网 lines/vias 哈希 0 处不一致；额外网铜 0。

## DRC 前后对比（权威回读）

| 指标 | 清理前（`_final_chunks_drc.json`） | 清理后（`_final_cleanup_drc.json`） |
|---|---:|---:|
| 违规总数 | 340 | 346 |
| 规则分布 | Connection Error 332 + Clearance Error 8 | Connection Error 346（Clearance 0） |
| 信号未连接（排除 GND/+5V/+VLED） | 202 | **216** |
| 信号未连接网数 | 78 | 78（不含回退 2 网仍为 78） |
| GND / +5V / +VLED | 130 | 130（未变） |
| Clearance 类 | **8** | **0** |

- 新增未连接点均来自回退的 2 网：`FC_A_LAT5` +6、`FC_B1_D5` +8，合计 +14；202 + 14 = 216，与实测一致。
- 其余 138 个目标网在终检 DRC 中残余连接错误为 **0**（`other 138 target nets with residual connection errors: {}`）。
- DRC 原生 `passed=false`（因仍有 346 个 Connection Error，CLI 退出码 1），属预期；Clearance 已归零。

## 固定对象核对

清理前 vs reload 后权威 dump（`_verify_cleanup.log`）：元件 107 → 107、hash `d0cf9974fa8c96b7` MATCH；板框 3 → 3、hash `785f2eecddfcdf2c` MATCH；丝印 321 → 321、hash `d8cfd32b5e80d79e` MATCH；规则 10 → 10、hash `4d48420623a64bc0` MATCH；铜层数 6 → 6。排针 J、板框 layer 11、LED/Q/R/RP 等固定对象均未改动。

## saved

`pcb save` 返回 `ok=true, result.saved=true`（`_cleanup_save.json`）；`doc reload` 成功，因此清理结果已持久化并完成重载回读。

## 异常

- 无窗口断连、无连接器降级、无超时；未请求或使用 force-recover，未执行 taskkill。
- 唯一提示：rip-up 后的即时 dump 报 staleRisk（预期，因未 reload）；按权威流程 save → reload 后重新 dump，staleRisk 消失。
- DRC 退出码 1 为 `passed:false` 的设计（仍有 346 连接错误，其中 216 为信号未连接、130 为电源网），非执行异常。
- config.inf 未修改（该文件的 untracked 状态在任务开始前即存在）。

## 证据路径（相对 `tools/routing_batch/applied/B08-3_FC1/`）

- 备份：`_before_cleanup.json`、`_before_cleanup.json.capture.json`
- 回退：`_cleanup_ripup_result.json`（含 argv、响应）、`_post_ripup_readback.json`
- 保存/重载：`_cleanup_save.json`、`_cleanup_reload.json`、`_cleanup_health.txt`
- 权威终检：`_after_cleanup.json`、`_final_cleanup_drc.json`
- 独立复核：`_verify_cleanup.log`
- 历史对照（清理前）：`_after_chunks.json`、`_final_chunks_drc.json`、`_verify_final.log`、`_CHUNKS_REPORT.md`
