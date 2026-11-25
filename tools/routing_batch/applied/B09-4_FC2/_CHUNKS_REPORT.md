# B09-4_FC2 分批 plan-apply 报告

- 工程：74CNN-BRD（uuid `86c1d8c59be2462ebb49fab075a5c297`）
- 板：B09-4_FC2（PCB118，doc uuid `357e1e067f4cd1fb`）
- 计划：`tools/routing_batch/plans/B09-4_FC2/chunks/manifest.json`（28 批、140 个目标网，整网不拆分；全部 `check_plan2.py` selfcheck PASS）
- 层映射（每批显式）：`0=1,1=2,2=15,3=16,4=17,5=18`；每批显式 `--project-uuid 86c1d8c59be2462ebb49fab075a5c297`
- 窗口轨迹：初始 W=`6d4695d1-2d1f-4c3f-98b4-203ed6952924` → 普通 recover 后同 W（chunk 03 失败后）→ 普通 recover 后 `f20ef3c4-f4c9-402a-9903-dd29b5d8a8fc`（split02 断连后）→ 普通 recover 后 `b6676a78-6cae-4a9a-b8f7-d64611928d46`（chunk 19 自动恢复）→ 最终 reload 失败（reopen 18s 超时）；普通 recover 无法重连后按授权执行 `python tools/eda_recover.py --force-recover --doc 357e1e067f4cd1fb`，新 W=`e7809d40-20aa-42ad-b74c-108be868b4e8`，完成最终 dump/DRC
- 证据目录：`tools/routing_batch/applied/B09-4_FC2/`（`chunk_logs/` 含逐批 selfcheck/dryrun/apply/save/health/driver 日志、progress.jsonl、恢复日志、诊断快照）

## 0. 前置确认（铁律）

fresh dump `_before.json` 显示 `copperLayers=6`，与 `stackup_upgrades.json` 中 B09-4_FC2/`357e1e067f4cd1fb`/6 层记录一致。确认为 6 层后才开始应用。全程无 `pcb autoroute`/`route-short`/GUI 自动布线；每时刻只有一个 plan-apply 进程；严格按 manifest 顺序；无其他板被改动；`config.inf` 未修改。

## 1. 逐批结果

流程：`check_plan2.py` PASS → `plan-apply --dry-run` → 正式 apply（Bash timeout 1800s）→ `ok=true & reconciled=true & exit=0` 门禁 → `pcb save`（saved:true）→ health。表中“创建线/孔”为该批实际新建数。

| 批次 | 网数 | 创建线/孔 | 结果 |
|---|---:|---:|---|
| 01 | 2 | 136/12 | PASS |
| 02 | 2 | 128/13 | PASS |
| 03 | 2 | 0/0 | **FAIL**：`pcb.line.list` connector 18s 超时；未 save；fresh dump 确认 2 网零铜 → 拆 2 个单网批重跑 |
| 03_split_01 | 1 | 60/9 | PASS（`/B09_S09_FC2/FC_MC2_5`） |
| 03_split_02 | 1 | 60/7 | PASS（`FC2_MEM_NCE_OUT`；首次因 `pcb.line.create` 断连失败，零铜未 save，普通 recover 后重试成功） |
| 04 | 2 | 0/0 | PASS：`reconciled=true` 且铜已完整落地（CLK 65 线、FC2_MEM_REQ 59 线/7 孔），此前 0 铜；驱动解析 bug 误报 FAIL 已更正 |
| 05 | 2 | 105/18 | PASS |
| 06 | 2 | 96/16 | PASS |
| 07 | 2 | 96/15 | PASS |
| 08 | 2 | 95/12 | PASS |
| 09 | 2 | 95/11 | PASS |
| 10 | 2 | 87/14 | PASS |
| 11 | 3 | 128/18 | PASS |
| 12 | 3 | 126/14 | PASS |
| 13 | 3 | 121/14 | PASS |
| 14 | 3 | 113/16 | PASS |
| 15 | 3 | 112/12 | PASS |
| 16 | 3 | 104/16 | PASS |
| 17 | 3 | 105/12 | PASS |
| 18 | 4 | 135/15 | PASS |
| 19 | 4 | 124/20 | PASS（第 2 次：首次 connector 断连，普通 recover 后重试） |
| 20 | 4 | 126/14 | PASS |
| 21 | 4 | 112/19 | PASS |
| 22 | 5 | 128/15 | PASS |
| 23 | 5 | 113/14 | PASS |
| 24 | 6 | 116/17 | PASS |
| 25 | 8 | 129/17 | PASS |
| 26 | 13 | 124/25 | PASS |
| 27 | 18 | 112/33 | PASS |
| 28 | 28 | 93/16 | PASS |

合计：28/28 批完成，140/140 目标网经 plan-apply `ok=true/reconciled=true` 确认；失败批 03 已按每网1批拆分重跑完成；03_split_02 与 19 各经一次普通 recover 后重试成功。

## 2. 前后对比

权威快照：应用前 `_before.json`/`_before_drc.json`，全部完成后 `pcb save → doc reload（经 force-recover 重开）→ _after_chunks.json`/`_final_chunks_drc.json`。

| 指标 | 前 | 后 |
|---|---:|---:|
| DRC 总违规 | 626 | 271 |
| Connection Error | 626 | 271 |
| 信号未连接（排除 GND/+5V/+VLED） | 431（173 网） | 76（33 网） |
| 电源违规（GND/+5V/+VLED） | 195（GND 125 / +5V 48 / +VLED 22） | 195（未变） |
| Clearance | 0 | 0 |
| copperLayers | 6 | 6 |

### 目标网归零

- 140 个目标网在最终 `_after_chunks.json` 中全部有铜；最终 DRC 中 **0 个目标网仍有 Connection Error**。
- 残余 76 条信号未连接全部位于 33 个非目标网：`/B09_S09_FC2/FC_LANE_LAST`(4)、`FC_NEURON_LAST`(4)、`FC_ADD_SEL0`(3)、`FC_LAST_NEURON`(3)、`FC_NOT_INDEX_LAST`(3)、`FC_ST4`(3)、`FC2_BUSY`(3)、`FC2_MEM_WE`(3)，以及 25 个各 2 条（`$2N2404`/`$2N2441`/`$2N2443`/`$2N2445`/`$2N2450`/`$2N2457`/`$2N2499`/`$2N2513`、`FC_ACC_N`、`FC_LANE0`、`FC_LANE1`、`FC_LANE_PE_N`、`FC_LOOP_CLR_N`、`FC_MC1_0/1/2/4/6/7`、`FC_MC2_1/2`、`FC_NEU_STB`、`FC_ST10`、`FC2_MEM_NCE_IN`、`MEM_NOE`）。这些为计划外的 LED/Q/R 无源网络与未纳入本板计划的 FC 控制信号，按铁律 6 本代理不自行回退，留待主控决定。

### Clearance（铁律 6）

最终 DRC `Clearance Error` = 0，**无任何 message**。无板框近似、无同网过孔重叠、无网间间距违规，无需回退。

### 残余 Teardrop/Via 特例说明

最终 DRC 中 `Via`/`Teardrop` 对象 Connection Error = 0（objType 仅 TH Pad 63 / SMD Pad 13）。无需特例说明：不存在"过孔/泪滴失联但焊盘连通"的残余项。残余项均为目标清单外网络的焊盘对焊盘未连接。

## 3. 固定对象核对（before vs after，SHA256 前 16 位）

| 对象 | before | after | 结果 |
|---|---|---|---|
| components（112 件） | `02e81be346e42990` | `02e81be346e42990` | MATCH |
| outline（AABB 近似） | `785f2eecddfcdf2c` | `785f2eecddfcdf2c` | MATCH |
| silk | `fe1566facaf13b65` | `fe1566facaf13b65` | MATCH |
| rules | `4d48420623a64bc0` | `4d48420623a64bc0` | MATCH |
| copperLayers（6） | `e7f6c011776e8db7` | `e7f6c011776e8db7` | MATCH |

J / 板框 layer11 / LED / Q / R / RP 等固定对象均未改动。

## 4. 保存与恢复

- 每批 gate 通过后均 `pcb save` 得到 `saved:true`；最终再次 `pcb save`（`_final_save.log`，saved:true）。
- chunk 03、03_split_02、chunk 19 的失败批次均未 save；所有失败均为连接器 18s 单动作超时/断连（非 100% 降级），普通 `recover_and_open.py` 均有效；`degraded` 始终为 false，未出现 100% 降级。
- 最终 `doc reload` 在 reopen 阶段 18s 超时（status=partial，saved=true/closed=true/reloaded 空）；普通 recover 后连接器无法重连，按授权执行 `eda_recover.py --force-recover --doc 357e1e067f4cd1fb` 成功重开窗口/工程/文档，最终 dump/DRC 在新窗口 `e7809d40-20aa-42ad-b74c-108be868b4e8` 下完成。
- 最终 health 确认窗口 `e7809d40-20aa-42ad-b74c-108be868b4e8` 文档 `357e1e067f4cd1fb` 在线且可读。

## 5. 证据路径

- 计划与配置：`tools/routing_batch/plans/B09-4_FC2/chunks/manifest.json`、`chunk_01.json`…`chunk_28.json`；`tools/routing_batch/stackup_upgrades.json`
- 报告目录：`tools/routing_batch/applied/B09-4_FC2/`
- 快照：`_before.json`、`_before_drc.json`、`_after_chunks.json`、`_final_chunks_drc.json`
- 日志：`chunk_logs/progress.jsonl`、`chunk_logs/chunk_*_{selfcheck,dryrun,apply,save,health,driver,final_driver}.log`、`chunk_logs/chunk_03_split_0{1,2}_*.log`、`chunk_logs/_recover1.log`、`_recover2.log`、`_recover_final.log`、`_force_recover_final.log`、`_final_recover_*.log`、`_diag_*.json`、`_driver_all.log`、`_driver_resume.log`、`_driver_cont.log`、`_driver_final.log`
- 汇总：`chunk_logs/_before_after_drc_summary.json`
- 拆分计划：`chunk_logs/chunk_03_split_01.json`、`chunk_03_split_02.json`

## 6. 留待主控/用户

1. 33 个非目标网、76 条残余信号未连接（LED/Q/R 无源网络及 FC 控制网），不在本批计划范围，未自行处理。
2. 电源违规 195 条（GND/+5V/+VLED）在应用前后完全一致，非本批引入。
3. Clearance = 0，无需回退；无 Via/Teardrop 残余特例。
