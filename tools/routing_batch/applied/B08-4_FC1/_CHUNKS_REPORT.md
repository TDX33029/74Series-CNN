# B08-4_FC1 分批 plan-apply 应用报告

- 板名：B08-4_FC1（EDA 文档 PCB114），板 uuid：`bee5fd029b4385d7`
- 工程：74CNN-BRD，工程 uuid：`86c1d8c59be2462ebb49fab075a5c297`
- 计划：`tools/routing_batch/plans/B08-4_FC1/chunks/manifest.json`（25 批 / 176 网 / 3040 线 / 391 过孔），整网不拆分；批次 11 因连接器 18s 单动作超时在线拆为 3 子批、批次 18 同类超时拆为 8 子批、批次 23 同类超时拆为 17 子批。严禁整批 plan-apply，全程未使用整批 apply。
- EDA 窗口演变（均为同一工程/同一板）：
  - `4a330d26-1aca-4d26-b7ee-cb89d4ac36b5`：批次 01–10、失败批次 11；批次 11 超时后连接器 100% 降级，普通 recover 无效。
  - `96413a64-b2c4-4a70-8fee-bdce505a6296`：批次 11 经授权 force-recover 后重建窗口，用于 11a/11b/11c、12–17、失败批次 18。
  - `8e8df0cb-5fb2-4cb5-9011-28b9a56f509d`：批次 18 再次 force-recover 后窗口，用于 18a–18h、19–22、失败批次 23。
  - `0b6ca250-23d5-48bb-b36e-ab17830e6e8a`：批次 23 再次 force-recover 后窗口，用于 23a–23q、24–25、最终 save/reload/终检 dump/DRC。
- 铁律遵守：全程只使用 `pcb plan-apply`（显式坐标队列），未使用 `pcb autoroute` / `route-short` / GUI 自动布线；每个 plan-apply 显式带 `--layer-map 0=1,1=2,2=15,3=16,4=17,5=18` 与 `--project-uuid 86c1d8c59be2462ebb49fab075a5c297`；所有 EDA 命令显式带 `--window`/`--project`，写操作带 `--doc`；所有 plan-apply 单命令超时 1800 s；严格串行、无并发/重复；未修改 config.inf。

## 逐批结果

共 50 个成功写入批次（25 原批次中 11 拆 3、18 拆 8、23 拆 17；3 个原批次首次 apply 因 18s 超时失败未计入）。每成功批次流程均为：selfcheck PASS → dry-run ok → apply `ok=true, reconciled=true` → `save=true` → health ok。

| 批次 | 网数 | 新增线 | 新增过孔 | 结果 |
|---|---:|---:|---:|---|
| 01 | 1 | 70 | 7 | ok |
| 02 | 1 | 68 | 8 | ok |
| 03 | 2 | 127 | 20 | ok |
| 04 | 2 | 115 | 13 | ok |
| 05 | 2 | 97 | 11 | ok |
| 06 | 2 | 96 | 9 | ok |
| 07 | 3 | 130 | 17 | ok |
| 08 | 3 | 126 | 8 | ok |
| 09 | 3 | 117 | 12 | ok |
| 10 | 3 | 113 | 11 | ok |
| 11（失败，未 save） | 3 | 8 | 0 | 18s 超时，ok=false/reconciled=false |
| 11a | 1 | 36 | 4 | ok |
| 11b | 1 | 36 | 4 | ok |
| 11c | 1 | 34 | 5 | ok |
| 12 | 4 | 130 | 14 | ok |
| 13 | 5 | 128 | 22 | ok |
| 14 | 5 | 124 | 10 | ok |
| 15 | 6 | 131 | 17 | ok |
| 16 | 6 | 118 | 15 | ok |
| 17 | 7 | 125 | 20 | ok |
| 18（失败，未 save） | 8 | 37 | 0 | 18s 超时，ok=false/reconciled=false |
| 18a | 1 | 17 | 3 | ok |
| 18b | 1 | 17 | 2 | ok |
| 18c | 1 | 16 | 2 | ok |
| 18d | 1 | 14 | 4 | ok |
| 18e | 1 | 16 | 2 | ok |
| 18f | 1 | 15 | 3 | ok |
| 18g | 1 | 15 | 3 | ok |
| 18h | 1 | 15 | 3 | ok |
| 19 | 8 | 118 | 18 | ok |
| 20 | 9 | 125 | 16 | ok |
| 21 | 11 | 122 | 22 | ok |
| 22 | 13 | 125 | 17 | ok |
| 23（失败，未 save） | 17 | 73 | 0 | 18s 超时，ok=false/reconciled=false |
| 23a | 1 | 9 | 0 | ok |
| 23b | 1 | 7 | 2 | ok |
| 23c | 1 | 7 | 2 | ok |
| 23d | 1 | 7 | 2 | ok |
| 23e | 1 | 7 | 2 | ok |
| 23f | 1 | 7 | 2 | ok |
| 23g | 1 | 7 | 2 | ok |
| 23h | 1 | 7 | 2 | ok |
| 23i | 1 | 8 | 1 | ok |
| 23j | 1 | 8 | 1 | ok |
| 23k | 1 | 7 | 2 | ok |
| 23l | 1 | 7 | 2 | ok |
| 23m | 1 | 8 | 0 | ok |
| 23n | 1 | 7 | 1 | ok |
| 23o | 1 | 6 | 2 | ok |
| 23p | 1 | 6 | 2 | ok |
| 23q | 1 | 6 | 2 | ok |
| 24 | 22 | 126 | 20 | ok |
| 25 | 30 | 130 | 0 | ok |
| **成功合计** | **176** | **2913** | **369** | 50/50 PASS |

- manifest 合计 176 网 / 3040 线 / 391 过孔；实际新增 2913 线 / 369 过孔（EDA 合并同坐标过孔、部分线段拆分记录）。权威回读 `_after_chunks.json`：铜 2919 线 / 369 过孔。176 个目标网全部有铜，非目标网铜为 0。

## 异常与处置全过程

1. **批次 11 首次 apply 失败（窗口 4a330d26-...）**：`ok=false, reconciled=false`，落地 8 线/0 过孔，23 项 mismatches（via-missing 13 + length 10），涉及 FC_BYTE1/FC_INDEX4/FC_NEURON9_LO_N。stderr：`pcb.line.create got no answer within 18000ms`（连接器 18s 单动作超时）。立即停止、未 save。基线 `_before.json` 三网铜均为 0；force-recover 后 fresh dump 发现 FC_INDEX4 残留 9 线（部分写入落地），用 Python argv（避免 Git Bash 路径转义）`pcb rip-up --net ...` 删除 9 线并 save，回读三网归零。拆为 `chunk_11a/11b/11c`（每网 1 批），逐批 apply 全部成功（106 线/13 过孔）。
2. **批次 18 首次 apply 失败（窗口 96413a64-...）**：同类 18s 超时，`ok=false/reconciled=false`，报告 37 线落地，47 项 mismatches，涉及 8 网。未 save。连接器退化（doc ready / dump 均 document.current deadline），主控已预授权 force-recover；执行后新窗口 8e8df0cb-...，fresh dump 发现 FC_N400_6/FC_NW5/FC_PSUM1 残留 17/4/17 线，rip-up 38 线并 save，回读 8 网归零。拆为 `chunk_18a..18h`（每网 1 批）全部成功（125 线/22 过孔）。
3. **批次 23 首次 apply 失败（窗口 8e8df0cb-...）**：同类 18s 超时，`ok=false/reconciled=false`，报告 73 线落地，61 项 mismatches，涉及 17 网。未 save。连接器退化，执行 force-recover 得到新窗口 0b6ca250-...（force-recover 脚本内 project.open 超时、doc ls 空，手动 `project open`+`doc open`+`doc ready` 成功）。fresh dump 发现 10 网残留 73 线，rip-up 73 线并 save，回读 17 网归零。拆为 `chunk_23a..23q`（每网 1 批）全部成功（123 线/23 过孔）。
4. **未从头重来**：每次超时仅处理当批网并拆分重跑，已完成批次铜均保留。
5. 批次 09/10/16/17/19–22 因宿主响应缓慢单批耗时 10–20 分钟，但最终均 `ok=true, reconciled=true`，无异常。

## DRC 前后对比（权威回读，连接错误按规则类型精确统计）

| 指标 | 应用前 | 终检后 |
|---|---:|---:|
| 违规总数 | 736 | 324 |
| 规则分布 | Connection Error 736 | Connection Error 323 + Clearance Error 1 |
| 信号未连接（排除 GND/+5V/+VLED） | **475** | **62**（delta -413） |
| 信号未连接网数 | 197 | 21 |
| GND / +5V / +VLED | 261（合计） | 261（合计，未变） |
| Clearance 类 | **0** | **1** |

- 176 个目标网在终检 DRC 中连接错误**全部归零**（`target nets with residual connection errors={}`）；无 Teardrop/Via 类未连接假象，无需特例说明。
- 残余 62 个信号未连接点分布在 21 个**非计划目标网**，留待主控/用户决定：`FC_NEURON0`(8)、`FC_NEURON1`(7)、`FC_INDEX7`(5)、`CLK`(5)、`FC1_BUSY_N`(4)、`FC1_MEM_NCE_IN`(3)、`$2N2356/$2N2395/$2N2399/$2N2453/$2N2483/$4N100/$4N88/FC_MX1_1/FC_MX1_2/FC_MX2_0/FC_MX2_1/FC_MX2_5/FC_N400_7/FC_NEURON_PE_N/FC_W_ADDR6`(各2)；完整清单见 `_verify_final.log`。

## Clearance 违规（按铁律 7 只报告、不回退）

终检 1 项 Clearance 为 `Board Outline to Via`：
- `/B08_S09_FC1/FC_MAC_EN`：过孔位于 (4, -1923.35)，到板框距离 0.203 mm < 0.3 mm。

该网在 176 个目标网内、连接错误已归零；违规因本板 outline 为 AABB 近似（连接器报告 `outline format unexpected-start:R`、`board outline is an AABB approximation`）导致，属 bbox 板框近似误差。按主控指令不自行回退，仅报告违规网清单，留待主控决定。

## 固定对象核对

独立复核（`_verify_final.log`）：
- 元件 114 → 114、hash `63ef4b87697d6191` MATCH；板框（outline）3 → 3、hash `785f2eecddfcdf2c` MATCH；丝印 342 → 342、hash `403442d6f9bf9f8d` MATCH；规则 hash `4d48420623a64bc0` MATCH；铜层数 6 → 6。
- 排针 J / 板框 layer 11 / LED / Q / R / RP 等固定对象均未改动。

## saved 与验证链

- 50 个成功写入批次每批 `pcb save` 均 `ok=true, result.saved=true`，每批后 health 确认对应窗口在线。
- 全部完成后最终 `pcb save`（`_final_save.json`）= `saved=true`。
- `doc reload bee5fd029b4385d7` 成功（saved → closed → reopened），随后只读终检 dump（`_after_chunks.json`）与 DRC（`_final_chunks_drc.json`）；终检阶段未做任何写操作。

## 证据路径（相对 `tools/routing_batch/applied/B08-4_FC1/`）

- 基线：`_before.json`、`_before_drc.json`
- 终检：`_after_chunks.json`、`_final_chunks_drc.json`、`_verify_final.py`、`_verify_final.log`、`_final_save.json`、`_reload_result.txt`
- 逐批：`chunk_logs/progress.jsonl`、`chunk_logs/chunk_<tag>_status.json`、`chunk_logs/chunk_<tag>_{dryrun,apply,save}.json`、各 `run_*.log`
- 异常：`chunk_logs/chunk_11_apply.stderr`、`chunk_11_recovery.log`、`chunk_11_force_recover.log`、`chunk_11_ripup.log`、`chunk_11_after_recover.json`；chunk 18/23 同套 `*_force_recover.log`、`*_ripup.log`、`*_after_recover.json`
