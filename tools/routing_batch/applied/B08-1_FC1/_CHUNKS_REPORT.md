# B08-1_FC1 分批 plan-apply 应用报告

- 板名：B08-1_FC1（EDA 文档 PCB111），板 uuid：`4f81754cd74e0db5`
- 工程：74CNN-BRD，工程 uuid：`86c1d8c59be2462ebb49fab075a5c297`
- 原 EDA 窗口：`279a74cc-15c7-4567-a465-2e3e2fbbbbb3`（批次 01–16 全程有效）
- 终检 DRC 时发生断连，恢复后**新窗口**：`48095fd7-32a9-427d-921f-b882f0679057`（仅用于只读终检 DRC）
- 计划：`tools/routing_batch/plans/B08-1_FC1/chunks/manifest.json`，chunk_01.json … chunk_16.json（严格按 manifest 顺序，整网不拆分）
- 铁律遵守：只使用 `pcb plan-apply`（显式坐标队列），未使用 `pcb autoroute` / `route-short` / GUI 自动布线；每批显式 `--layer-map 0=1,1=2,2=15,3=16,4=17,5=18` 与 `--project-uuid 86c1d8c59be2462ebb49fab075a5c297`，所有 EDA 命令显式带 `--window` / `--project`，写操作带 `--doc`；未修改 config.inf。

## 逐批结果

| 批次 | 网数 | 新增线 | 新增过孔 | selfcheck | dry-run | apply | saved | health |
|---|---:|---:|---:|---|---|---|---|---|
| 01 | 3 | 184 | 25 | PASS | exit0 ok | exit0 ok reconciled | true | ok |
| 02（重跑） | 4 | 195 | 29 | PASS | exit0 ok | exit0 ok reconciled | true | ok |
| 03 | 5 | 209 | 22 | PASS | exit0 ok | exit0 ok reconciled | true | ok |
| 04 | 6 | 217 | 28 | PASS | exit0 ok | exit0 ok reconciled | true | ok |
| 05 | 6 | 200 | 22 | PASS | exit0 ok | exit0 ok reconciled | true | ok |
| 06 | 7 | 207 | 24 | PASS | exit0 ok | exit0 ok reconciled | true | ok |
| 07 | 8 | 209 | 28 | PASS | exit0 ok | exit0 ok reconciled | true | ok |
| 08 | 9 | 207 | 29 | PASS | exit0 ok | exit0 ok reconciled | true | ok |
| 09 | 11 | 223 | 22 | PASS | exit0 ok | exit0 ok reconciled | true | ok |
| 10 | 13 | 210 | 31 | PASS | exit0 ok | exit0 ok reconciled | true | ok |
| 11 | 15 | 213 | 26 | PASS | exit0 ok | exit0 ok reconciled | true | ok |
| 12 | 18 | 221 | 27 | PASS | exit0 ok | exit0 ok reconciled | true | ok |
| 13 | 22 | 217 | 28 | PASS | exit0 ok | exit0 ok reconciled | true | ok |
| 14 | 30 | 212 | 37 | PASS | exit0 ok | exit0 ok reconciled | true | ok |
| 15 | 42 | 234 | 14 | PASS | exit0 ok | exit0 ok reconciled | true | ok |
| 16 | 29 | 112 | 1 | PASS | exit0 ok | exit0 ok reconciled | true | ok |
| **合计** | **228** | **3270** | **393** | 16/16 PASS | 16/16 ok | 16/16 reconciled | 16/16 true | 16/16 ok |

- 计划 manifest 合计为 228 网 / 3270 线 / 394 过孔；实际新增唯一过孔 393，因 chunk_01 中 `FC1_ACC25` 有一处同坐标重复过孔 (3410, -1833.3465)，EDA 去重合并，apply 对账仍 `reconciled=true`。权威回读铜箔为 3273 线（EDA 将 3 段拆分成两条记录）/393 过孔，228 个目标网全部有铜，非目标网铜为 0。

## 异常与处置

1. **chunk_02 首次正式 apply 在 300 s 超时**：CLI 被杀、无 JSON 结果（无 ok/mismatches 可读）。按铁律 4 未 save；health 显示窗口与文档仍在线。诊断回读显示内存中有未保存的部分写入（383 线/53 过孔，chunk_02 计划过孔 (975, -1183.3465) 缺失）。
2. **精确清理（主控 C 方案）**：以 Python subprocess argv 列表执行 `easyeda pcb rip-up --net FC1_ACC14 --net CLK --net FC1_ACC13 --net FC1_ACC10 --project 74CNN-BRD --doc 4f81754cd74e0db5 --window <W>`，exit=0，删除 197 线/28 过孔，skippedLocked=0。清理前后快照对比：4 网铜归零；chunk_01 三网 (FC1_ACC28/25/15) 线/过孔几何完全一致；其它网、元件、板框、丝印、规则、pours/regions/fills 零变动。确认后才重跑。
3. **chunk_02 重跑成功**：后台驱动以 1800 s 单命令超时执行 selfcheck → dry-run → apply → save → health，apply `ok=true, reconciled=true, passes=1`，created 195 线/29 过孔，saved=true。批次 03–16 同法完成，无超时、无失败、无断连。
4. **终检 DRC 时 EDA 断连**：首次 DRC 返回 `DISPATCH_FAILED / connector disconnected before responding`，health `windows=[]`。按铁律 5 运行 `python tools/routing_batch/recover_and_open.py 4f81754cd74e0db5`：EDA 进程重新拉起、project open、doc open 均成功，新窗口 `48095fd7-32a9-427d-921f-b882f0679057`。未重做任何批次；仅在新窗口做一次只读终检 DRC，成功。**原窗口 UUID 对批次 01–16 有效；新窗口仅用于终检。**

## DRC 前后对比（权威回读）

| 指标 | 应用前 | 终检后 |
|---|---:|---:|
| 违规总数 | 772 | 262 |
| 规则分布 | Connection Error 772 | Connection Error 262 |
| 信号未连接（排除 GND/+5V/+VLED） | **594** | **84**（delta -510） |
| 信号未连接网数 | 249 | 21 |
| GND / +5V / +VLED | 107 / 49 / 22 | 107 / 49 / 22（未变） |
| Clearance 类 | **0** | **0** |
| objType | TH Pad 630 / SMD Pad 142 | TH Pad 208 / SMD Pad 54 |

- 228 个目标网在终检 DRC 中残余未连接点**全部为 0**，无 Clearance 违规，因此**无需按 bbox 板框近似规则回退任何网**，未重试整板。
- 残余 84 个信号未连接点分布在 21 个**非计划目标网**，留待主控/用户决定：
  `/B08_S09_FC1/FC_SUM8`(2)、`/B08_S17_FC1/FC_RQ_Q8_5`(2)、`/B08_S17_FC1/FC_RQ_SAT0`(3)、`/B08_S17_FC1/FC_RQ_SAT1`(3)、`/B08_S17_FC1/FC_RQ_SAT_POS`(4)、`FC1_ACC8`(3)、`FC1_ACC9`(4)、`FC1_ACC11`(5)、`FC1_ACC12`(5)、`FC1_ACC16`(4)、`FC1_ACC20`(4)、`FC1_ACC22`(4)、`FC1_ACC24`(5)、`FC1_ACC26`(5)、`FC1_ACC27`(5)、`FC1_ACC29`(4)、`FC1_ACC30`(4)、`FC1_ACC31`(9)、`FC1_BYTE0`(5)、`FC1_REQ_Q0`(2)、`FC1_REQ_START`(2)。
- 终检违规 objType 仅 TH Pad / SMD Pad，**无 Teardrop / Via 特例**，无需写特例说明。DRC `passed=false` 仅因上述残余电源/非目标网未连接点，非本次写入失败。

## 固定对象核对

独立复核：`python -I tools/routing_batch/_selfcheck/verify_applied.py tools/routing_batch/applied/B08-1_FC1 --applied-nets <228 个目标网>` → **RESULT: PASS**，228 目标网全部清零。
- 元件：116 → 116，hash 一致；板框（outline）：3 → 3，hash 一致；丝印：348 → 348，hash 一致；规则、铜层数亦前后一致。
- 排针 J / 板框 layer 11 / LED / Q / R / RP 等固定对象均未改动。

## saved 与验证链

16 批每批 `pcb save` 均 `ok=true, result.saved=true`，每批后 health 确认窗口在线且活动文档为 `4f81754cd74e0db5`。全部完成后 `easyeda doc reload 4f81754cd74e0db5 --project 74CNN-BRD --window <W>` 成功（saved → closed → reopened），随后 `pcb dump --include-copper` 捕获 `_after_chunks.json`；终检 DRC 在新窗口执行一次成功。

## 证据路径（相对 `tools/routing_batch/applied/B08-1_FC1/`）

- 基线备份：`_before.json`、`_before_drc.json`
- 清理前后：`chunk_logs/_before_cleanup.json`、`chunk_logs/_after_cleanup.json`、`chunk_logs/chunk_02_ripup_result.json`
- 首次超时诊断：`chunk_logs/chunk_02_timeout_diag_dump.json`、`chunk_logs/progress.jsonl`
- 逐批日志：`chunk_logs/chunk_XX_selfcheck.log`、`chunk_XX_dryrun.json`、`chunk_XX_apply.json`、`chunk_XX_save.json`、`chunk_XX_status.json`（XX=01..16）
- 驱动日志：`chunk_logs/driver_02.log`、`chunk_logs/driver_03_16.log`
- 恢复记录：`chunk_logs/chunk_02_recovery.log`、`_final_recovery.log`、`_final_chunks_drc_first_attempt.json`
- 权威回读与终检：`_after_chunks.json`、`_final_chunks_drc.json`、`_reload_result.json`
- 独立复核：`_verify_applied.log`
