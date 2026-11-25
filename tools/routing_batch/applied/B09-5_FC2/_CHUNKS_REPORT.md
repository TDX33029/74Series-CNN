# B09-5_FC2 分批 plan-apply 报告

- 工程：74CNN-BRD（uuid `86c1d8c59be2462ebb49fab075a5c297`）
- 板：B09-5_FC2（PCB119，doc uuid `b94e38305e494377`）
- 计划：`tools/routing_batch/plans/B09-5_FC2/chunks/manifest.json`（20 批、180 个目标网，整网不拆分；全部 `check_plan2.py` selfcheck PASS）
- 层映射（每批显式）：`0=1,1=2,2=15,3=16,4=17,5=18`；每批显式 `--project-uuid 86c1d8c59be2462ebb49fab075a5c297`
- 窗口轨迹：初始 W=`e7809d40-20aa-42ad-b74c-108be868b4e8`（chunk 01–15）→ chunk 16 连接器断连（`windows=[]`）→ 普通 `recover_and_open.py`（UTF-8 环境）恢复，新 W=`cbc63405-26cd-4c5c-b280-a759ce6e1769`（16 拆分 + 17–20 + 最终 dump/DRC）
- 证据目录：`tools/routing_batch/applied/B09-5_FC2/`（`chunk_logs/` 含逐批 selfcheck/dryrun/apply/save/health/driver 日志、progress.jsonl、恢复与诊断快照）

## 0. 前置确认（铁律）

fresh dump `_before.json` 显示 `copperLayers=6`，与 `stackup_upgrades.json` 中 B09-5_FC2/`b94e38305e494377`/6 层记录一致。确认为 6 层后才开始应用。全程无 `pcb autoroute`/`route-short`/GUI 自动布线；每时刻只有一个 plan-apply 进程；严格按 manifest 顺序；无其他板被改动；`config.inf` 未修改。

## 1. 逐批结果

流程：`check_plan2.py` PASS → `plan-apply --dry-run` → 正式 apply（Bash timeout 1800s）→ `ok=true & reconciled=true & exit=0 & otherNetsIntact=true` 门禁 → `pcb save`（saved:true）→ health。表中“创建线/孔”为该批实际新建数。

| 批次 | 网数 | 创建线/孔 | 结果 |
|---|---:|---:|---|
| 01 | 2 | 123/13 | PASS |
| 02 | 2 | 111/16 | PASS |
| 03 | 2 | 91/13 | PASS |
| 04 | 3 | 133/14 | PASS |
| 05 | 3 | 123/17 | PASS |
| 06 | 3 | 117/9 | PASS |
| 07 | 3 | 106/12 | PASS |
| 08 | 4 | 128/19 | PASS |
| 09 | 4 | 121/15 | PASS |
| 10 | 5 | 135/12 | PASS |
| 11 | 5 | 124/13 | PASS |
| 12 | 6 | 136/7 | PASS |
| 13 | 7 | 128/13 | PASS |
| 14 | 8 | 124/17 | PASS |
| 15 | 9 | 122/15 | PASS |
| 16 | 11 | 0/0 | **FAIL**：apply 返回 `ok=false/reconciled=false`（45 条 via-missing/length mismatch，0 新建）；同时连接器断连 `windows=[]`。未 save；fresh dump `_diag_chunk16_state.json` 确认 11 网铜为零（与 `_before.json` 一致，无需 rip-up）→ 拆成 11 个单网批重跑 |
| 16_split_01 | 1 | 12/2 | PASS（`FC2_BYTE0`） |
| 16_split_02 | 1 | 12/1 | PASS（`FC_FCOUT2_4`） |
| 16_split_03 | 1 | 11/2 | PASS（`FC_INDEX8`） |
| 16_split_04 | 1 | 11/2 | PASS（`FC_INDEX_TC0`） |
| 16_split_05 | 1 | 12/1 | PASS（`FC_N400_1`） |
| 16_split_06 | 1 | 11/2 | PASS（`FC_NW2`） |
| 16_split_07 | 1 | 11/2 | PASS（`FC_NW4`） |
| 16_split_08 | 1 | 12/1 | PASS（`FC_OUT_ADDR2`） |
| 16_split_09 | 1 | 11/2 | PASS（`FC_W_ADDR5`） |
| 16_split_10 | 1 | 11/2 | PASS（`FC_RQ_HIGH`） |
| 16_split_11 | 1 | 11/1 | PASS（`FC_N400A_4`） |
| 17 | 15 | 125/19 | PASS |
| 18 | 23 | 132/18 | PASS |
| 19 | 36 | 147/0 | PASS |
| 20 | 29 | 91/1 | PASS |

合计：20/20 批完成，180/180 目标网经 plan-apply `ok=true/reconciled=true` 确认；失败批 16 已按每网1批拆分重跑完成；无 100% 降级，未使用 force-recover。

## 2. 前后对比

权威快照：应用前 `_before.json`/`_before_drc.json`，全部完成后 `pcb save → doc reload（saved/closed/reopened 全部成功）→ _after_chunks.json`/`_final_chunks_drc.json`。

| 指标 | 前 | 后 |
|---|---:|---:|
| DRC 总违规 | 690 | 244 |
| Connection Error | 690 | 244 |
| 信号未连接（排除 GND/+5V/+VLED） | 452（182 网） | 6（2 网） |
| 电源违规（GND/+5V/+VLED） | 238（GND 161 / +5V 55 / +VLED 22） | 238（未变） |
| Clearance | 0 | 0 |
| copperLayers | 6 | 6 |

### 目标网归零

- 180 个目标网在最终 `_after_chunks.json` 中全部有铜（缺失 0）；最终 DRC 中 **0 个目标网仍有 Connection Error**。
- 残余 6 条信号未连接全部位于 2 个非目标网：`/B09_S09_FC2/FC_NEURON_EN`(4)、`/B09_S09_FC2/FC_NW7`(2)。按铁律 6 本代理不自行回退，留待主控决定。

### Clearance（铁律 6）

最终 DRC `Clearance Error` = 0，**无任何 message**。无板框近似、无同网过孔重叠、无网间间距违规，无需回退。

### 残余 Teardrop/Via 特例说明

最终 DRC 244 条违规的 objType 仅 TH Pad 201 / SMD Pad 43，`Via`/`Teardrop` 对象 Connection Error = 0。无需特例说明：不存在“过孔/泪滴失联但焊盘连通”的残余项。残余项均为目标清单外网络的焊盘对焊盘未连接。

## 3. 固定对象核对（before vs after，SHA256 前 16 位）

| 对象 | before | after | 结果 |
|---|---|---|---|
| components（111 件） | `21d3a02b4766e90b` | `21d3a02b4766e90b` | MATCH |
| outline（AABB 近似） | `785f2eecddfcdf2c` | `785f2eecddfcdf2c` | MATCH |
| silk | `a0235fc7e2f4e839` | `a0235fc7e2f4e839` | MATCH |
| rules | `4d48420623a64bc0` | `4d48420623a64bc0` | MATCH |
| copperLayers（6） | `e7f6c011776e8db7` | `e7f6c011776e8db7` | MATCH |

J / 板框 layer11 / LED / Q / R / RP 等固定对象均未改动。

## 4. 保存与恢复

- 每批 gate 通过后均 `pcb save` 得到 `saved:true`；最终再次 `pcb save`（`_final_save.log`，saved:true，ok=true）。
- chunk 16 失败为非超时 `reconciled=false` + 连接器断连，未 save；fresh dump 11 网零铜与基线一致，无 rip-up；普通 `recover_and_open.py` 恢复成功（新 W `cbc63405-26cd-4c5c-b280-a759ce6e1769`），11 个单网批全部成功。
- 首次普通 recover 调用因子进程 GBK 解码错误失败；以 `PYTHONIOENCODING=utf-8` 重跑同脚本成功，未使用 force-recover，未出现 100% 降级（degraded 始终 false）。
- 最终 `doc reload` 成功（saved/closed/reopened），无需 force-recover。最终 health 确认窗口 `cbc63405-26cd-4c5c-b280-a759ce6e1769` 文档 `b94e38305e494377` 在线可读。

## 5. 证据路径

- 计划与配置：`tools/routing_batch/plans/B09-5_FC2/chunks/manifest.json`、`chunk_01.json`…`chunk_20.json`；`tools/routing_batch/stackup_upgrades.json`
- 报告目录：`tools/routing_batch/applied/B09-5_FC2/`
- 快照：`_before.json`、`_before_drc.json`、`_after_chunks.json`、`_final_chunks_drc.json`
- 日志：`chunk_logs/progress.jsonl`、`chunk_logs/chunk_*_{selfcheck,dryrun,apply,save,health,status}.json`、`chunk_logs/_driver_*.log`、`chunk_logs/_recover_chunk16*.log`、`chunk_logs/_diag_chunk16_*`、`chunk_logs/_final_save.log`、`chunk_logs/_final_reload.log`
- 汇总：`chunk_logs/_before_drc_stats.json`、`chunk_logs/_final_drc_stats.json`、`chunk_logs/_before_after_dump_stats.json`
- 拆分计划：`chunk_logs/chunk_16_split_01.json`…`chunk_16_split_11.json`

## 6. 留待主控/用户

1. 2 个非目标网、6 条残余信号未连接（`FC_NEURON_EN`、`FC_NW7`），不在本批计划范围，未自行处理。
2. 电源违规 238 条（GND/+5V/+VLED）在应用前后完全一致，非本批引入。
3. Clearance = 0，无需回退；无 Via/Teardrop 残余特例。
