# B10-2_ARGMAX 分批 plan-apply 报告

- 工程：74CNN-BRD（uuid `86c1d8c59be2462ebb49fab075a5c297`）
- 板：B10-2_ARGMAX（PCB97，doc uuid `fbb1615f3c6c77ed`）
- 计划：`tools/routing_batch/plans/B10-2_ARGMAX/chunks/manifest.json`（35 批、217 个目标网，整网不拆分；每批 `check_plan2.py` selfcheck PASS）
- 层映射（每批显式）：`0=1,1=2,2=15,3=16,4=17,5=18`；每批显式 `--project-uuid 86c1d8c59be2462ebb49fab075a5c297`
- 窗口轨迹：给定 W=`866af6b6-4fc2-4262-babe-9074f93dc79b` 停在 B10-1 的 doc，`doc open` 连续两次 `connector did not respond` → `windows=[]`；普通 `recover_and_open.py` 因子进程 GBK 解码报错失败 → 按授权用 `eda_recover.py --force-recover` 重启，新 W=`f343e330-4f40-4b4e-8321-ef92f15dca00`（chunk 01–16）→ chunk 17 失败+断连 → `eda_recover.py --recover` 恢复，新 W=`2ab1fcb0-b845-4c84-8e93-80881b5904c8`（17 拆分 + 18–29）→ chunk 30 失败+断连 → 再次普通 recover，新 W=`bcbbf054-0cf1-44d4-9c62-32567f8f87cf`（30 拆分 + 31–35 + 最终 save/reload/dump/DRC）
- 证据目录：`tools/routing_batch/applied/B10-2_ARGMAX/`（`chunk_logs/` 含逐批 selfcheck/dryrun/apply/save/health/status 日志、progress.jsonl、恢复与诊断快照）

## 0. 前置确认（铁律）

fresh dump `_before.json` 显示 `copperLayers=6`，与 `stackup_upgrades.json` 中 B10-2_ARGMAX/`fbb1615f3c6c77ed`/6 层记录一致；确认为 6 层后才开始应用。全程无 `pcb autoroute`/`route-short`/GUI 自动布线；同一时刻仅一个 plan-apply 进程；严格按 manifest 顺序（17/30 失败后按铁律 5 原地拆单网重试，未从头重来）；无其他板被改动；`config.inf` 未修改。

## 1. 逐批结果

流程：`check_plan2.py` PASS → `plan-apply --dry-run` → 正式 apply（1800s 超时）→ `ok=true & reconciled=true & exit=0 & otherNetsIntact=true` 门禁 → `pcb save`（saved:true）→ health。表中“创建线/孔”为该批实际新建数。

| 批次 | 网数 | 创建线/孔 | 结果 |
|---|---:|---:|---|
| 01 | 1 | 71/7 | PASS（milestone 4 累计 7） |
| 02 | 2 | 125/17 | PASS |
| 03 | 2 | 111/16 | PASS |
| 04 | 2 | 107/12 | PASS |
| 05 | 2 | 96/17 | PASS |
| 06 | 2 | 96/11 | PASS |
| 07 | 2 | 94/12 | PASS |
| 08 | 2 | 94/10 | PASS（milestone 8 累计 15） |
| 09 | 2 | 89/14 | PASS |
| 10 | 3 | 134/16 | PASS |
| 11 | 3 | 132/14 | PASS |
| 12 | 3 | 125/15 | PASS（milestone 12 累计 26） |
| 13 | 3 | 118/19 | PASS |
| 14 | 3 | 118/15 | PASS |
| 15 | 3 | 105/18 | PASS |
| 16 | 3 | 104/13 | PASS（milestone 16 累计 38） |
| 17 | 4 | 78/0 | **FAIL**：apply 返回 `ok=false/reconciled=false`（via-missing/length mismatch，未保存）；同时连接器断连 `windows=[]`。未 save；fresh dump `_diag_chunk17_state.json` 确认 4 网铜为零（与基线一致，无需 rip-up）→ 拆成 4 个单网批重跑 |
| 17_split_01 | 1 | 32/6 | PASS（`/B10_S06_ARGMAX/MAXD0`） |
| 17_split_02 | 1 | 32/4 | PASS（`SCORE_DATA20`） |
| 17_split_03 | 1 | 33/3 | PASS（`SCORE_DATA25`） |
| 17_split_04 | 1 | 31/4 | PASS（`SCORE_DATA21`） |
| 18 | 4 | 125/14 | PASS |
| 19 | 4 | 118/18 | PASS |
| 20 | 4 | 121/11 | PASS（milestone 20 累计 54） |
| 21 | 4 | 113/19 | PASS |
| 22 | 4 | 118/8 | PASS |
| 23 | 4 | 108/13 | PASS |
| 24 | 5 | 129/17 | PASS（milestone 24 累计 71） |
| 25 | 5 | 127/12 | PASS |
| 26 | 5 | 116/13 | PASS |
| 27 | 6 | 122/14 | PASS |
| 28 | 7 | 128/17 | PASS（milestone 28 累计 94） |
| 29 | 7 | 119/15 | PASS |
| 30 | 9 | 132/4 | **FAIL**：apply 返回 `ok=false/reconciled=false`（via-missing/length mismatch，未保存）；同时连接器断连。未 save；fresh dump `_diag_chunk30_state.json` 确认 9 网铜为零（无需 rip-up）→ 拆成 9 个单网批重跑 |
| 30_split_01 | 1 | 16/2 | PASS（`/B10_S06_ARGMAX/MAX1`） |
| 30_split_02 | 1 | 16/2 | PASS（`/B10_S06_ARGMAX/MAX2`） |
| 30_split_03 | 1 | 16/2 | PASS（`/B10_S06_ARGMAX/EQ1`） |
| 30_split_04 | 1 | 15/2 | PASS（`DATA0`） |
| 30_split_05 | 1 | 15/2 | PASS（`/B10_S06_ARGMAX/BYTE0`） |
| 30_split_06 | 1 | 14/2 | PASS（`/B10_S06_ARGMAX/MAXD5`） |
| 30_split_07 | 1 | 13/2 | PASS（`/B10_S06_ARGMAX/MAXD25`） |
| 30_split_08 | 1 | 15/0 | PASS（`SCORE_DATA5`） |
| 30_split_09 | 1 | 12/2 | PASS（`/B10_S06_ARGMAX/MAXD26`） |
| 31 | 15 | 117/26 | PASS |
| 32 | 20 | 112/33 | PASS（milestone 32，driver 累计字段按 CUM_BY_TAG 记 145，实际含拆分共 145） |
| 33 | 22 | 113/33 | PASS |
| 34 | 31 | 137/10 | PASS |
| 35 | 19 | 74/0 | PASS |

合计：35/35 个 manifest 批全部完成（其中 17、30 两批经单网拆分后完成），217/217 目标网经 plan-apply `ok=true/reconciled=true` 确认；无 100% 降级（degraded 始终 false）；失败批已按每网 1 批重跑，无从头重来。最终 fresh dump 217 目标网全部有铜（零铜网 = 0）。

## 2. 前后对比

权威快照：应用前 `_before.json`/`_before_drc.json`，全部完成后 `pcb save → doc reload（saved → closed → reopened）→ _after_chunks.json`/`_final_chunks_drc.json`。

| 指标 | 前 | 后 |
|---|---:|---:|
| DRC 总违规 | 765 | 245 |
| Connection Error | 765 | 238 |
| Clearance Error | 0 | 7 |
| 信号未连接（排除 GND/+5V/+VLED） | 605（247 网） | 78（30 网） |
| 电源违规（GND/+5V/+VLED） | 160（GND 95 / +5V 28 / +VLED 37） | 160（完全未变） |
| Clearance | 0 | 7 |
| copperLayers | 6 | 6 |
| routed lines / vias | 0 / 0 | 3987 / 532 |

### 目标网归零

DRC 最终 238 条 Connection Error 中**没有任何一条属于本板 217 个目标网**；目标网全部有实际铜并满足对账。78 条残余信号未连接（30 网）均为计划外网，留待主控/用户处理。

## 3. Clearance 违规（铁律 6：只报告，不回退）

最终 DRC 共 7 项 Clearance Error，涉及 3 个网：`/B10_S06_ARGMAX/SCORE19`、`/B10_S12B_SCORELATCH/SCORE_L2`、`DATA7`。分类：

- **同网过孔重叠（Hole to Hole）2 项**：
  1. `(/B10_S06_ARGMAX/SCORE19): e197 to (/B10_S06_ARGMAX/SCORE19): e196 distance is 0mm, should be >= 0.3mm`
  2. `(DATA7): e209 to (DATA7): e210 distance is 0mm, should be >= 0.3mm`
- **板框近似（Board Outline to Track/Via/Hole）5 项**，全部为 `/B10_S12B_SCORELATCH/SCORE_L2` 与 AABB 近似板框 e1 的距离：
  3. `: e1 to (/B10_S12B_SCORELATCH/SCORE_L2): e206 distance is 0.127mm, should be >= 0.3mm`（Top Layer，x=5, y=-2003.35）
  4. `: e1 to (/B10_S12B_SCORELATCH/SCORE_L2): e205 distance is 0.127mm, should be >= 0.3mm`（Top Layer，x=5, y=-2003.35）
  5. `: e1 to (/B10_S12B_SCORELATCH/SCORE_L2): e207 distance is 0.127mm, should be >= 0.3mm`（Inner1，x=5, y=-2008.35）
  6. `: e1 to (/B10_S12B_SCORELATCH/SCORE_L2): e32 distance is 0mm, should be >= 0.3mm`（Board Outline to Via，x=0, y=-2008.35）
  7. `: e1 to (/B10_S12B_SCORELATCH/SCORE_L2): e32 distance is 0.102mm, should be >= 0.176mm`（Board Outline to Hole，x=2, y=-2008.35）

无网间间距（不同网 copper 间距）类违规。本代理不自行回退，留待主控决定。SCORE19 / DATA7 两网焊盘均已连通（各 37/34 条线、7 个过孔），同网过孔重叠属物理冗余而非断网。

## 4. 固定对象核对（before vs after，SHA256 前 16 位）

| 对象 | before | after | 结果 |
|---|---|---|---|
| components（165 件） | `ba924d46cf544ada` | `ba924d46cf544ada` | MATCH |
| outline（AABB 近似） | `785f2eecddfcdf2c` | `785f2eecddfcdf2c` | MATCH |
| silk | `ce72235c9774378e` | `ce72235c9774378e` | MATCH |
| rules | `4d48420623a64bc0` | `4d48420623a64bc0` | MATCH |
| copperLayers（6） | `e7f6c011776e8db7` | `e7f6c011776e8db7` | MATCH |

J / 板框 layer11 / LED / Q / R / RP 等固定对象均未改动。板框为 AABB 近似（连接器 `unexpected-start:R`），前后同一近似，非本板改动引入。

## 5. 保存与恢复

- 每批 gate 通过后均 `pcb save` 得到 `saved:true`；最终再次 `pcb save`（`_final_save.log`，ok=true/saved:true），随后 `doc reload`（saved → closed → reopened）成功。
- 初始切板：给定 W 停在 B10-1 doc，`doc open` 两次 `connector did not respond` → `windows=[]`；普通 `recover_and_open.py` 因子进程 GBK 解码失败；按授权执行 `eda_recover.py --force-recover`（`_force_recover.log`）重启宿主，`project open` + `doc open` 后得到新 W=`f343e330-...`。
- chunk 17 apply 失败 + 断连：普通 `eda_recover.py --recover` 恢复（`_recover_chunk17.log`），新 W=`2ab1fcb0-...`；fresh dump 确认 4 网零铜后拆 4 单网重跑，全 PASS。
- chunk 30 apply 失败 + 断连：普通 `eda_recover.py --recover` 恢复（`_recover_chunk30.log`），新 W=`bcbbf054-...`；fresh dump 确认 9 网零铜后拆 9 单网重跑，全 PASS。
- 全程 degraded=false，无 100% 降级。

## 6. 留待主控/用户处理

- 78 条残余信号未连接（30 个计划外网）：DATA6(4)；EQ0/EQ4/MAX0/MAX27/MAX29/MAX4/MAX5/MAX6/SCORE1/SCORE2/SCORE26/SCORE30/SCORE_L3/SCORE_DATA16/SCORE_DATA24/SCORE_DATA3 各 3；$5N3331/$5N3394/$5N3415/$5N3422/$5N3429/EQ6/GT0/GT5/GT6/MAXD2/MAXD23/MAXD3/MAXD4 各 2。
- 7 项 Clearance（3 网）：见第 3 节清单，按铁律 6 不回退，等主控决定。
