# B10-1_ARGMAX 分批 plan-apply 报告

- 工程：74CNN-BRD（uuid `86c1d8c59be2462ebb49fab075a5c297`）
- 板：B10-1_ARGMAX（PCB96，doc uuid `69883b70d43d1c78`）
- 计划：`tools/routing_batch/plans/B10-1_ARGMAX/chunks/manifest.json`（32 批、180 个目标网，整网不拆分；每批 `check_plan2.py` selfcheck PASS）
- 层映射（每批显式）：`0=1,1=2,2=15,3=16,4=17,5=18`；每批显式 `--project-uuid 86c1d8c59be2462ebb49fab075a5c297`
- 窗口轨迹：初始 W=`cbc63405-26cd-4c5c-b280-a759ce6e1769` 仍停在上一板 B09-5 的 doc，`doc switch`/`doc open` 连续 3 次 `connector did not respond` 导致断连 → 普通 `recover_and_open.py` 因子进程 GBK 解码报错失败 → `eda_recover.py --force-recover`（用户已授权）重启宿主，新 W=`2691438a-4150-400d-9c91-29f3a424e49a`（chunk 01–15）→ chunk 16 失败+断连 → `eda_recover.py --recover` 恢复，新 W=`baf8aa87-2c82-427b-b960-a62574cf2a67`（16 拆分 + 17–29）→ chunk 30 失败+断连 → 再次普通 recover，新 W=`866af6b6-4fc2-4262-babe-9074f93dc79b`（30 拆分 + 31–32 + 最终 dump/DRC）
- 证据目录：`tools/routing_batch/applied/B10-1_ARGMAX/`（`chunk_logs/` 含逐批 selfcheck/dryrun/apply/save/health/status 日志、progress.jsonl、恢复与诊断快照）

## 0. 前置确认（铁律）

fresh dump `_before.json` 显示 `copperLayers=6`，与 `stackup_upgrades.json` 中 B10-1_ARGMAX/`69883b70d43d1c78`/6 层记录一致。确认为 6 层后才开始应用。全程无 `pcb autoroute`/`route-short`/GUI 自动布线；每时刻只有一个 plan-apply 进程；严格按 manifest 顺序（16/30 失败后按铁律 5 原地拆单网重试，未从头重来）；无其他板被改动；`config.inf` 未修改。

## 1. 逐批结果

流程：`check_plan2.py` PASS → `plan-apply --dry-run` → 正式 apply（1800s 超时）→ `ok=true & reconciled=true & exit=0 & otherNetsIntact=true` 门禁 → `pcb save`（saved:true）→ health。表中“创建线/孔”为该批实际新建数。

| 批次 | 网数 | 创建线/孔 | 结果 |
|---|---:|---:|---|
| 01 | 2 | 135/5 | PASS |
| 02 | 2 | 110/3 | PASS |
| 03 | 2 | 105/6 | PASS |
| 04 | 2 | 94/7 | PASS（milestone 4） |
| 05 | 3 | 135/11 | PASS |
| 06 | 3 | 126/15 | PASS |
| 07 | 3 | 119/16 | PASS |
| 08 | 3 | 118/12 | PASS（milestone 8） |
| 09 | 3 | 111/13 | PASS |
| 10 | 3 | 105/14 | PASS |
| 11 | 3 | 103/11 | PASS |
| 12 | 4 | 129/18 | PASS（milestone 12） |
| 13 | 4 | 123/19 | PASS |
| 14 | 4 | 123/15 | PASS |
| 15 | 4 | 122/12 | PASS |
| 16 | 4 | 70/0 | **FAIL**：apply 返回 `ok=false/reconciled=false`（27 条 via-missing/length mismatch，未保存）；同时连接器断连 `windows=[]`。未 save；fresh dump `_diag_chunk16_state.json` 确认 4 网铜为零（与 `_before.json` 一致，无需 rip-up）→ 拆成 4 个单网批重跑 |
| 16_split_01 | 1 | 28/4 | PASS（`/B10_S06_ARGMAX/BYTE_CLR_N`） |
| 16_split_02 | 1 | 29/3 | PASS（`/B10_S06_ARGMAX/D_NEXT`） |
| 16_split_03 | 1 | 30/3 | PASS（`/B10_S06_ARGMAX/FIRST`） |
| 16_split_04 | 1 | 29/3 | PASS（`SCORE_ADDR4`） |
| 17 | 4 | 111/16 | PASS |
| 18 | 4 | 107/15 | PASS |
| 19 | 5 | 133/16 | PASS |
| 20 | 5 | 127/15 | PASS（milestone 20） |
| 21 | 5 | 123/12 | PASS |
| 22 | 5 | 112/15 | PASS |
| 23 | 6 | 127/19 | PASS |
| 24 | 6 | 122/14 | PASS（milestone 24） |
| 25 | 6 | 116/14 | PASS |
| 26 | 7 | 128/17 | PASS |
| 27 | 8 | 127/18 | PASS |
| 28 | 9 | 122/18 | PASS（milestone 28） |
| 29 | 12 | 128/21 | PASS |
| 30 | 14 | 32/0 | **FAIL**：apply 返回 `ok=false/reconciled=false`（49 条 via-missing/length mismatch，未保存）；同时连接器断连。未 save；fresh dump `_diag_chunk30_state.json` 确认 14 网铜为零（无需 rip-up）→ 拆成 14 个单网批重跑 |
| 30_split_01 | 1 | 9/2 | PASS（`$10N124`） |
| 30_split_02 | 1 | 9/2 | PASS（`$10N128`） |
| 30_split_03 | 1 | 9/0 | PASS（`$10N131`） |
| 30_split_04 | 1 | 8/2 | PASS（`$5N3523`） |
| 30_split_05 | 1 | 8/2 | PASS（`$5N3544`） |
| 30_split_06 | 1 | 8/2 | PASS（`$5N3551`） |
| 30_split_07 | 1 | 8/2 | PASS（`$5N3611`） |
| 30_split_08 | 1 | 10/0 | PASS（`$5N3615`） |
| 30_split_09 | 1 | 9/2 | PASS（`$5N3656`） |
| 30_split_10 | 1 | 8/2 | PASS（`$5N3691`） |
| 30_split_11 | 1 | 8/2 | PASS（`$5N3922`） |
| 30_split_12 | 1 | 9/2 | PASS（`$5N3924`） |
| 30_split_13 | 1 | 8/2 | PASS（`$5N3937`） |
| 30_split_14 | 1 | 9/1 | PASS（`/B10_S06_ARGMAX/IDXD3`） |
| 31 | 17 | 121/29 | PASS |
| 32 | 18 | 91/14 | PASS（milestone 32） |

合计：32/32 个 manifest 批全部完成（其中 16、30 两批经单网拆分后完成），180/180 目标网经 plan-apply `ok=true/reconciled=true` 确认；无 100% 降级（degraded 始终 false）；失败批已按每网 1 批重跑，无从头重来。最终 fresh dump 180 目标网全部有铜（零铜网 = 0）。

## 2. 前后对比

权威快照：应用前 `_before.json`/`_before_drc.json`，全部完成后 `pcb save → doc reload（saved → closed → reopened）→ _after_chunks.json`/`_final_chunks_drc.json`。

| 指标 | 前 | 后 |
|---|---:|---:|
| DRC 总违规 | 810 | 356 |
| Connection Error | 809 | 355 |
| Netlist Error（Import Changes） | 1 | 1 |
| 信号未连接（排除 GND/+5V/+VLED） | 602（247 网） | 148（67 网） |
| 电源违规（GND/+5V/+VLED） | 207（GND 131 / +5V 39 / +VLED 37） | 207（完全未变） |
| Clearance | 0 | 0 |
| copperLayers | 6 | 6 |
| routed lines / vias | 0 / 0 | 3796 / 466 |

Clearance：前后均为 0，`_final_drc.json` 中没有任何 Clearance/间距规则违规，故无 message、无板框近似 / 同网过孔重叠 / 网间间距三类违规清单，铁律 6 无需回退。

### 目标网归零

DRC 最终 355 条 Connection Error 中**没有任何一条属于本板 180 个目标网**；目标网全部有实际铜并满足对账。148 条残余信号未连接（67 网）均为计划外、原本未解出的网络，典型为 `$5N*` / `$10N*` 自动命名网，不在本批 plan 范围，留待主控/用户处理。

## 3. 固定对象核对（before vs after，SHA256 前 16 位）

| 对象 | before | after | 结果 |
|---|---|---|---|
| components（171 件） | `4f2e3b2c3c9fc927` | `4f2e3b2c3c9fc927` | MATCH |
| outline（AABB 近似） | `785f2eecddfcdf2c` | `785f2eecddfcdf2c` | MATCH |
| silk（513 项） | `8377b3ff1131fb5e` | `8377b3ff1131fb5e` | MATCH |
| rules | `4d48420623a64bc0` | `4d48420623a64bc0` | MATCH |
| copperLayers（6） | `e7f6c011776e8db7` | `e7f6c011776e8db7` | MATCH |

J / 板框 layer11 / LED / Q / R / RP 等固定对象均未改动。板框为 AABB 近似（连接器 `unexpected-start:R`），前后同一近似，非本板改动引入。

## 4. 保存与恢复

- 每批 gate 通过后均 `pcb save` 得到 `saved:true`；最终再次 `pcb save`（`_final_save.log`，ok=true/saved:true）。
- 初始切板：原 W `cbc63405-26cd-4c5c-b280-a759ce6e1769` 停在 B09-5 doc；`doc switch`/`doc open` 三次 `connector did not respond` 导致 `windows=[]`。普通 `recover_and_open.py` 因子进程 GBK 解码失败；按用户授权执行 `python tools/eda_recover.py --force-recover --doc 69883b70d43d1c78` 重启宿主，重新 `project open` + `doc open PCB96` 成功（`_force_recover.log`、`_project_open.log`、`_open3.log`）。
- chunk 16 失败（非超时 `reconciled=false` + 断连）：未 save；fresh dump 4 网零铜，无需 rip-up；普通 `--recover` 恢复新 W，4 个单网批全部 PASS。
- chunk 30 失败（同类）：未 save；fresh dump 14 网零铜，无需 rip-up；普通 `--recover` 恢复新 W，14 个单网批全部 PASS。
- 全程未出现 100% 写降级（health `degraded=false`）；除初始授权的一次 force-recover 外，均使用普通恢复。
- 最终 `doc reload` 成功（saved/closed/reopened），最终 health 确认窗口 `866af6b6-4fc2-4262-babe-9074f93dc79b` 文档 `69883b70d43d1c78` 在线可读。

## 5. 残余 Teardrop / Via 特例说明

最终 DRC 355 条 Connection Error 的 objType 仅 `SMD Pad` 154 / `TH Pad` 201（信号子集为 SMD Pad 83 / TH Pad 65），**没有 Via / Teardrop 对象的 Connection Error**，因此不存在“过孔/泪滴失联但焊盘连通”的残余项，无需特例说明。所有 Via 均随目标网通过 plan-apply 对账并计入铜。

## 6. 证据路径

- 计划与配置：`tools/routing_batch/plans/B10-1_ARGMAX/chunks/manifest.json`、`chunk_01.json`…`chunk_32.json`；`tools/routing_batch/stackup_upgrades.json`
- 报告目录：`tools/routing_batch/applied/B10-1_ARGMAX/`
- 快照：`_before.json`、`_before_drc.json`、`_after_chunks.json`、`_final_chunks_drc.json`
- 日志：`chunk_logs/progress.jsonl`、`chunk_logs/chunk_*_{selfcheck,dryrun,apply,save,status}.json`、`chunk_logs/_driver_*.log`、`chunk_logs/_recover*.log`、`chunk_logs/_force_recover.log`、`chunk_logs/_diag_chunk{16,30}_*`、`chunk_logs/_final_save.log`、`chunk_logs/_final_reload.log`
- 汇总：`chunk_logs/_before_drc_stats.json`、`chunk_logs/_final_drc_stats.json`、`chunk_logs/_before_dump_stats.json`、`chunk_logs/_after_dump_stats.json`
- 拆分计划：`chunk_logs/chunk_16_split_01.json`…`chunk_16_split_04.json`、`chunk_logs/chunk_30_split_01.json`…`chunk_30_split_14.json`

## 7. 留待主控/用户

1. 148 条信号未连接（67 个非目标网，计划外、原本未解出）未自行处理。
2. 1 条 `Netlist Error: Import Changes`（PCB 与原理图网表不一致）为全局项，前后相同，非本批引入，留待用户处理。
3. 电源违规 207 条（GND/+5V/+VLED）应用前后完全一致，非本批引入。
4. Clearance = 0，无需回退；无 Via/Teardrop 残余特例。
