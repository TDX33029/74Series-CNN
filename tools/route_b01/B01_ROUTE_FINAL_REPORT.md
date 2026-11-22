# B01_SUPERVISOR 整板布线执行报告

- 工程：`74CNN-BRD`（projectUuid `86c1d8c59be2462ebb49fab075a5c297`）
- 文档：B01 PCB，`uuid=564310954c577de3`
- 工具：easyeda CLI v1.19.0 / daemon v1.19.0 / 连接器 1.19.0 / EasyEDA Pro 4.1.105
- 授权：用户已明确授权 B01 整板布线；所有写操作带 `--project 74CNN-BRD --doc 564310954c577de3`，串行执行、间隔 2–3 秒
- 执行结果：**失败（按任务规则回滚）**。布线引入 23 条 Clearance Error（含跨网 0 mil 真短路），已用 `pcb rip-up` 全数回滚并恢复干净基线。

---

## 1. 写前基线确认

- `tools/route_b01/B01_clean_baseline.json` 可读，`semanticSha256=c41e65a050445d948dc5bd821caf8ebd0df18d6c6d19d7dc13fcc43a0d291b03`（与主控给定值一致）。
  - 注：文件**字节** sha256 为 `5059e3e8…a421f`（见同名 `.capture.json`）；主控给出的 `c41e65a0…` 是去掉时间戳后的**语义**哈希，两者不矛盾。
- 基线内容：125 元件、走线 0、过孔 0、4 铜层（Top1/Bottom2/Inner1=15/Inner2=16）、227 网络、752 引脚。
- `easyeda health`：status=found，文档上下文正确，writeHealth degraded=false。

## 2. 布线命令与返回

### 2.1 整板单次 autoroute（失败：连接器硬超时）

```
easyeda pcb autoroute --project 74CNN-BRD --doc 564310954c577de3 --timeout 15m --optimize completion --ignore-net GND
```

- 引擎启动后连接器在 **600000 ms（10 分钟）** 硬上限处返回 `context deadline exceeded`，输出明确警示「write state is UNKNOWN (it may still land) — read back before any retry」。
- 随后连接器队列被 `pcb.route.auto (req_184)` 阻塞约 5 分钟，所有读操作返回 `CONNECTOR_QUEUE_BLOCKED`；未盲目重发写操作，等待队列自行排空。
- 队列排空后回读：`track-list count=0`、`via-list count=0` —— **本次写未落地**，板子仍为干净态。
- 根因之一：操作期间窗口 `pageVisibility` 变为 `hidden`（后台窗口是已知 handler 卡死场景）；已用 `doc switch` 重新激活文档。

### 2.2 分批 autoroute（主控指定 fallback）

排除 3 个电源网 `GND / +5V / +VLED`（预期后续铺铜处理），对其余 **224** 个网络按每批 15 网串行调用：

```
easyeda pcb autoroute --project 74CNN-BRD --doc 564310954c577de3 --timeout 15m --optimize completion \
  --ignore-net GND --ignore-net +5V --ignore-net +VLED --net <批次网络…>
```

共 15 批（0–14）：

| 批次 | 结果 | successNetsCount | failedNets | 耗时 | 新建 tracks / vias |
|---|---|---|---|---|---|
| 0 | OK | 15/15 | 无 | 25.0s | 88 / 0 |
| 1 | OK | 15/15 | 无 | 50.4s | 111 / 5 |
| 2 | OK | 15/15 | 无 | 62.9s | 141 / 3 |
| 3 | OK | 15/15 | 无 | 64.1s | 109 / 7 |
| 4 | OK | 15/15 | 无 | 56.0s | 100 / 3 |
| 5 | OK | 15/15 | 无 | 338.6s | 219 / 19 |
| 6 | FAIL | 0/15 | 全批 | — | 0 / 0 |
| 7 | FAIL | 0/15 | 全批 | — | 0 / 0 |
| 8 | FAIL | 0/15 | 全批 | — | 0 / 0 |
| 9 | FAIL | 0/15 | 全批 | — | 0 / 0 |
| 10 | FAIL | 0/15 | 全批 | — | 0 / 0 |
| 11 | OK | 14/15 | `UNCONNECTED-(U1023-TC-PAD15)` | 24.1s | 88 / 5 |
| 12 | OK | 15/15 | 无 | 18.5s | 77 / 7 |
| 13 | FAIL | 0/15 | 全批 | — | 0 / 0 |
| 14 | OK | 14/14 | 无 | 21.7s | 95 / 8 |

- 成功批次合计 **133/134 网布通**（成功率 99.25%）；按全部非电源网计 133/224 ≈ 59.4%，按全部 227 网计 133/227 ≈ 58.6%。
- 失败批次 6/7/8/9/10/13（共 90 网）返回 `autoRouting changed nothing (router report: undefined)`。对批次 10 前 5 网缩小重试，路由器明确回执 `success=true, totalNetsCount=5, successNetsCount=0, failedNets=[全部5网], duration=489ms` —— 属于引擎判定这些网络不可布，而非连接器假失败（该批含大量 `UNCONNECTED-*` 单脚网，天然无 ratline）。

失败网络清单见附录 A 及 `tools/route_b01/_route_batch_*.txt`。

## 3. 布线后现场回读（回滚前）

- 保存重载：`easyeda doc reload 564310954c577de3 --project 74CNN-BRD --json` → `status=passed`、`saved:true`、`readiness.ready=true`、125 元件。
- `pcb track-list`：`count=1061`，`arcCount=0`；`pcb via-list`：`count=58`（较批次累计 1028/57 略多，为 save/reload 后引擎在 T 接点拆分走线所致）。
- 原生 `pcb drc --json --timeout 180`：`passed:false`，`total=499`，`{"Clearance Error": 23, "Connection Error": 476}`（Connection Error 由基线 760 降至 476）。
- `pcb dump --out tools/route_b01/B01_routed.json`：125 元件、`routedLines=1061`、4 铜层；与干净基线逐字段比对：
  - 元件数 125→125，集合相同，`primitiveId/x/y/rotation/layer` **0 处差异**（含已修复的 U1006/U1020 未回弹）；
  - 固定对象（`LED*/Q*/R*/RP*/J*` 共 99 个）**0 处变化**；
  - 板框 bbox 完全一致；铜层数 4→4。

### 3.1 Clearance Error 明细（23 条，必须为 0）

| objType | 条数 |
|---|---|
| TearDrop to Track | 17 |
| TearDrop to Via | 3 |
| Hole to TearDrop | 3 |

层分布：Inner2 13 / Inner1 6 / Bottom 4。多条 `distance is 0mil`，即**跨网真短路**（例如 `/B01_S01_SUPERVISOR/MC13` 泪滴 ↔ `RESULT1` 走线 0 mil、`ERROR_CODE3` ↔ `ERROR_CODE1` 0 mil、`RESULT_IN1` ↔ `RESULT_IN2` 0 mil）。

根因：干净基线中残留 **179 个泪滴对象**（见 `B01_FIX_CLEAN_REPORT.md` §4.6，旧走线清除时未被 `pcb clear --only routing,copper` 枚举，且 `dump --include-copper` 不列出）。这些孤立泪滴不属于路由器可见铜障碍，官方路由器在 Inner1/Inner2/Bottom 布线时直接压到它们上面。`pcb teardrop-delete-plan` 仅处理旧 line-shaped teardrop 计划，不覆盖此类原生 TEARDROP 对象；无安全的 typed 删除路径。

## 4. 回滚（按任务规则 5 执行）

由于 `Clearance Error=23 > 0`，不保留坏结果，执行：

```
easyeda pcb rip-up --project 74CNN-BRD --doc 564310954c577de3
```

- 返回 `ok:true`：`lines.requested=1061`、`vias.requested=58`、`arcs.requested=0`、`skippedLockedTotal=0`。
- `doc reload ... --json` → `status=passed`、`saved:true`、`readiness.ready=true`、125 元件。
- 回读：`track-list count=0`、`arcCount=0`；`via-list count=0`。
- DRC：`{"Connection Error": 877}` —— **Clearance Error = 0**。
- `pcb dump --out tools/route_b01/B01_rollback_verify.json`：`semanticSha256=c41e65a050445d948dc5bd821caf8ebd0df18d6c6d19d7dc13fcc43a0d291b03`，与干净基线**完全一致**；125 元件、`routedLines=0`、4 铜层。

说明：回滚后 Connection Error 计数为 877，高于早期基线报告的 760；两次 DRC 超时设置不同（120s vs 180s），且 DRC 计数受 ratline 重算影响，属未布线态的统计差异，不影响 `Clearance=0` 与「语义哈希与干净基线完全一致」这两项权威判据。

## 5. 结论

| 判据 | 结果 |
|---|---|
| 有实际走线 tracks>0 | 布线后曾达 1061（已按规则回滚，现为 0） |
| DRC Clearance=0 | 布线后为 23（失败）→ 回滚后 0（通过） |
| 固定对象零变化 | 通过（99 个固定对象 + 板框 + 125 元件均零变化） |
| saved:true | 通过（多次 reload 均 saved:true） |
| 布通率 | 成功批次 133/134；整体 133/224（非电源网）；最终因回滚为 0 |
| failedNets | 批次 6/7/8/9/10/13 共 90 网 + 批次 11 的 `UNCONNECTED-(U1023-TC-PAD15)` |
| 是否成功 | **否** —— 按任务规则 5 回滚，板子恢复干净基线 |

## 6. 给主控的建议（未执行，待决策）

1. 先处理 179 个残留原生泪滴对象（无 typed 删除路径；需主控决定是否允许非常规手段或改由人工在 EDA 内删除），再重跑整板布线，预计可消除本次 23 条 Clearance Error。
2. 或改用 `--layers 1,2` 仅顶/底两层布线规避 Inner1/Inner2 的泪滴（但 Bottom 仍有 4 条冲突，需配合泪滴清理）。
3. 对 90 个 `UNCONNECTED-*` / `TC*` / `$1N*` 不可布网络，先确认是否单脚网/NC；若为单脚网则无需布线，可从布线集合剔除以免拖慢路由器。

---

## 附录 A：失败批次网络清单

以下 6 批（共 90 网）由路由器判定不可布（`successNetsCount=0`）：

### batch 6（15 网，全部失败）
`/B01_S01_SUPERVISOR/START_S`、`/B01_S01_SUPERVISOR/IMG_RDY_S`、`/B01_S01_SUPERVISOR/MDL_RDY_S`、`FC1_DONE`、`/B01_S01_SUPERVISOR/ST3`、`/B01_S01_SUPERVISOR/TIMEOUT_I`、`UNCONNECTED-(U1003-Q7-PAD19)`、`UNCONNECTED-(U1003-Q6-PAD16)`、`UNCONNECTED-(U1003-Q5-PAD15)`、`CLK`、`RESET_N`、`/B01_S01_SUPERVISOR/MCR0`、`/B01_S01_SUPERVISOR/MCR1`、`/B01_S01_SUPERVISOR/MCR2`、`/B01_S01_SUPERVISOR/MCR3`

### batch 7（15 网，全部失败）
`/B01_S01_SUPERVISOR/MCR4`、`/B01_S01_SUPERVISOR/BUSY_I`、`/B01_S01_SUPERVISOR/DONE_I`、`/B01_S01_SUPERVISOR/RESULT_VALID_SET`、`/B01_S01_SUPERVISOR/ERROR_I`、`/B01_S01_SUPERVISOR/MCR15`、`UNCONNECTED-(U1006-Y0-PAD15)`、`/B01_S01_SUPERVISOR/ERRCODE2`、`/B01_S01_SUPERVISOR/ERRCODE3`、`/B01_S01_SUPERVISOR/ERRCODE1`、`/B01_S01_SUPERVISOR/ERRCODE0`、`UNCONNECTED-(U1008-Y7-PAD11)`、`BUSY`、`/B01_S01_SUPERVISOR/RESULT_VALID_I`、`DONE`

### batch 8（15 网，全部失败）
`RESULT_VALID`、`ERROR`、`UNCONNECTED-(U1010-Q4-PAD15)`、`UNCONNECTED-(U1010-Q5-PAD14)`、`UNCONNECTED-(U1010-Q6-PAD13)`、`UNCONNECTED-(U1010-Q7-PAD12)`、`START`、`/B01_S01_SUPERVISOR/START_S1`、`UNCONNECTED-(U1011A-~{Q}-PAD6)`、`UNCONNECTED-(U1011B-~{Q}-PAD8)`、`UNCONNECTED-(U1012A-~{Q}-PAD6)`、`UNCONNECTED-(U1012B-~{Q}-PAD8)`、`/B01_S01_SUPERVISOR/RESULT_VALID_CLEAR_N`、`/B01_S01_SUPERVISOR/NOT_RESULT_VALID_SET`、`UNCONNECTED-(U1013A-~{Q}-PAD6)`

### batch 9（15 网，全部失败）
`UNCONNECTED-(U1013B-Q-PAD9)`、`UNCONNECTED-(U1013B-~{Q}-PAD8)`、`/B01_S01_SUPERVISOR/READY_I`、`UNCONNECTED-(U1015-PAD11)`、`UNCONNECTED-(U1015-PAD8)`、`/B01_S01_SUPERVISOR/NOT_TIMEOUT_CLR`、`/B01_S01_SUPERVISOR/TC7`、`/B01_S01_SUPERVISOR/TC6`、`/B01_S01_SUPERVISOR/TC5`、`/B01_S01_SUPERVISOR/TC4`、`/B01_S01_SUPERVISOR/TC_CARRY1`、`/B01_S01_SUPERVISOR/TC11`、`/B01_S01_SUPERVISOR/TC10`、`/B01_S01_SUPERVISOR/TC9`、`/B01_S01_SUPERVISOR/TC8`

### batch 10（15 网，全部失败）
`/B01_S01_SUPERVISOR/TC_CARRY2`、`/B01_S01_SUPERVISOR/TC15`、`/B01_S01_SUPERVISOR/TC14`、`/B01_S01_SUPERVISOR/TC13`、`/B01_S01_SUPERVISOR/TC12`、`/B01_S01_SUPERVISOR/TC_CARRY3`、`/B01_S01_SUPERVISOR/TC19`、`/B01_S01_SUPERVISOR/TC18`、`/B01_S01_SUPERVISOR/TC17`、`/B01_S01_SUPERVISOR/TC16`、`/B01_S01_SUPERVISOR/TC_CARRY4`、`/B01_S01_SUPERVISOR/TC23`、`/B01_S01_SUPERVISOR/TC22`、`/B01_S01_SUPERVISOR/TC21`、`/B01_S01_SUPERVISOR/TC20`

### batch 13（15 网，全部失败）
`$1N2387`、`$1N2388`、`$1N2394`、`$1N2395`、`$1N2401`、`$1N2402`、`$1N2408`、`$1N2409`、`$1N2415`、`$1N2416`、`$1N2422`、`$1N2423`、`$1N2307`、`$1N2314`、`$1N2321`

### 另有批次 11 单网失败
`UNCONNECTED-(U1023-TC-PAD15)`
