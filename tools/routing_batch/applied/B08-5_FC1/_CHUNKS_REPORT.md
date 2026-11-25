# B08-5_FC1 分批 plan-apply 应用报告

- 板名：B08-5_FC1（EDA 文档 PCB38），板 uuid：`ddfb9317af5b3188`
- 工程：74CNN-BRD，工程 uuid：`86c1d8c59be2462ebb49fab075a5c297`
- 计划：`tools/routing_batch/plans/B08-5_FC1/chunks/manifest.json`（21 批 / 149 网 / 2460 线 / 304 过孔），整网不拆分；批次 12 因连接器 18s 单动作超时在线拆为 6 子批（12a–12f）、批次 15 同类超时拆为 8 子批（15a–15h），15f 首次子批重试时连接器断连、恢复后重跑成功。严禁整批 plan-apply，全程未使用整批 apply。
- EDA 窗口演变（均为同一工程/同一板）：
  - `0b6ca250-23d5-48bb-b36e-ab17830e6e8a`：批次 01–11、失败批次 12。
  - `7ab99e9c-971c-461e-9240-3de77965b6db`：批次 12 经授权 force-recover 后重建窗口，用于 12a–12f、13–14、失败批次 15。
  - `b7caa93b-8499-4c87-acdf-b2909248da20`：批次 15 再次 force-recover 后窗口，用于 15a–15e、失败重试的 15f（该窗在 15f apply 中断连）。
  - `b5fe1b22-2f58-40f9-b96c-1c69bf9e3fc4`：批次 15f 断连后再次 force-recover 窗口，用于 15f 重试、15g/15h、16–21、最终 save/reload/终检 dump/DRC。
- 铁律遵守：全程只使用 `pcb plan-apply`（显式坐标队列），未使用 `pcb autoroute` / `route-short` / GUI 自动布线；每个 plan-apply 显式带 `--layer-map 0=1,1=2,2=15,3=16,4=17,5=18` 与 `--project-uuid 86c1d8c59be2462ebb49fab075a5c297`；所有 EDA 命令显式带 `--window`/`--project`，写操作带 `--doc`；所有 plan-apply 单命令超时 1800 s；严格串行、无并发/重复；未修改 config.inf。runner 增加 plan-guard：每个 plan 的网名须与 manifest 一致（子批与拆分源网一致）方可 apply。

## 逐批结果

共 33 个成功写入批次（21 原批次中 12 拆 6、15 拆 8；3 次 apply 失败未计入：12、15、15f 首次）。每成功批次流程均为：plan-guard PASS → selfcheck PASS → dry-run ok（replaceNets 与计划一致）→ apply `ok=true, reconciled=true, otherNetsIntact=true` → `save=true` → health ok。

| 批次 | 网数 | 新增线 | 新增过孔 | 结果 |
|---|---:|---:|---:|---|
| 01 | 1 | 81 | 10 | ok (reconciled, saved) |
| 02 | 1 | 70 | 13 | ok (reconciled, saved) |
| 03 | 2 | 130 | 10 | ok (reconciled, saved) |
| 04 | 2 | 102 | 6 | ok (reconciled, saved) |
| 05 | 3 | 128 | 16 | ok (reconciled, saved) |
| 06 | 3 | 112 | 11 | ok (reconciled, saved) |
| 07 | 4 | 139 | 11 | ok (reconciled, saved) |
| 08 | 4 | 124 | 11 | ok (reconciled, saved) |
| 09 | 5 | 131 | 19 | ok (reconciled, saved) |
| 10 | 5 | 126 | 14 | ok (reconciled, saved) |
| 11 | 5 | 116 | 15 | ok (reconciled, saved) |
| 12a | 1 | 22 | 3 | ok (reconciled, saved) |
| 12b | 1 | 22 | 2 | ok (reconciled, saved) |
| 12c | 1 | 20 | 4 | ok (reconciled, saved) |
| 12d | 1 | 20 | 4 | ok (reconciled, saved) |
| 12e | 1 | 21 | 2 | ok (reconciled, saved) |
| 12f | 1 | 21 | 2 | ok (reconciled, saved) |
| 13 | 7 | 133 | 17 | ok (reconciled, saved) |
| 14 | 7 | 124 | 16 | ok (reconciled, saved) |
| 15a | 1 | 16 | 3 | ok (reconciled, saved) |
| 15b | 1 | 16 | 3 | ok (reconciled, saved) |
| 15c | 1 | 16 | 3 | ok (reconciled, saved) |
| 15d | 1 | 17 | 2 | ok (reconciled, saved) |
| 15e | 1 | 16 | 3 | ok (reconciled, saved) |
| 15f | 1 | 15 | 3 | ok (reconciled, saved) |
| 15g | 1 | 15 | 3 | ok (reconciled, saved) |
| 15h | 1 | 14 | 4 | ok (reconciled, saved) |
| 16 | 9 | 121 | 18 | ok (reconciled, saved) |
| 17 | 10 | 119 | 19 | ok (reconciled, saved) |
| 18 | 12 | 124 | 22 | ok (reconciled, saved) |
| 19 | 15 | 126 | 17 | ok (reconciled, saved) |
| 20 | 22 | 130 | 18 | ok (reconciled, saved) |
| 21 | 18 | 73 | 0 | ok (reconciled, saved) |
| **成功合计** | **149** | **2469** | **304** | 33/33 PASS |

- manifest 合计 149 网 / 2460 线 / 304 过孔；权威回读 `_after_chunks.json`：铜 2469 线 / 304 过孔（EDA 对部分同坐标线段拆分记录，过孔数完全一致）。149 个目标网全部有铜，非目标网铜为 0，每网恰好应用一次。

## 异常与处置全过程

1. **批次 12 首次 apply 失败（窗口 0b6ca250-...）**：`ok=false, reconciled=false`，落地 36 线/0 过孔，35 项 mismatches（via-missing + length），涉及 6 网。stderr：`pcb.line.create got no answer within 18000ms`。立即停止、未 save。基线 `_before.json` 六网铜均为 0；普通 `recover_and_open.py` 无效（`document.current` deadline），按授权 force-recover 后新窗口 7ab99e9c-...，fresh dump 发现 FC_BYTE0 15 线、FC_MC1_7 22 线残留，用 Python argv（避免 Git Bash 路径转义）`pcb rip-up --net ...` 删除 37 线并 save，回读六网归零。拆为 `chunk_12a..12f`（每网 1 批）逐批 apply 全部成功。
2. **批次 15 首次 apply 失败（窗口 7ab99e9c-...）**：同类 18s 超时（`pcb.via.create`），`ok=false/reconciled=false`，落地 125 线/12 过孔，49 项 mismatches，涉及 8 网。未 save。普通 recover 无效（project.open 58s 超时、连接器 100% 降级），执行 force-recover 得到新窗口 b7caa93b-...（project.open 超时、doc ls 空，手动 `project open` + 等待库存加载 + `doc open` + `doc ready` 成功）。fresh dump 发现 8 网残留共 138 线，rip-up 125 线/13 过孔并 save，回读八网归零。拆为 `chunk_15a..15h`（每网 1 批）。
3. **15f 子批首次重试失败（窗口 b7caa93b-...）**：apply 中途连接器断连（`no connector registered for window ...`，`windows=[]`），落地 9 线/0 过孔，6 项 mismatches。立即停止、未 save。再次 force-recover 得到新窗口 b5fe1b22-...（同样手动补开工程/文档）；fresh dump 显示 `$2N2371` 铜为 0（失败写入未落地，无需 rip-up），直接重跑 15f 成功。
4. **未从头重来**：每次超时/断连仅处理当批网并拆分重跑，已完成批次铜均保留。
5. 批次 09–11、16–20 因宿主响应缓慢单批耗时数分钟，但最终均 ok/reconciled，无异常。

## DRC 前后对比（权威回读，连接错误按规则类型精确统计）

| 指标 | 应用前 | 终检后 |
|---|---:|---:|
| 违规总数 | 634 | 272 |
| 规则分布 | Connection Error 633 + Netlist Error 1 | Connection Error 268 + Clearance Error 3 + Netlist Error 1 |
| 信号未连接（排除 GND/+5V/+VLED） | **463** | **98**（delta -365） |
| 信号未连接网数 | 183 | 34（全部为计划外网） |
| GND / +5V / +VLED | 170（合计） | 170（合计，未变） |
| Clearance 类 | **0** | **3** |
| Netlist Error（基线既有，Import Changes 不匹配） | 1 | 1（未变） |

- 149 个目标网在终检 DRC 中连接错误**全部归零**（`target nets with residual connection errors={}`）；无目标网残留 Teardrop/Via 类未连接假象，无需特例说明。
- 残余 98 个信号未连接点分布在 34 个**非计划目标网**，与 149 个目标网无交集，留待主控/用户决定；较典型点：`/B08_S09_FC1/FC_BM17`(9)、`FC_INDEX_LAST`(6)、`FC_ACC_EN`(5)、`FC_ST2`(5)、`FC_BYTE_LAST`(4)、`FC_CNT_RESET_N`(4)、`FC_DONE_I`(4)、`FC1_ACC23`(4)；完整清单见 `_verify_final.log`。

## Clearance 违规（按铁律 7 只报告、不回退）

终检 3 项 Clearance（本代理不自行回退，等主控决定；主控可另派清理代理）：

| 网 | 类型 | 位置 | 说明 |
|---|---|---|---|
| `$2N2392` | Board Outline to Via | (3932, -1928.35) | 到板框距离 0.254 mm < 0.3 mm；outline 为 AABB 近似（连接器 `outline format unexpected-start:R` / `board outline is an AABB approximation`） |
| `/B08_S09_FC1/FC_POINT_LAST` | Hole to Hole | (3495, -1450.85) | 同网 e74 与 e75 两过孔孔距 0 mm（规划中 (3490,-1448.3465) 与 (3500,-1453.3465) 相距约 11.18 mil < 0.3 mm 规则），属计划自身过孔过近 |
| `FC1_REQ_START` | Board Outline to Via | (4, -523.35) | 到板框距离 0.203 mm < 0.3 mm；同为 bbox 板框近似误差 |

## 固定对象核对

独立复核（`_verify_final.log`）：
- 元件 109 → 109、hash `22b98b312a1fa982` MATCH；板框（outline）3 → 3、hash `785f2eecddfcdf2c` MATCH；丝印 328 → 328、hash `73e6981a14ba1fc8` MATCH；规则 hash `4d48420623a64bc0` MATCH；铜层数 6 → 6。
- 排针 J / 板框 layer 11 / LED / Q / R / RP 等固定对象均未改动。

## saved 与验证链

- 33 个成功写入批次每批 `pcb save` 均 `ok=true, result.saved=true`，每批后 health 确认对应窗口在线。
- 全部完成后最终 `pcb save`（`_final_save.json`）= `saved=true`。
- `doc reload ddfb9317af5b3188` 成功（saved → closed → reopened），随后只读终检 dump（`_after_chunks.json`）与 DRC（`_final_chunks_drc.json`）；终检阶段未做任何写操作。

## 证据路径（相对 `tools/routing_batch/applied/B08-5_FC1/`）

- 基线：`_before.json`、`_before_drc.json`
- 终检：`_after_chunks.json`、`_final_chunks_drc.json`、`_verify_final.py`、`_verify_final.log`、`_final_save.json`、`_reload_result.txt`、`_investigate_clearance.py`
- 逐批：`chunk_logs/progress.jsonl`、`chunk_logs/chunk_<tag>_status.json`、`chunk_logs/chunk_<tag>_{dryrun,apply,save}.json`、各 `run_*.log`
- 异常：`chunk_logs/chunk_12_apply.stderr`、`chunk_12_recovery.log`、`chunk_12_force_recover.log`、`chunk_12_after_recover.json`、`chunk_12_ripup.log`、`chunk_12_after_ripup.json`；chunk 15 / 15f 同套 `*_force_recover.log`、`*_ripup.log`、`*_after_recover.json`
