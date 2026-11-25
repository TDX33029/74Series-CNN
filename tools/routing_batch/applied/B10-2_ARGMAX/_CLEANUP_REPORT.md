# B10-2_ARGMAX 收尾清理报告（仅回退 3 个违规网）

- 工程：74CNN-BRD（uuid `86c1d8c59be2462ebb49fab075a5c297`）
- 板：B10-2_ARGMAX / PCB97（doc uuid `fbb1615f3c6c77ed`）
- 给定窗口 W：`bcbbf054-0cf1-44d4-9c62-32567f8f87cf`（回退/dry-run/save 在此窗口执行）
- 恢复后权威窗口：`c2ad79aa-a451-4c37-977b-97402420e222`（doc reload 失败后按授权 `--force-recover` 重建；后续 doc open/save/dump/DRC 在此窗口执行，identityVerified=true，工程/文档 UUID 与给定板一致）
- 所有 EDA 命令显式带 `--window`/`--project 74CNN-BRD`，写操作带 `--doc fbb1615f3c6c77ed`；rip-up 使用 Python subprocess argv 列表逐项传 `--net`；未修改 `config.inf`，未使用 `autoroute`/`route-short`，未重新应用任何 plan，未追加其它板或网。

## 1. 决定与范围

主控已独立复核 7 项 Clearance 全部来自 3 个网自身，无网间冲突。仅回退这 3 网，其余 214 已应用网保留：

| 网 | Clearance 项 |
|---|---|
| `/B10_S06_ARGMAX/SCORE19` | 1（同网 Hole to Hole 0mm，冗余过孔重叠） |
| `DATA7` | 1（同网 Hole to Hole 0mm） |
| `/B10_S12B_SCORELATCH/SCORE_L2` | 5（板框 AABB 近似：Board Outline to Track×3 / Via×1 / Hole×1） |

dry-run：`pcb nets` 256 网中 3 个目标网名各精确出现 1 次；`track-list`/`via-list` 与备份逐网铜数一致（37/7、34/7、56/8）。无裸 rip-up。

## 2. 回退执行与即时回读

3 次 `pcb rip-up --net <网名>` 均 `ok=true`，`skippedLockedTotal=0`；请求删除 lines/vias：37/7、34/7、56/8（合计 127 lines + 22 vias）。随即 `pcb dump --include-copper` → `_check_ripped.json`：

- 3 网铜全部为 0（lines=0、vias=0、arcs=0）
- 非目标 214 网按 lines/vias 规范化 SHA256 逐网比对：0 处不一致；铜网数 217→214，无新增网
- 元件/板框/丝印/规则规范化哈希 MATCH；`copperLayers=6`

## 3. 持久化、reload 与权威回读

`pcb save` 首次返回 `saved:true`；`doc reload <uuid>` 在 close 后 reopen 阶段 `document.open` 超时（partial/failedStage=reopen），普通 `doc switch`/`doc ready` 亦因连接器失去文档上下文失败。按已授权执行 `python tools/eda_recover.py --force-recover --doc fbb1615f3c6c77ed`（日志 `_cleanup_recovery.log`）；重启后 `project open` + `doc open <uuid>` 成功，新窗口 `c2ad79aa-a451-4c37-977b-97402420e222` 上下文即 74CNN-BRD / fbb1615f3c6c77ed，`project info` 验证通过。随后权威 dump `_after_cleanup.json`（identityVerified=true，sequential-response-boundaries）复核：

| 项目 | before | after | 结果 |
|---|---:|---:|---|
| lines | 3987 | 3860 | −127 |
| vias | 532 | 510 | −22 |
| arcs | 0 | 0 | — |
| copperLayers | 6 | 6 | 保持 |
| semanticSha256（去掉 capture/时间戳） | `9906c3bb…` | `f8ede1f6…` | 仅铜变化 |

固定对象规范化 SHA256（前 16 位）全部 MATCH：components `cd97620ca575f2ea`、outline `64ae964a10db9dc0`、silk `3b0ec4680a2305c7`、rules `d70e80be6519fa16`、availability `fedcfebee474bd7b`。权威 dump 中其它 214 网逐网 lines/vias 哈希不一致数 = 0；3 网 lines/vias = 0/0。reload 后再次 `pcb save` 返回 `saved:true`。

## 4. DRC 前后（权威 reload 后）

| 指标 | 清理前 `_final_chunks_drc.json` | 清理后 `_final_cleanup_drc.json` |
|---|---:|---:|
| 总违规 | 245 | 265 |
| Clearance Error | 7 | **0** |
| Connection Error | 238 | 265 |
| 信号未连接（排除 GND/+5V/+VLED） | 85（主控口径 78 + 7 项 Clearance 代理计数） | **105**（78 基线 + 27 新增断线点） |
| 电源违规（GND/+5V/+VLED） | 160 | 160（完全未变） |

新增断线点全部属于回退的 3 网，其它目标网残余为 0：

- `/B10_S06_ARGMAX/SCORE19`：清理前该网仅 1 项 Clearance（Hole to Hole）；清理后 19 项 Connection Error = 18 项孤立 Teardrop + 1 项 TH Pad `U6018_15`
- `DATA7`：清理前仅 1 项 Clearance（Hole to Hole）；清理后 5 项 Connection Error（TH Pad×4：J20902_37、U13203_9、U13204_9、U13201_9；SMD Pad×1：R10100_2）
- `/B10_S12B_SCORELATCH/SCORE_L2`：清理前 5 项 Clearance；清理后 3 项 Connection Error（TH Pad：U13203_11、U13205_13、J20902_26）

按主控口径，信号未连接 = **78 + 3 网新增的 27 个断线点 = 105**（代理此前报 85 含 7 项 Clearance）。3 网新增断线点 = 19 + 5 + 3 = 27。

## 5. 泪滴幽灵残留（逐项列出，未自行扩大回退）

权威 reload 后 DRC 出现 18 条 `objType=Teardrop` 的 Connection Error，均为 `/B10_S06_ARGMAX/SCORE19` 同网孤立泪滴，清理前 DRC 中 Teardrop 行数为 0。逐项（DRC globalIndex / 原始对象 e-id / primitiveId / 坐标 mil）：

| # | err | e-id | primitiveId | x,y |
|---:|---|---|---|---|
| 1 | err0 | e541 | `768e2854ddb990ec` | 688.64, -2555.03 |
| 2 | err1 | e574 | `76e983793f478b55` | 702.83, -2540.51 |
| 3 | err2 | e568 | `a966c942a68d03ca` | 2032.83, -1156.18 |
| 4 | err3 | e567 | `e8f9e09efafa1013` | 2038.31, -1156.93 |
| 5 | err4 | e563 | `d4a91dc30e479298` | 2027.17, -730.51 |
| 6 | err5 | e562 | `e0a718de5bd85e91` | 2032.14, -723.35 |
| 7 | err6 | e569 | `71792ed80320db08` | 2028.63, -1160.76 |
| 8 | err7 | e570 | `1ffd1e1a08cec8fb` | 2032.83, -1170.51 |
| 9 | err8 | e575 | `92da24c0e77baa7e` | 710, -2521.21 |
| 10 | err9 | e578 | `a9041f02bdd9d295` | 887.83, -1445.51 |
| 11 | err10 | e579 | `e7e704f9cc0ca455` | 907.14, -1438.35 |
| 12 | err11 | e576 | `f3dc4bcd531cf61e` | 740, -1986.21 |
| 13 | err12 | e577 | `514e3e70b8c6539f` | 747.17, -2005.51 |
| 14 | err13 | e572 | `74b279bb8806be78` | 2817.83, -675.51 |
| 15 | err14 | e573 | `5b71bbf4ffdd760c` | 2825, -656.21 |
| 16 | err15 | e542 | `1cd6ec38994f6fa6` | 1947.35, -1081.27 |
| 17 | err16 | e564 | `7e5a73551d4b4edb` | 2032.41, -1156.98 |
| 18 | err17 | e544 | `996f516e140c03ef` | 2791.46, -459.98 |

当前 typed action 目录（199 项）无 teardrop 读写接口；按任务约束未删除这些对象，也未扩大回退，留待用户手动处理。

## 6. 结论与异常

- Clearance 归零：是（7→0，权威 reload 后 DRC 无 Clearance Error）
- 最终信号未连接：105（78 基线 + 27 新增断线点）
- 其它 214 目标网：保持，逐网铜哈希前后一致，残余断线点 0；固定对象哈希 MATCH；copperLayers=6
- saved：true（首次 save 及 reload 恢复后最终 save 均返回 `saved:true`）
- 窗口 UUID：回退时 `bcbbf054-0cf1-44d4-9c62-32567f8f87cf`；reload 失败并授权 force-recover 后权威窗口 `c2ad79aa-a451-4c37-977b-97402420e222`
- 异常：`doc reload` 在 reopen 阶段连接器超时，按授权 force-recover 后 `project open`/`doc open` 恢复；18 项孤立 Teardrop 幽灵残留（见第 5 节）；板框仍为 AABB 近似（同一限制在所有快照中保持，非本次变更）

## 7. 证据路径（相对工作目录）

- `tools/routing_batch/applied/B10-2_ARGMAX/_before_cleanup.json`（+ `.capture.json`）：回退前备份
- `tools/routing_batch/applied/B10-2_ARGMAX/_before_cleanup_nets.json`：网名唯一性核验
- `tools/routing_batch/applied/B10-2_ARGMAX/_check_ripped.json`：回退后即时回读
- `tools/routing_batch/applied/B10-2_ARGMAX/_cleanup_recovery.log`：授权 force-recover 日志
- `tools/routing_batch/applied/B10-2_ARGMAX/_cleanup_health_after_reload.json`：reload 失败后 health 证据
- `tools/routing_batch/applied/B10-2_ARGMAX/_after_cleanup.json`（+ `.capture.json`）：reload 后权威回读
- `tools/routing_batch/applied/B10-2_ARGMAX/_final_cleanup_drc.json`（+ `.err`）：最终 DRC
- `tools/routing_batch/applied/B10-2_ARGMAX/_final_chunks_drc.json`：清理前 DRC 对照
- `tools/routing_batch/applied/B10-2_ARGMAX/_eda_actions.json`：typed action 目录（无 teardrop 接口证据）
