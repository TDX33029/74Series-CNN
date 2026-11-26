# B08-3_FC1 — DeepSeek 冻结快照 42 网方案应用报告

- 工程：74CNN-BRD，project uuid `86c1d8c59be2462ebb49fab075a5c297`
- 板：B08-3_FC1，doc uuid `02934d45a8fe13ce`（`pcb docs` 中显示为 PCB113）
- 窗口 W：`5adf5b61-e21f-4f17-824f-174e98216f78`（全程唯一窗口；无断连、无 churn、无 recover / force-recover）
- 计划：`tools/routing_batch/plans/B08-3_FC1/frozen/deepseek_plan_FROZEN.json`
  - sha256 `1cb7b1d3f3240c072b74a0361697294b62504d0f60e5e889587b95e431f8f8d2`（开工时复核，与主控给定值一致）
  - 42 网 / 1019 lines / 131 vias；`check_plan2.py` = `RESULT: PASS`（0 collinear overlapping pairs）
- 层映射：`--layer-map 0=1,1=2,2=15,3=16,4=17,5=18`
- 执行时间：2026-11-26 00:25Z – 00:56Z

## 1. 结果摘要

| 指标 | 基线（应用前） | 终值（应用后） |
|---|---:|---:|
| 信号未连接点数（排除 GND/+5V/+VLED） | **216** | **156**（-60） |
| 信号未连接网数 | 80 | **40** |
| 同上，排除 2 个跳过网 | 216 | **129**（-87） |
| Clearance 违规 | **0** | **0** |
| DRC 总违规（全 Connection Error） | 346 | 286 |
| 电源网未连接（GND/+5V/+VLED） | 130 | 130（未变） |
| copperLayers | 6 | 6 |
| pours / fills / regions / arcs | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 |
| saved | — | **true** |

- 42 网计划中 **40 网成功落地**（932 线 + 120 孔，与计划逐网完全一致），2 网因基线幽灵泪滴冲突 rip-up 跳过。
- 40 个落地网在终检 DRC 中残余未连接 **0**；38 个非计划网残余未连接点 **129 → 129 完全未变**；无任何网变差。
- 固定对象（107 元件、板框、丝印 321、规则、107 个元件的全部 pad 坐标/网络/层）全部逐项 MATCH；J/LED/Q/R/RP 未改动；未动电源网（GND/+5V/+VLED 前后铜均 0/0）。

## 2. 分批应用（8 批，均 ≤150 对象）

切批方式：按对象数贪心装箱（每批 lines+vias ≤150），整网不拆分。切出的 8 个 chunk 文件在 `deepseek_apply/plan_chunks/`，每个均单独 `check_plan2.py` = PASS。

每批流程：selfcheck → `plan-apply --dry-run` → 正式 `plan-apply` → 门禁（exit=0 / ok / reconciled=true / otherNetsIntact=true）→ `pcb save` → `doc reload` → `doc ready` → fresh dump → `pcb drc --json --timeout 120`。单命令超时 1800 s（apply）/900 s（其余）。

| 批 | 网数 | 网 | 计划线/孔 | 实际创建 | apply | saved | Clearance | 信号未连接 |
|---|---:|---|---:|---:|---|---|---:|---:|
| 01 | 2 | FC_B_LOAD, FC_B_LAT3 | 130/14 | 130/14 | ok reconciled | true | 0 | 211 |
| 02 | 3 | FC_PSUM0, FC_MEM_STAT_NWE, FC_S12_2 | 134/16 | 134/16 | ok reconciled | true | **6** → 见 §3 | 204 → 修复后 214 |
| 03 | 3 | FC_B0_D2, FC_S12_12, FC_P1_15 | 127/21 | 127/21 | ok reconciled | true | **1** → 见 §3 | 207 → 修复后 224 |
| 04 | 4 | FC1_REQ_QSTB, FC_B_LAT7, FC_A1_D4, FC_P1_14 | 132/18 | 132/18 | ok reconciled | true | 0 | 216 |
| 05 | 5 | FC_S12_15, FC_P2_9, FC_S12_10, FC_S12_5, FC_S12_6 | 135/14 | 135/14 | ok reconciled | true | 0 | 206 |
| 06 | 6 | FC_S34_1, FC_S34_0, FC_S12_16, FC_S12_4, FC_S12_8, FC_P2_11 | 134/16 | 134/16 | ok reconciled | true | 0 | 194 |
| 07 | 7 | FC_P2_8, FC_A0_D7, FC_S12_11, FC_P1_11, FC_P2_5, FC_P2_10, FC_P2_14 | 130/17 | 130/17 | ok reconciled | true | 0 | 180 |
| 08 | 12 | FC_P1_5, $2N2474, FC_P1_7, FC_P2_6, FC_S12_C1, $2N2404, $2N2439, FC_P1_6, $2N2453, $2N2390, $2N2432, $4N185 | 97/15 | 97/15 | ok reconciled | true | 0 | 156 |
| **合计** | **42（40 落地）** | | **1019/131** | **932/120** | 8/8 ok | 8/8 true | 终值 0 | 216 → 156 |

整板 dry-run（只读）在开工时先行执行：`ok=true, dryRun=true, otherNetsIntact=true, linesCreated=1019, viasCreated=131, linesDeleted=0, viasDeleted=0`（42 网基线铜均为 0，替换即全新建）。

## 3. 泪滴冲突处置（与 B09-3 同源，按主控指示执行）

根因：本板存在历史 rip-up 残留的“幽灵泪滴”，`pcb dump` 不导出泪滴，离线规划不可见 → 系统性盲区。本次两次冲突均为基线泪滴（非本次生成）与计划新铜 0–0.089 mm 重叠。

**批 02（6 项 Clearance，全部 gap 0 / 0.049 mm）**
- 冲突对象：`FC_A_LAT5` 基线幽灵泪滴 `e1097`/`e1098`（该网基线铜 0 线 0 孔）vs `FC_MEM_STAT_NWE` 计划过孔 (400, -1253.3465) 及新 track `e3135`/`e3136`。
- 处置：`pcb rip-up --net /B08_S09_FC1/FC_MEM_STAT_NWE` → exit 0，删 54 线 / 5 孔，`skippedLockedTotal=0`（泪滴不删）。
- 同批 `FC_PSUM0`、`FC_S12_2` 与冲突无关，保留（回读 53/8、27/3 与计划一致）。
- 修复后 DRC：Clearance=0，信号 214（216 基线 - 3 PSUM0 - 2 S12_2 + MEM_STAT 10 个残留泪滴断线）。

**批 03（1 项 Clearance，gap 0.089 mm）**
- 冲突对象：`FC_P1_15` 新 Inner3 track `e3317` vs `FC_B1_D5` 基线幽灵泪滴 `e903`（该网基线铜 0 线 0 孔）。
- 处置：`pcb rip-up --net /B08_S09_FC1/FC_P1_15` → exit 0，删 32 线 / 6 孔，`skippedLockedTotal=0`。
- 同批 `FC_B0_D2`、`FC_S12_12` 保留（回读 49/8、45/7 与计划一致）。
- 修复后 DRC：Clearance=0，信号 224（214 - 2 - 2 + P1_15 残留 16 泪滴 + 1 TH pad）。

两次处置均只删触发网的新增 track/via，未枚举/删除任何泪滴；基线健康泪滴（`FC_A_LAT5` 6 项、`FC_B1_D5` 8 项）完整保留。`rip-up` 后均 save → reload → fresh dump 核对，`staleRisk` 未出现。

### 跳过网清单（2 网，87 线 / 11 孔未落地）

| 网 | 跳过原因 | 基线未连接 | 终值未连接 | 终值构成 |
|---|---|---:|---:|---|
| `/B08_S09_FC1/FC_MEM_STAT_NWE` | 与 `FC_A_LAT5` 基线幽灵泪滴 0 mm 冲突 | 2 | 10 | 10 × Teardrop（rip-up 后孤儿泪滴） |
| `/B08_S09_FC1/FC_P1_15` | 与 `FC_B1_D5` 基线幽灵泪滴 0.089 mm 冲突 | 3 | 17 | 16 × Teardrop + 1 × TH Pad |

- 两网铜均为 0 线 / 0 孔（与原基线一致，即恢复原状，非新增破坏）。
- 孤儿泪滴未删除：主控明确禁止枚举删除泪滴（B09-2 曾误删健康泪滴导致更多断线）。故这两网的 +22 点全部为孤儿泪滴断线假象，若后续按 B09-3 方式脚本清理孤儿泪滴可精确回落。

## 4. 逐网落地核对（终版 dump vs 计划）

全部 42 网逐网 lines/vias 计数与计划比对：**40 网完全一致，2 网为 0/0（跳过），0 个不一致**。40 个落地网合计新增 932 线 / 120 孔，与计划该 40 网的 932/120 完全相等；非计划网铜变化：**[]**（0 个网被改动）。

## 5. 固定对象核对（before vs final，独立脚本 `_verify_final.py`）

| 对象 | before | final | 结论 |
|---|---|---|---|
| 元件 | 107，hash `d0cf9974fa8c96b7` | 107，hash `d0cf9974fa8c96b7` | MATCH |
| 板框 outline | hash `785f2eecddfcdf2c` | hash `785f2eecddfcdf2c` | MATCH |
| 丝印 | 321，hash `d8cfd32b5e80d79e` | 321，hash `d8cfd32b5e80d79e` | MATCH |
| DRC 规则 | hash `4d48420623a64bc0` | hash `4d48420623a64bc0` | MATCH |
| 铜层数 | 6 | 6 | 未变 |
| 元件 pad（编号/网络/层/坐标） | — | — | 107 元件逐项 diff = `[]` |

- J×1、LED×21、Q×20、R×41、RP×1 均未改动；板框 layer 11 未被触碰。
- 电源网：GND / +5V / +VLED 前后铜均 0 线 0 孔，未铺铜、未 power-plane、未 via-stitch、未 pour-rebuild（pours=fills=regions=0）。
- DRC 中 GND/+5V/+VLED 未连接点数 130 → 130 未变。

## 6. 终检与 saved

1. 最终 `pcb save` → `ok=true, result.saved=true`（`_final_save.json`）。
2. `doc reload 02934d45a8fe13ce` 成功（saved → closed → reopened），`doc ready` 可读 107 稳定元件；无超时、无降级。
3. reload 后 fresh dump → `B08-3_FC1_final.json`：3794 线 / 499 孔 / 107 器件 / copperLayers=6，`identityVerified=true`，`staleRisk` 不存在，`availability` 全 available，`partial` 仅板框 AABB 近似提示。
   - sha256 `05f88e6edc369034537733cdf62921a83b19ad5f0bc014fdbd7fc64c10174667`，semanticSha256 `75444dbcacea1bc35506d249138f8bee8d2a65e0797a860eb0bdce49221b644e`
4. 权威 DRC `B08-3_FC1_final_drc.json`（`pcb drc --json --timeout 120`）：total 286，counts `{Connection Error: 286}`，**Clearance 0**，信号未连接 156 点 / 40 网。
5. 稳定性：连跑第二次 `_final_drc_run2.json`（= `B08-3_FC1_final_drc_confirm.json`），total 286、信号 156 / 40 网、Clearance 0；两次违规 multiset **完全相同**（仅 globalIndex 编号顺序不同，故文件 sha256 不同）。

DRC 原生 `passed=false`（仍有 286 个 Connection Error，CLI 退出码 1），属预期；终检 JSON 全文不含 "clearance" 字样。

## 7. 异常

1. 批 02 / 批 03 泪滴冲突（§3），已按主控指示仅 rip-up 触发网并跳过，未整体回滚、未删泪滴。
2. 无窗口断连、无连接器降级、无超时、无 GBK 解码崩溃；未使用 recover / force-recover / taskkill。
3. DRC 退出码 1 为 `passed:false` 设计（286 连接错误），非执行异常。
4. 板框为 AABB 近似（connector `unexpected-start:R`），dump `partial[]` 如实记录；终检无任何板框相关 Clearance。
5. `config.inf` 未修改。

## 8. 证据路径

相对 `tools/routing_batch/applied/B08-3_FC1/`：

- 终版产物：`B08-3_FC1_final.json`（+ `.capture.json`）、`B08-3_FC1_final_drc.json`（sha256 `3890b0f65dd20ed2…`）、`B08-3_FC1_final_drc_confirm.json`（第二次，sha256 `6af5d476654b3cbd…`）、`B08-3_FC1_ROUTE_REPORT.md`（本文件）
- 基线：`deepseek_apply/_before.json`（+ capture）、`deepseek_apply/_before_drc.json`
- 分批计划：`deepseek_apply/plan_chunks/chunk_01..08.json`
- 分批日志：`deepseek_apply/logs/chunk_<tag>_selfcheck.log`、`_dryrun.json`、`_apply.json`、`_save.json`、`_reload.txt`、`_ready.txt`、`_dump.txt`、`_drc.txt`、`_status.json`、`progress.jsonl`
- 逐批 dump：`deepseek_apply/_after_01..08.json`、`_after_02_fix.json`、`_after_03_fix.json`
- 逐批 DRC：`deepseek_apply/_batch_01..08_drc.json`、`_batch_02_fix_drc.json`、`_batch_03_fix_drc.json`、`_final_drc_run2.json`
- 回退：`deepseek_apply/logs/chunk_02_ripup_memstat.json`、`chunk_03_ripup_p1_15.json`、`chunk_02_fix_status.json`、`chunk_03_fix_status.json`
- 终检：`deepseek_apply/_final_save.json`、`_final_reload.txt`、`deepseek_apply/_verify_final.py`、`deepseek_apply/_verify_final.log`
- 驱动脚本：`deepseek_apply/run_apply_b08_3.py`
