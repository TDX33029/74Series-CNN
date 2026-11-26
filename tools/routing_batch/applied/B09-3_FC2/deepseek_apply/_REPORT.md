# B09-3_FC2 — DeepSeek 49 网方案应用报告

- 工程：74CNN-BRD，project uuid `86c1d8c59be2462ebb49fab075a5c297`
- 板：B09-3_FC2，doc uuid `4236c1ccc276d795`（`pcb docs` 中该 uuid 显示名称为 `PCB117`；`apply_queue.json` 记录本板 uuid = `4236c1ccc276d795`，按 uuid 执行）
- 窗口 W：`5adf5b61-e21f-4f17-824f-174e98216f78`（全程唯一窗口，无 churn，无 force-recover）
- 计划：`tools/routing_batch/plans/B09-3_FC2/deepseek_plan.json`（应用时点磁盘文件已被规划代理更新为 51 网 / 999 线 / 120 孔；**本代理切批与执行使用开工时的 49 网 / 986 线 / 118 孔版本**，按主控指示不重切）
- 层映射：`--layer-map 0=1,1=2,2=15,3=16,4=17,5=18`
- 执行时间：2026-11-25 23:56Z – 2026-11-26 00:18Z

## 1. 结果摘要

| 指标 | 基线（应用前） | 终值（应用后） |
|---|---:|---:|
| 信号未连接点数（排除 GND/+5V/+VLED） | **203** | **108** |
| 信号未连接网数 | 80 | 34 |
| Clearance 违规 | **0** | **0** |
| DRC 总违规 | 332 | 237 |
| 电源网未连接（用户负责） | 129 | 129（未变） |
| copperLayers | 6 | 6 |
| pours / fills / regions | 0 / 0 / 0 | 0 / 0 / 0 |
| saved | — | **true** |

- **成功**：信号未连接 203 → 108（-95 点），Clearance 全程保持 0，无任何网因本批变差（`nets that got WORSE: []`）。
- 83 个固定对象（J/LED/Q/R/RP）x/y/rotation/layer/pads 逐项一致；outline bbox、rules、silk 全等；未动任何电源网（前后 GND/+5V/+VLED 铜均为 0）。
- 规划 49 网中 **46 网成功落地**；3 网（FC_P2_12 / FC_P2_3 / FC_B0_D2）因与基线泪滴冲突回退，2 网（$2N2430 / $4N91）为规划阶段 rejects，未在计划内。

## 2. 分批应用结果（9 批，均 ≤150 对象）

每批：`plan-apply --dry-run` → 正式 `plan-apply` → 门禁（exit=0 / ok / reconciled / otherNetsIntact）→ `pcb save` → `doc reload` → fresh dump → `pcb drc`。

| 批 | 网数 | 计划线/孔 | 实际创建 | Clearance | 信号未连接 | 结果 |
|---|---:|---:|---:|---:|---:|---|
| 01 | 1 | 72/9 | 73/9 | 0 | 198 | OK（编辑器合并，实测 73 线） |
| 02 | 2 | 109/16 | 109/16 | 0 | 194 | OK |
| 03 | 3 | 118/16 | 118/16 | 0 | 188 | OK |
| 04 | 3 | 108/12 | 108/12 | **9** | 182 | **回退**（见 §3） |
| 05 | 4 | 121/15 | 121/15 | 0 | 180 | OK |
| 06 | 5 | 125/14 | 125/14 | 0 | 170 | OK |
| 07 | 7 | 130/15 | 130/15 | 0 | 156 | OK |
| 08 | 12 | 134/16 | 134/16 | 0 | 132 | OK |
| 09 | 12 | 69/5 | 69/5 | 0 | 108 | OK |

合计实际写入：**987 线 + 106 孔**（46 网）。每批 `otherNetsIntact=true`、`mismatches=0`、`skippedLocked=0`。

## 3. Chunk 04 回退与泪滴冲突（已按主控指示处置）

- 现象：chunk 04（FC_P2_12 / FC_P2_3 / FC_B0_D2）写入后 DRC 出现 **9 项 Clearance Error**，其中 5 项 gap=0mm：
  - `TearDrop to Via` / `Hole to TearDrop`：FC_B_LAT7 基线泪滴（`e2326`/`e2327`/`e2328`）vs 新布 FC_P2_3 过孔/线；
  - `TearDrop to Track`：FC_P2_3 新铜 vs FC_B_LAT7 泪滴；
  - `Board Outline to Via`：FC_P2_3 过孔 (2580, -18.35) 距板框 0.161mm（规则 0.3mm），plan 走线离板边过近。
- 根因：FC_B_LAT7 在 dump 中 lines=0/vias=0，其 8 个基线泪滴是历史 rip-up 残留的"幽灵泪滴"（`_CLEANUP_FIX_REPORT.md` §6.2 已记录）。泪滴不在 `pcb dump` 中、离线规划不可见 → 系统性盲区。
- 处置（按主控指示，未自行大改）：
  1. `pcb rip-up --net FC_P2_12 --net FC_P2_3 --net FC_B0_D2` → exit=0，删 108 线 + 12 孔，`skippedLockedTotal=0`；
  2. rip-up 不删泪滴，残留 27 个本次生成的孤儿泪滴（`e2674`–`e2700`），使信号未连接虚高至 211。用带门禁的清理脚本仅删这 3 网的孤儿泪滴：`_teardrop_cleanup_b09_3_rollback.py` 枚举到 27 个泪滴，**基线 id 集合内 0 个**、加锁 0 个，删除 27 个；
  3. save → doc reload → DRC 复核：**Clearance=0，信号未连接 188**（精确回到 chunk 03 完成态），剩余 10 个泪滴断线全为基线对象（FC_B_LAT7 ×8、LEDPWR_A ×2）。
- 基线泪滴全部保留，未删除任何基线健康对象。

## 4. 未落地的网

| 网 | 原因 |
|---|---|
| `/B09_S09_FC2/FC_P2_12` | chunk 04 回退（FC_P2_3 与 FC_B_LAT7 基线泪滴 0mm 冲突，同批连坐） |
| `/B09_S09_FC2/FC_P2_3` | 同上（直接冲突网，另有过孔距板框 0.161mm < 0.3mm） |
| `/B09_S09_FC2/FC_B0_D2` | 同上（同批连坐） |
| `$2N2430`、`$4N91` | 规划阶段即 reject（`_deepseek_meta.json` 中 via-pad 冲突），不在 49 网计划内 |

最终 34 个未连接信号网中，29 个从未在计划内（规划代理 rejects + 未覆盖网），5 个为上述网；其中 `FC_B_LAT7`(8)、`LEDPWR_A`(2) 为基线泪滴幽灵，非本次引入。

## 5. 固定对象与铁律核对

- 83 个固定对象（J×1、LED×21、Q×20、R×40、RP×1）：x/y/rotation/layer/device 与 pads（编号/网络/层/坐标）**逐项完全一致，0 变更**。
- outline bbox：`[-5, -3233.3465, 3942.0079, 5]` 前后一致；rules 一致；silk 321 项全等。
- 电源网：GND/+5V/+VLED 前后铜 0/0；未铺铜、未 power-plane、未 via-stitch、未 pour-rebuild；pours=0、fills=0。
- 全程未用 `autoroute` / `route-short` / GUI 自动布线；仅 `pcb plan-apply` 显式坐标队列。
- 未修改 `config.inf`。

## 6. 证据路径

目录 `D:\Document\tempPrj\74Series-CNN\tools\routing_batch\applied\B09-3_FC2\deepseek_apply\`

- 备份：`_before.json`（3046 线/379 孔，`identityVerified=true`）
- 基线 DRC：`_before_drc.json`（332 项，全 Connection Error；信号 203 点/80 网，Clearance=0）
- 终版 dump：`B09-3_FC2_final.json`（= `_after.json`，3925 线/485 孔，107 器件，copperLayers=6，`identityVerified=true`，sha256 `d830dfe76a273e6090c8fb9e600f3fbfe8228cc607285f3d9595265889ceeae2`）
- 终版 DRC：`B09-3_FC2_final_drc.json`（237 项，全 Connection Error；全文 `clearance` 字样出现 0 次，sha256 `63c693de338c3bff47a780a6a4ac4ffaa1e812c8b3fd908c12106b1502c60a8d`）
- 分批：`chunks/chunk_01..09.json` + `manifest.json`；日志 `logs/dryrun_*.json`、`logs/apply_*.json`、`logs/save_*.json`、`logs/dump_*.json`、`logs/drc_*.json`
- 回退：`logs/ripup_chunk04.json`、`_rollback_teardrop_inventory.json`、`_rollback_teardrop_delete_result.json`、`logs/drc_after_td_cleanup.json`
- 终检：`_final_save.json`、`_final_reload.json`
- 进度：`progress.jsonl`（9 批 + final_verify）
- 脚本：`run_chunks_b09_3.py`、`_teardrop_cleanup_b09_3_rollback.py`

## 7. 异常

1. chunk 01 首次运行时驱动进程在 `doc reload` 输出解码处崩溃（Windows GBK vs UTF-8，非 EDA 故障）；铜已完整写入并 save，修正编码后重跑同批（幂等替换同网同几何，`created=0`）并用 fresh dump 核对，最终记录为 OK。
2. chunk 04 泪滴冲突（§3），已回退并清理孤儿泪滴，未扩大范围。
3. 板框为 AABB 近似（connector `unexpected-start:R`），dump 中 `partial[]` 如实记录；终版 DRC 无任何板框相关 Clearance。
