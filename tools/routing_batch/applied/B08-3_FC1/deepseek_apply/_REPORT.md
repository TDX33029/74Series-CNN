# B08-3_FC1 deepseek_apply 应用报告（_REPORT.md）

- 板：B08-3_FC1（doc uuid `02934d45a8fe13ce`，PCB113），工程 74CNN-BRD
- 窗口：`5adf5b61-e21f-4f17-824f-174e98216f78`（唯一窗口，无断连）
- 计划：`plans/B08-3_FC1/frozen/deepseek_plan_FROZEN.json`，sha256 `1cb7b1d3f3240c072b74a0361697294b62504d0f60e5e889587b95e431f8f8d2`，42 网 / 1019 线 / 131 孔，check_plan2 PASS
- 层映射 `0=1,1=2,2=15,3=16,4=17,5=18`；仅 `pcb plan-apply` 显式坐标队列，未用 autoroute / route-short
- 详细逐批记录与证据索引见同级 `../B08-3_FC1_ROUTE_REPORT.md`

## 结果

| 指标 | 前 | 后 |
|---|---:|---:|
| 信号未连接点数（排除 GND/+5V/+VLED） | 216 | **156** |
| 信号未连接网数 | 80 | 40 |
| 排除 2 个跳过网后的未连接点/网 | 216 / 80 | **129 / 38** |
| Clearance | 0 | **0** |
| DRC 总违规 | 346 | 286（全 Connection Error） |
| 电源网未连接 | 130 | 130（未变） |

- 应用网数：**40 / 42**（932 线 + 120 孔，与计划逐网完全一致；非计划网铜变化 0）
- 固定对象：元件 107、板框、丝印 321、规则、全部 pad 逐项 MATCH；J/LED/Q/R/RP 未改动
- saved：**true**（`_final_save.json` → `result.saved=true`；`doc reload` 成功）
- 分批：8 批，每批 ≤150 对象；每批 selfcheck → dry-run → apply(ok+reconciled) → save → reload → fresh dump → DRC

## 跳过网清单（2 网，87 线 / 11 孔）

| 网 | 原因 | 基线/终值未连接 |
|---|---|---:|
| `/B08_S09_FC1/FC_MEM_STAT_NWE` | 与 `FC_A_LAT5` 基线幽灵泪滴 `e1097/e1098` 0mm 冲突（批 02） | 2 → 10 |
| `/B08_S09_FC1/FC_P1_15` | 与 `FC_B1_D5` 基线幽灵泪滴 `e903` 0.089mm 冲突（批 03） | 3 → 17 |

处置：仅 `pcb rip-up --net <触发网>`（删 54/5 与 32/6，`skippedLockedTotal=0`），未删任何泪滴、未整体回滚；跳过后 Clearance 立即归零。两网 +22 点为 rip-up 产生的孤儿泪滴断线假象，未按主控禁令枚举删除。

## 异常

- 批 02/03 泪滴类 Clearance（6 项 / 1 项），已按 §跳过处理；其余 6 批 Clearance=0。
- 无断连、无超时、无 force-recover；DRC 退出码 1 为 `passed:false` 设计；config.inf 未修改。

## 证据

- 终版：`../B08-3_FC1_final.json`、`../B08-3_FC1_final_drc.json`、`../B08-3_FC1_final_drc_confirm.json`（第二次 DRC，multiset 与首次完全相同）
- 基线：`_before.json`、`_before_drc.json`；整板 dry-run：`_dryrun_all.json`
- 分批：`plan_chunks/chunk_01..08.json`、`logs/`（selfcheck/dryrun/apply/save/reload/dump/drc/status + progress.jsonl）
- 逐批 dump/DRC：`_after_01..08.json`、`_after_02_fix.json`、`_after_03_fix.json`、`_batch_01..08_drc.json`、`_batch_02_fix_drc.json`、`_batch_03_fix_drc.json`
- 终检：`_final_save.json`、`_final_reload.txt`、`_verify_final.py`、`_verify_final.log`
- 驱动：`run_apply_b08_3.py`
