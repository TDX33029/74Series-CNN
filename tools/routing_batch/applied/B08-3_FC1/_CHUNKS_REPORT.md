# B08-3_FC1 分批 plan-apply 应用报告

- 板名：B08-3_FC1（EDA 文档 PCB113），板 uuid：`02934d45a8fe13ce`
- 工程：74CNN-BRD，工程 uuid：`86c1d8c59be2462ebb49fab075a5c297`
- 计划：`tools/routing_batch/plans/B08-3_FC1/chunks/manifest.json`（26 批 / 140 网 / 2874 线 / 386 过孔），整网不拆分；批次 05 因连接器 18 s 单动作超时在线拆为 2 子批，批次 20 因 EDA 断连在线拆为 6 子批。严禁整批 plan-apply，全程未使用整批 apply。
- EDA 窗口演变（均为同一工程/同一板）：
  - `4491a8b3-45e0-4e5b-b277-fa1d322d44f7`：批次 01–04、失败批次 05（原窗口在 05 处置前有效）
  - `d82d98c0-1c08-4c1f-909f-aea07ffd209f`：批次 05a/05b、06–19、失败批次 20 后的恢复窗口；20a–20f、21–26、最终 save。批次 20 断连后由 `recover_and_open.py` 恢复至此窗口。
  - `4a330d26-1aca-4d26-b7ee-cb89d4ac36b5`：终检 reload 断连后经主控授权 force-recover 得到的新窗口，仅用于只读终检 dump/DRC。
- 铁律遵守：全程只使用 `pcb plan-apply`（显式坐标队列），未使用 `pcb autoroute` / `route-short` / GUI 自动布线；每个 plan-apply 显式带 `--layer-map 0=1,1=2,2=15,3=16,4=17,5=18` 与 `--project-uuid 86c1d8c59be2462ebb49fab075a5c297`；所有 EDA 命令显式带 `--window`/`--project`，写操作带 `--doc`；所有 plan-apply 单命令超时 1800 s；严格串行、无并发/重复；未修改 config.inf。

## 逐批结果

共 32 个实际写入批次（26 原批次中 05 拆 05a/05b、20 拆 20a–20f）。每批流程均为：selfcheck PASS → dry-run ok → apply `ok=true, reconciled=true` → `save=true` → health ok。

| 批次 | 网数 | 新增线 | 新增过孔 | selfcheck | dry-run | apply | saved | health |
|---|---:|---:|---:|---|---|---|---|---|
| 01 | 1 | 86 | 12 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 02 | 2 | 121 | 21 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 03 | 2 | 115 | 21 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 04 | 2 | 114 | 15 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 05（失败，未保存） | 2 | 24 | 0 | PASS | exit0 ok | **exit1 ok=false reconciled=false** | 未 save | 窗口在，连接器超时 |
| 05a | 1 | 55 | 8 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 05b | 1 | 51 | 8 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 06 | 2 | 98 | 19 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 07 | 2 | 101 | 12 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 08 | 2 | 98 | 11 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 09 | 2 | 90 | 14 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 10 | 2 | 89 | 13 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 11 | 3 | 126 | 20 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 12 | 3 | 126 | 12 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 13 | 3 | 111 | 19 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 14 | 3 | 114 | 11 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 15 | 3 | 108 | 10 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 16 | 4 | 130 | 18 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 17 | 4 | 120 | 16 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 18 | 4 | 113 | 16 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 19 | 5 | 130 | 15 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 20（失败，未保存） | 6 | 32 | 0 | PASS | exit0 ok | **exit1 ok=false reconciled=false** | 未 save | windows=[] 断连 |
| 20a | 1 | 22 | 4 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 20b | 1 | 20 | 4 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 20c | 1 | 21 | 2 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 20d | 1 | 20 | 3 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 20e | 1 | 20 | 3 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 20f | 1 | 20 | 3 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 21 | 7 | 121 | 18 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 22 | 8 | 123 | 18 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 23 | 9 | 119 | 20 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 24 | 18 | 127 | 19 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 25 | 35 | 149 | 0 | PASS | exit0 ok | exit0 reconciled | true | ok |
| 26 | 6 | 16 | 0 | PASS | exit0 ok | exit0 reconciled | true | ok |
| **成功合计** | **140** | **2874** | **385** | 32/32 PASS | 32/32 ok | 32/32 reconciled | 32/32 true | 32/32 ok |

- manifest 合计 140 网 / 2874 线 / 386 过孔；实际新增线数与 manifest 完全一致，新增唯一过孔 385（少 1，EDA 对同坐标过孔去重合并）。权威回读 `_after_chunks.json`：铜 2898 线 / 385 过孔（EDA 将部分线段拆分记录）。140 个目标网全部有铜，非目标网铜为 0。

## 异常与处置全过程

1. **批次 05 首次正式 apply 失败（窗口 `4491a8b3-...`）**：`ok=false, reconciled=false`，仅创建 24 线/0 过孔，25 项 mismatches（via-missing 16 + length 9），涉及 `FC_A0_5`、`FC_B1_1`。stderr：`pcb.line.create: --doc guard: document.current failed: connector did not respond ? context deadline exceeded`（18 s 单动作超时），CLI 正常返回 JSON。按铁律 5 立即停止、未 save。核查 `_before.json`：两网基线铜均为 0。用 Python argv（避免 Git Bash 路径转义）执行 `pcb rip-up --net ...`，删除 24 线/0 过孔、skippedLocked=0。将 `chunk_05.json` 拆为 `chunk_05a/05b`（每网 1 批），在恢复窗口 `d82d98c0-...` 逐批 apply 全部成功（106 线/16 过孔）。
2. **批次 20 正式 apply 断连（窗口 `d82d98c0-...`）**：`ok=false, reconciled=false`，CLI 返回 32 线/0 过孔（未落地），38 项 mismatches（via-missing 19 + length 19），涉及 6 网（`FC_A0_D4/A0_D6/B0_D5/B0_D6/B1_D0/B1_D5`）。stderr：`no EasyEDA connector is available ... no connector registered for window d82d98c0-..., and no window is connected at all`；health `windows=[]`。按铁律 7 立即停止、未 save，运行 `python tools/routing_batch/recover_and_open.py 02934d45a8fe13ce`，恢复出新窗口 `d82d98c0-1c08-4c1f-909f-aea07ffd209f`（脚本自身因 GBK 解码线程异常退出 1，但 recover 实际生效：新窗口出现、project open/doc ls/doc open/doc ready 均成功）。fresh dump 确认：批次 20 六网铜均为 0（部分写入未落地），此前 01–19 共 51 网铜仍在、无额外网。基线 `_before.json` 六网铜亦为 0。经主控确认，执行安全 rip-up（requested=0，无操作），拆为 `chunk_20a..20f`（每网 1 批），逐批 apply 全部成功（123 线/19 过孔）。
3. **批次 21–26 串行完成**：全部 selfcheck PASS → dry-run ok → apply ok/reconciled → save=true → health ok，窗口 `d82d98c0-...`。
4. **终检 reload 断连与 force-recover**：最终 `pcb save` 返回 `saved=true`；随后 `doc reload` 关闭标签后重开超时（`connector did not respond ? context deadline exceeded`），窗口仍在但 `doc open` 连续超时、`doc ready` 报 `No active document`，连接器 100% 降级。按铁律 7 运行 `recover_and_open.py`：普通 recover 判“未卡死”未重启，降级未解除。按铁律 5 请求并获主控授权，执行 `python tools/eda_recover.py --force-recover --doc 02934d45a8fe13ce`：taskkill 5 个 lceda-pro 进程并重启，新窗口 `4a330d26-1aca-4d26-b7ee-cb89d4ac36b5`，project open/doc open/doc ready 成功。未重做任何已完成批次。

## DRC 前后对比（权威回读，连接错误按规则类型精确统计）

| 指标 | 应用前 | 终检后 |
|---|---:|---:|
| 违规总数 | 700 | 340 |
| 规则分布 | Connection Error 700 | Connection Error 332 + Clearance Error 8 |
| 信号未连接（排除 GND/+5V/+VLED） | **570** | **202**（delta -368） |
| 信号未连接网数 | 218 | 78 |
| GND / +5V / +VLED | 130（合计） | 130（合计，未变） |
| Clearance 类 | **0** | **8**（全部 Board Outline to Track/Via） |

- 140 个目标网在终检 DRC 中连接错误**全部归零**（`target nets with residual connection errors={}`）；无 Teardrop/Via 类未连接假象，无需特例说明。
- 残余 202 个信号未连接点分布在 78 个**非计划目标网**，留待主控/用户决定，计数清单见 `_verify_final.log`。主要网：`FC_SHIFT_EN`(10)、`CLK`(6)、`FC_B0_1/FC_B0_3/FC_B1_4/FC_B1_6/FC_B1_7`(各5)、`DATA0/1/2/3/5/6`(各4)、`FC_B_LOAD/FC_P1_15/FC_P2_15/FC_PSUM0/1/3/FC_PSUM_C0`(各3)、`$2N2390/2404/2425/2432/2439/2453/2474`、`$4N185`、`FC_A0_D7/FC_A1_D4/FC_B0_D0/D1/D2/FC_B1_D3`、`FC_B_LAT3..7`、`FC_MEM_STAT_NWE`、`FC_P1_3..7/FC_P1_11..14`、`FC_P2_0..3/5/6/8..14`、`FC_S12_2/4/5/6/8..13/15/16/FC_S12_C1`、`FC_S34_0/1`、`FC1_REQ_QSTB`（各2）。

## Clearance 违规（按铁律 8 只报告、不回退）

终检 8 项 Clearance 全部为 `Board Outline to Track/Via`，距离 0.212 mm（线）/0.034 mm（过孔）< 0.3 mm，均因本板 outline 为 AABB 近似（连接器报告 `outline format unexpected-start:R`、`board outline is an AABB approximation`）导致；涉及**违规网清单**：
- `/B08_S09_FC1/FC_A_LAT5`：3 项 Board Outline to Track，位于 (860, -6.67)×2、(2510, -6.67)
- `/B08_S09_FC1/FC_B1_D5`：3 项 Board Outline to Track，位于 (2550, -6.67)、(470, -6.67)×2；2 项 Board Outline to Via，位于 (470, -0.67)、(2550, -0.67)

两网名均在 140 个目标网内、连接错误已归零；按主控指令不自行回退，留待主控决定。

## 固定对象核对

独立复核（`_verify_final.log`）：
- 元件 107 → 107、hash `d0cf9974fa8c96b7` MATCH；板框（outline）3 → 3、hash `785f2eecddfcdf2c` MATCH；丝印 321 → 321、hash `d8cfd32b5e80d79e` MATCH；规则 hash `4d48420623a64bc0` MATCH；铜层数 6 → 6。
- 排针 J / 板框 layer 11 / LED / Q / R / RP 等固定对象均未改动。

## saved 与验证链

- 32 个写入批次每批 `pcb save` 均 `ok=true, result.saved=true`，每批后 health 确认对应窗口在线。
- 全部完成后最终 `pcb save`（`_final_save.json`）= `saved=true`。
- `doc reload` 因连接器降级未确认重开；经授权 force-recover 新窗口 `4a330d26-...` 重新 `doc open`/`doc ready` 成功后完成只读终检 dump（`_after_chunks.json`）与 DRC（`_final_chunks_drc.json`）。终检阶段未做任何写操作。

## 证据路径（相对 `tools/routing_batch/applied/B08-3_FC1/`）

- 基线：`_before.json`、`_before_drc.json`
- 终检：`_after_chunks.json`、`_final_chunks_drc.json`、`_verify_final.py`、`_verify_final.log`、`_final_save.json`、`_reload_result.txt`、`_final_recovery.log`、`_final_force_recover.log`、`_final_docopen.txt`、`_final_docready.txt`
- 逐批日志：`chunk_logs/chunk_<tag>_selfcheck.log`、`chunk_<tag>_dryrun.json`、`chunk_<tag>_apply.json`、`chunk_<tag>_save.json`、`chunk_<tag>_status.json`、`chunk_logs/progress.jsonl`
- 驱动日志：`chunk_logs/driver_01_04.log`、`driver_05_08.log`、`driver_05a_05b.log`、`driver_06_09.log`、`driver_10_13.log`、`driver_14_17.log`、`driver_18_21.log`、`driver_20a_20f.log`、`driver_21_24.log`、`driver_25_26.log`
- 异常/恢复：`chunk_logs/chunk_05_apply.json`、`chunk_05_ripup_result.json`、`chunk_05_recovery.log`、`chunk_20_apply.json`、`chunk_20_ripup_result.json`、`chunk_20_recovery.log`、`chunk_20_after_disconnect.json`、`health_after_chunk20.txt`、`_reopen.txt`、`_health_after_final_recover.txt`
