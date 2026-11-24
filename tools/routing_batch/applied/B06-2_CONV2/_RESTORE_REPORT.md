# B06-2_CONV2 — 失败态恢复报告（rip-up back to baseline）

- 板：B06-2_CONV2 / PCB86，板 uuid `b4821cc3c9ac1c41`
- 工程：74CNN-BRD，工程 uuid `86c1d8c59be2462ebb49fab075a5c297`
- EDA 窗口 W：`f388944b-704a-43f8-8993-9f9c5edbb216`（全程未变，health 有效，1 个窗口）
- 恢复时间：2026-11-24 05:20Z–05:27Z
- 结论：**成功恢复到基线**（序列化前的实时铜皮已清除，基线哈希完全一致，并已 save 固化）

## 1. 前置核验（未发出 save）
- `easyeda health --project 74CNN-BRD`：daemon v1.19.0 / connector ok / 宿主 V4 主线 / 当前 pcb = 74CNN-BRD。
- `easyeda doc ls`：★ 前台文档 = PCB86 (`b4821cc3c9ac1c41`)。失败后已静置约 3 分钟。
- 基线 `_before.json`：108 components，copper.lines=1039，copper.vias=101；64 个目标网 lines=0 / vias=0；`semanticSha256=e42229aa99db48bca7bd1292ac59c5986ce998c7876895997d99d3732247d95c`。
- 基线 DRC `_before_drc.json`：total=513，全部 Connection Error；信号未连接 376；Clearance 0。

## 2. rip-up 执行（仅 64 个目标网，来源 `restore_nets.json`）
1. 首次调用：`easyeda pcb rip-up --net <64 网逗号串> --doc b4821cc3c9ac1c41 --window W --project 74CNN-BRD` → `ok=true`，lines.requested=659，vias=0，arcs=0，skippedLockedTotal=0。
   - **异常**：Git Bash 把首个网名 `/B06_S08_CONV2/C2_A0_0` 转义成 `C:/Program Files/Git/B06_S08_CONV2/C2_A0_0`，该网未被 rip 到。
2. 纠正：改用 Python `subprocess` argv 列表逐项传 `--net`（并设 `MSYS2_ARG_CONV_EXCL=*`），对全部 64 网重跑 → `ok=true`，nets 与 `restore_nets.json` **完全一致（missing=0, extra=0）**，lines.requested=36，vias=0，arcs=0，skippedLockedTotal=0。
   - 两轮共请求删除 695 条线（正式 apply 报告 linesCreated=685，多出的 36 条中的 10 条为迟到写入），证实失败写入线全部属于这 64 网。
3. 等待 6 秒（吸收迟到写入）后 dump `_restored_check.json`。

## 3. 保存前比对（`_restored_check.json` vs `_before.json`）
规范化规则：`sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode('utf-8'))`（与 `verify_applied.py` 的 `canon` 一致）。

| 项目 | 基线 | 恢复后 | 结果 |
|---|---|---|---|
| copper.lines | 1039 | 1039 | 数量一致 |
| copper.lines SHA-256 | `67c38308c4ff205fe0b12229e1982b7f7bb9df599cc147a4653f64a5486fc345` | 同左 | MATCH |
| copper.vias | 101 | 101 | 数量一致 |
| copper.vias SHA-256 | `56da9969087f98e8165f82f4cd5af5b52a4d9463d9ae718c02b43fc1e7be867a` | 同左 | MATCH |
| copper 整体 SHA-256 | `5353b06bc4fb5ac4605dcb4696b27ae64f9dc5136eead1d772015c60480e8ad7` | 同左 | MATCH |
| components SHA-256 (16) | `31c524163c1c4e12` | `31c524163c1c4e12` | MATCH |
| outline SHA-256 (16) | `785f2eecddfcdf2c` | `785f2eecddfcdf2c` | MATCH |
| silk SHA-256 (16) | `ad081c8065ca4f76` | `ad081c8065ca4f76` | MATCH |
| semanticSha256 | `e42229aa99db48b…d3732247d95c` | 同左 | MATCH |
| 64 目标网 copper | lines=0, vias=0 | lines=0, vias=0 | MATCH |

仅时间戳 / capture provenance / dump label 不同（基线 `project="74CNN-BRD"`，本次 check dump 用 label `restored-check`）；所有语义对象完全一致 → 满足第 3 步门禁，才发出 save。

## 4. 固化与最终验证
- `easyeda call pcb.save --payload '{}' --doc … --window W --project 74CNN-BRD` → `ok=true`, **`saved=true`**（req_20500，05:23:53Z）。此前从未 save。
- `easyeda doc reload b4821cc3c9ac1c41 … --json`：saved=true、closed=true，但 close-settle 阶段 `document.current` 18s 超时（context deadline exceeded），未执行 reopen；前台回落到 PCB83。
  - 恢复：`easyeda doc open b4821cc3c9ac1c41 --doc … --window W --project 74CNN-BRD --json` → `ready=true`，`active.documentUuid=b4821cc3c9ac1c41`，达到与 reload 等效的保存后全新回读状态。之后 dump 无 staleRisk 警告。
- `_after_restore.json`（reopen 后 fresh dump）：lines=1039 / vias=101，lines、vias、copper、components、outline、silk、semanticSha256 与 `_before.json` 全部 MATCH；64 目标网 lines=0 / vias=0。
- `_final_restore_drc.json`：`passed=false`, total=513, counts={"Connection Error":513}；**信号未连接=376，Clearance=0**；violations 列表与基线哈希完全一致（16 位 `fc2eb23c1bea575f`）。`pcb drc` 退出码 1 属预期（native passed:false）。
- `python -I tools/routing_batch/_selfcheck/verify_applied.py tools/routing_batch/applied/B06-2_CONV2` 退出码 1：`FileNotFoundError: _final_drc.json`。该脚本面向“apply 成功”命名（`_after.json` / `_final_drc.json`），本恢复任务产出为 `_after_restore.json` / `_final_restore_drc.json`，故按任务要求以人工核对为准；上述人工核对全部通过。

## 5. 异常与边界
- 首次 rip-up 的 Git Bash 路径转义已纠正；第二轮 nets 清单严格等于 64 个目标网。
- 迟到写入 10 条（695−685）已在第二轮一并删除，最终 dump 证实归零。
- `doc reload` 部分失败（close-settle 超时）已用 `doc open` 恢复；未重新应用任何 plan，未使用 autoroute / route-short，未修改 config.inf，未处理任何其他板。
- 板框仍为 AABB 近似（连接器 outline 格式告警），与基线完全相同，非本次引入。
- 保存后未再发出任何写操作。

## 6. 证据路径（相对 `D:\Document\tempPrj\74Series-CNN`）
- `tools/routing_batch/applied/B06-2_CONV2/restore_nets.json`（64 目标网）
- `tools/routing_batch/applied/B06-2_CONV2/_before.json`, `_before_drc.json`（基线）
- `tools/routing_batch/applied/B06-2_CONV2/_ripup.log`, `_ripup_retry.log`（两轮 rip-up）
- `tools/routing_batch/applied/B06-2_CONV2/_restored_check.json`（保存前比对）
- `tools/routing_batch/applied/B06-2_CONV2/_save.log`（saved=true）, `_reload.log`（部分失败）, `_reopen.log`（恢复）
- `tools/routing_batch/applied/B06-2_CONV2/_after_restore.json`（保存重载后 dump）
- `tools/routing_batch/applied/B06-2_CONV2/_final_restore_drc.json`（最终 DRC）
- `tools/routing_batch/applied/B06-2_CONV2/_verify_applied_restore.log`（脚本命名不适配的说明）
