# B08-2_FC1 分批 plan-apply 应用报告

- 板名：B08-2_FC1（EDA 文档 PCB112），板 uuid：`74569a84d897032a`
- 工程：74CNN-BRD，工程 uuid：`86c1d8c59be2462ebb49fab075a5c297`
- 计划：`tools/routing_batch/plans/B08-2_FC1/chunks/manifest.json`（18 批 / 194 网 / 3564 线 / 482 过孔），整网不拆分；批次 05、14 因连接器超时在线拆为每网 1 子批后完成。
- EDA 窗口演变（均为同一工程/同一板）：
  - 初始窗口 `48095fd7-32a9-427d-921f-b882f0679057`：批次 01–04 及失败批次 05（旧窗口在终检前有效）
  - force-recover 后窗口 `04be2f59-aa00-46ba-9e55-b5f16ad1371e`：子批 05a–05e、批次 06–13
  - 批次 14 断连后 recover 窗口 `d192c3b5-385a-4c12-a3db-ff6171fa4136`：子批 1401–1415、批次 15–18、最终 save
  - 终检 reload 再断连后 force-recover 窗口 `4491a8b3-45e0-4e5b-b277-fa1d322d44f7`：仅用于只读终检 dump/DRC
- 铁律遵守：全程只使用 `pcb plan-apply`（显式坐标队列），未使用 `pcb autoroute` / `route-short` / GUI 自动布线；每个 plan-apply 显式带 `--layer-map 0=1,1=2,2=15,3=16,4=17,5=18` 与 `--project-uuid 86c1d8c59be2462ebb49fab075a5c297`；所有 EDA 命令显式带 `--window`/`--project`，写操作带 `--doc`；所有 plan-apply 单命令超时 1800 s；严格串行、无并发/重复；未修改 config.inf。

## 逐批结果

共 36 个实际写入批次（18 原批次中 05 拆 5 子批、14 拆 15 子批）。每批流程均为：selfcheck PASS → dry-run ok → apply `ok=true, reconciled=true` → `save=true` → health ok。

| 批次 | 网数 | 新增线 | 新增过孔 | selfcheck | dry-run | apply | saved | health |
|---|---:|---:|---:|---|---|---|---|---|
| 01 | 3 | 191 | 31 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 02 | 3 | 178 | 26 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 03 | 4 | 211 | 30 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 04 | 4 | 183 | 31 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 05a | 1 | 46 | 3 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 05b | 1 | 38 | 7 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 05c | 1 | 37 | 6 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 05d | 1 | 44 | 5 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 05e | 1 | 38 | 6 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 06 | 6 | 219 | 24 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 07 | 6 | 197 | 29 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 08 | 7 | 218 | 25 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 09 | 8 | 205 | 35 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 10 | 10 | 212 | 34 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 11 | 11 | 217 | 25 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 12 | 12 | 221 | 25 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 13 | 13 | 215 | 21 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 1401 | 1 | 17 | 0 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 1402 | 1 | 16 | 1 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 1403 | 1 | 15 | 2 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 1404 | 1 | 15 | 2 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 1405 | 1 | 14 | 3 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 1406 | 1 | 14 | 3 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 1407 | 1 | 15 | 2 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 1408 | 1 | 13 | 3 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 1409 | 1 | 13 | 3 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 1410 | 1 | 13 | 3 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 1411 | 1 | 15 | 0 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 1412 | 1 | 13 | 2 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 1413 | 1 | 13 | 2 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 1414 | 1 | 13 | 2 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 1415 | 1 | 13 | 2 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 15 | 19 | 225 | 23 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 16 | 24 | 216 | 32 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 17 | 38 | 217 | 31 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 18 | 6 | 24 | 0 | PASS | exit0 ok | exit0 reconciled | true | ok |
| **合计** | **194** | **3564** | **479** | 36/36 PASS | 36/36 ok | 36/36 reconciled | 36/36 true | 36/36 ok |

- manifest 合计 194 网 / 3564 线 / 482 过孔；实际新增线数与 manifest 完全一致，新增唯一过孔 479（少 3，EDA 对同坐标过孔去重合并）；权威回读 `_after_chunks.json` 铜为 3581 线 / 479 过孔（EDA 将部分线段拆分记录）。194 个目标网全部有铜，非目标网铜为 0。

## 异常与处置全过程

1. **批次 05 首次正式 apply 失败（旧窗口）**：`ok=false, reconciled=false`，仅创建 134 线/0 过孔，46 项 mismatches（via-missing 27 + length 19），涉及 `FC_A2_4`、`FC_A2_6`、`FC_B2_1`、`FC_B2_D6`、`FC_B3_0`。stderr：`pcb.line.create` 18000 ms 无响应（DISPATCH_FAILED / context deadline exceeded），CLI 正常返回 JSON，按铁律 6 立即停止、未 save。离线核查 `_before.json`：该 5 网基线铜为零。
2. **rip-up 5 网**：主控授权后执行 `pcb rip-up`，删除 135 线/0 过孔、skippedLocked=0。首次尝试因 Git Bash 把 `/B08_...` 转义为 `C:/Program Files/Git/B08_...` 而失败（未产生写入）；改用 Python subprocess argv、硬编码全网名后成功。
3. **连接器持续降级**：rip-up 后回读时 `document.current` 连续超时（EFFECT failure rate 100%/20 consecutive failures），窗口在但不可读；普通 `recover_and_open.py` 判“未卡死”未重启。主控授权执行 `python tools/eda_recover.py --force-recover --doc 74569a84d897032a`：taskkill 5 个 lceda-pro 进程并重启，新窗口 `04be2f59-...`，project open 成功。fresh dump 验证：5 网铜归零、批次 01–04 的 14 网铜仍在、元件/板框/丝印 hash MATCH、无额外网。
4. **批次 05 拆子批重跑**：`chunk_05.json` 按 manifest 顺序拆为 `chunk_05a..05e`（每网 1 批，43–49 对象），5 份 selfcheck 全 PASS；在窗口 `04be2f59-...` 逐批 apply 全部成功（203 线/27 过孔）。
5. **批次 06–13**：在窗口 `04be2f59-...` 串行完成，全部成功。
6. **批次 14 正式 apply 断连**：`ok=false, reconciled=false`，仅创建 63 线/0 过孔，73 项 mismatches（length 43 + via-missing 30），涉及 15 网；stderr：`pcb.line.create DISPATCH_FAILED: connector disconnected`，health 无窗口。按铁律 7 运行 `recover_and_open.py`，新窗口 `d192c3b5-...`。回读确认：14 的 15 网铜为零（无部分写入落地），此前 17 个批次共 92 网铜全部仍在，固定对象 hash MATCH。按主控既定方法拆为 `chunk_1401..1415`（每网 1 批，15–17 对象），selfcheck 全 PASS，逐批 apply 全部成功（212 线/30 过孔）。
7. **批次 15–18**：在窗口 `d192c3b5-...` 串行完成，全部成功。
8. **终检 reload 断连**：最终 `pcb save`（`saved=true`）后 `doc reload` 关闭标签成功但重开超时（自动重试被抑制）；`doc open` 仍超时，普通 recover 无效。再次执行 `force-recover`，新窗口 `4491a8b3-...`；project open 初次失败、doc ls 空，轮询后文档可用，`doc open`/`doc ready` 成功，在新窗口完成只读终检 dump/DRC。未重做任何批次。

## DRC 前后对比（权威回读，连接错误按规则类型精确统计）

| 指标 | 应用前 | 终检后 |
|---|---:|---:|
| 违规总数 | 724 | 265 |
| 规则分布 | Connection Error 724 | Connection Error 259 + Clearance Error 6 |
| 信号未连接（排除 GND/+5V/+VLED） | **580** | **115**（delta -465） |
| 信号未连接网数 | 234 | 40 |
| GND / +5V / +VLED | 87 / 35 / 22 | 87 / 35 / 22（未变） |
| Clearance 类 | **0** | **6**（全部 Board Outline to Track） |
| objType | TH Pad 582 / SMD Pad 142 | TH Pad 185 / SMD Pad 74 / Board Outline to Track 6 |

- 194 个目标网在终检 DRC 中连接错误**全部归零**；无 Teardrop/Via 类未连接假象，无需特例说明。
- 残余 115 个信号未连接点分布在 40 个**非计划目标网**，留待主控/用户决定：`FC_SHIFT_EN`(10)、`CLK`(6)、`FC_B2_6`(5)、`FC_A3_0`(4)、`FC_A3_1`(4)、`FC_PSUM4/6/7/8/9/10/11/12/13/14/C1/C2`(各3，共36)、`FC_S12_10/11/13`(各3)、`FC_S34_5/10/11/C4`(各2)、`FC_P3_15`(3)、`FC_P3_9/14`(各2)、`FC_P4_0/12/13`(各2)、`FC_B1_7`(2)、`$2N2366/2380/2394/2406/2408/2443/2448/2450`(各2)、`$4N186`(2)。

## Clearance 违规（按铁律 8 只报告、不回退）

终检 6 项 Clearance 全部为 `Board Outline to Track`，距离 0.127 mm < 0.3 mm，均因本板 outline 为 AABB 近似（非矩形真实板框）导致；涉及**违规网清单**：
- `/B08_S09_FC1/FC_BM5`：3 项，位于 (1410, -3223.35)×2、(3225, -3223.35)
- `/B08_S09_FC1/FC_BM8`：3 项，位于 (2180, -3223.35)×2、(2570, -3223.35)

两网名均在 194 个目标网内、连接错误已归零；按主控指令不自行回退，留待主控决定。

## 固定对象核对

独立复核（`_verify_applied.log`）：
- 元件 109 → 109、hash `0eebf0efcb022021` MATCH；板框（outline）3 → 3、hash `785f2eecddfcdf2c` MATCH；丝印 327 → 327、hash `b2afe9a2348b2fe7` MATCH；规则 hash MATCH；铜层数 6 → 6。
- 排针 J / 板框 layer 11 / LED / Q / R / RP 等固定对象均未改动。

## saved 与验证链

- 36 个写入批次每批 `pcb save` 均 `ok=true, result.saved=true`，每批后 health 确认对应窗口在线且活动文档为 `74569a84d897032a`。
- 全部完成后最终 `pcb save`（`_final_save.json`）= `saved=true`；`doc reload` 因断连未确认重开，经 force-recover 新窗口 `4491a8b3-...` 重新 `doc open`/`doc ready` 成功后完成只读终检 dump（`_after_chunks.json`）与 DRC（`_final_chunks_drc.json`）。

## 证据路径（相对 `tools/routing_batch/applied/B08-2_FC1/`）

- 基线：`_before.json`、`_before_drc.json`
- 终检：`_after_chunks.json`、`_final_chunks_drc.json`、`_reload_result.json`、`_final_save.json`、`_final_recovery.log`、`_final_force_recover.log`、`_verify_applied.log`
- 逐批日志：`chunk_logs/chunk_<tag>_selfcheck.log`、`chunk_<tag>_dryrun.json`、`chunk_<tag>_apply.json`、`chunk_<tag>_save.json`、`chunk_<tag>_status.json`、`chunk_logs/progress.jsonl`
- 驱动日志：`chunk_logs/driver_01.log`、`driver_02_18.log`、`driver_05a_05e.log`、`driver_06_09.log`、`driver_10_13.log`、`driver_14_sub.log`、`driver_15_18.log`
- 异常/恢复：`chunk_logs/chunk_05_apply.json`、`chunk_05_ripup_result.json`、`chunk_05_recovery.log`、`force_recover.log`、`_after_force_recover.json`、`chunk_14_apply.json`、`chunk_14_recovery.log`、`_after_chunk14_disconnect.json`、`_probe_dump.stderr`
