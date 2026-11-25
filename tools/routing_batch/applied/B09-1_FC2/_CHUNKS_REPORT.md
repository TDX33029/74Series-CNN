# B09-1_FC2 分批 plan-apply 报告

- 工程：74CNN-BRD（uuid `86c1d8c59be2462ebb49fab075a5c297`）
- 板：B09-1_FC2 / PCB116（doc uuid `8a3a76f2e90b7946`）
- 计划：`tools/routing_batch/plans/B09-1_FC2/chunks/manifest.json`（37 批，整网不拆分，共 232 网）
- 层映射：`0=1,1=2,2=15,3=16,4=17,5=18`；project-uuid 显式传入；所有命令带 `--window/--project`，写操作带 `--doc`
- 初始窗口 W=`90e25c0d-fd1b-40f5-8159-62668a3751d9`（第 15 批后连接器掉线，恢复后新窗口 `7180491c-ac77-4649-9495-7aa3c6bb801b`；第 29 批后再次掉线并 force-recover，最终窗口 `1a8490d1-3bbf-4194-b49a-676742b6799e`）
- 证据目录：`tools/routing_batch/applied/B09-1_FC2/`（`chunk_logs/` 含逐批 selfcheck/dryrun/apply/save/health 日志、`progress.jsonl`、诊断恢复日志）

## 逐批结果

每批流程：selfcheck PASS → dry-run → 正式 apply → `ok=true & reconciled=true & exit=0` 门禁 → `pcb save` → health。除第 15、29 批外均一次通过（mismatches=0, otherNetsIntact=true）。

| 批次 | 网数 | 计划线/过孔 | 结果 |
|---|---:|---:|---|
| 01 | 2 | 135/13 | PASS（135 线/13 孔） |
| 02 | 2 | 121/15 | PASS（121/15） |
| 03 | 2 | 111/14 | PASS（111/14） |
| 04 | 2 | 110/12 | PASS（110/12） |
| 05 | 2 | 102/14 | PASS（102/13；1 条重复段被编辑器合并） |
| 06 | 2 | 98/13 | PASS（98/13） |
| 07 | 2 | 100/10 | PASS（100/10） |
| 08 | 2 | 98/9 | PASS（98/9） |
| 09 | 2 | 99/6 | PASS（99/6） |
| 10 | 2 | 95/9 | PASS（95/9） |
| 11 | 2 | 93/10 | PASS（93/10） |
| 12 | 3 | 131/16 | PASS（131/16） |
| 13 | 3 | 128/17 | PASS（128/17） |
| 14 | 3 | 121/15 | PASS（121/15） |
| 15 | 3 | 109/11 | 首次 apply 失败：ok=false/reconciled=false，21 mismatches，仅落 31 线/0 孔；连接器随即掉线。未 save。fresh dump 确认该批 3 网铜为零 → 拆 3 个单网批重跑，全部 PASS（38+38+33 线，4+2+5 孔） |
| 16 | 4 | 136/12 | PASS（136/12） |
| 17 | 4 | 125/18 | PASS（125/18） |
| 18 | 4 | 124/15 | PASS（124/15） |
| 19 | 4 | 121/14 | PASS（121/14） |
| 20 | 4 | 114/15 | PASS（114/15） |
| 21 | 5 | 133/14 | PASS（133/14） |
| 22 | 5 | 125/14 | PASS（125/14） |
| 23 | 5 | 120/13 | PASS（120/13） |
| 24 | 6 | 136/14 | PASS（136/14） |
| 25 | 6 | 127/15 | PASS（127/15） |
| 26 | 6 | 120/13 | PASS（120/13） |
| 27 | 7 | 129/19 | PASS（129/19） |
| 28 | 7 | 126/15 | PASS（126/15） |
| 29 | 7 | 118/15 | 首次 apply 失败：ok=false/reconciled=false，34 mismatches，仅落 13 线/0 孔；连接器掉线（windows=[]）。未 save。普通 `eda_recover.py --recover` 后 `eda_recover.py --force-recover --doc` 恢复；fresh dump 确认该批 7 网铜为零 → 拆 7 个单网批重跑，全部 PASS（118 线/15 孔） |
| 30 | 8 | 122/13 | PASS（122/13） |
| 31 | 9 | 121/16 | PASS（121/16） |
| 32 | 10 | 125/13 | PASS（125/13） |
| 33 | 13 | 132/18 | PASS（132/18） |
| 34 | 15 | 124/20 | PASS（124/20） |
| 35 | 18 | 125/20 | PASS（125/20） |
| 36 | 28 | 143/7 | PASS（143/7） |
| 37 | 23 | 70/0 | PASS（70/0） |

合计：37 批全部应用完成（15、29 批通过拆分单网重跑完成），232 个目标网，manifest 计划 4367 线段 + 497 过孔；最终 dump 中目标网铜对象 4380 线 + 496 孔（与计划一致，个别重复段/过孔被编辑器合并）。

## 前后对比（DRC）

| 指标 | 应用前 `_before_drc.json` | 应用后 `_final_chunks_drc.json` |
|---|---:|---:|
| DRC 总违规 | 770 | 321 |
| Connection Error | 770 | 199 |
| 其中信号网违规（排除 GND/+5V/+VLED） | 617（250 网） | 168（31 网） |
| 电源违规（GND 89 / +5V 42 / +VLED 22） | 153 | 153（未变） |
| Clearance Error | 0 | 122（13 网） |

- **目标网归零**：232 个目标网在最终 DRC 中 Connection Error 数均为 0；最终 dump 中 232/232 网均有铜（无缺失）。
- **残余信号未连接 31 网**（均不在本板 37 批目标清单内）：FC2_ACC20(5)、FC2_ACC23(5)、FC_OUT_DATA4(3)、FC2_REQ_Q1(3)、FC2_REQ_Q2(3)、FC2_REQ_Q5(3)、FC_BM11(2)、FC_PSUM11(2)、FC_SUM11(2)、FC_SUM20(2)、FC_SUM23(2)、FC_RQ_B01_3(2)、FC_RQ_B23_1(2)、FC_RQ_B23_4(2)、FC_RQ_B23_7(2)、FC_RQ_BYTE1(2)、FC_RQ_HIGH_L0_0(2)、FC_RQ_HIGH_L1_2(2)。本代理不扩线，留待主控决定。
- **Clearance 122 项**（按网对归并）：FC_BM3↔FC2_ACC21 44；FC_OUT_DATA5↔FC2_ACC31 28；FC_ACC_MR_N↔FC2_REQ_Q4 25；FC_ACC_MR_N↔FC_BM17 14；FC_RQ_B23_3↔FC2_ACC19 5；FC_BM5 板框近似 3；FC_PSUM10 板框近似 1；FC_RQ_HIGH 板框近似 1；FC2_REQ_Q3 孔间距 1。按铁律 6：Clearance>0 且多属 bbox 板框近似（板框 object id `4d956a0a226f350c`，bbox minX=-5/minY=-3233.3465/maxX=3942.0079/maxY=5，仅 5 项直接标为 Board Outline to Track/Via，距离 0.203–0.254mm < 0.3mm 规则），也有 Track-to-Track 0mm/0.049mm 等真实贴近；本代理不自行回退，违规网清单已上报，等主控决定（另有清理代理）。
- 残余 TearDrop/Via 相关 Clearance：TearDrop to Via 3、Hole to TearDrop 3、TearDrop to Track 4、Track to Via 14、Via to Via 2、Hole to Via 2；这些对象所在焊盘连通性正常（目标网无 Connection Error），属特例说明，未按连接失败处理。

## 固定对象核对（before vs after dump）

- 元件 115 个：逐对象序列化完全一致，增删 0。
- 板框 outline（bbox）、silk 345 项、rules、componentsAvailability、copperLayers(6)：逐字节一致。
- J / 板框 layer11 / LED / Q / R / RP 均未改动。

## 保存与异常

- 每批 apply 门禁通过后均单独 `pcb save`，日志报告 `"saved": true`；最终追加一次 `pcb save`（`_final_save.log`，`saved:true`）。
- 最终 `doc reload` 首试因连接器 deadline exceeded 失败（目标 tab 已关闭，重开未确认），随后按铁律 5 执行 `python tools/eda_recover.py --force-recover --doc 8a3a76f2e90b7946`，重新 `project open` + `doc open` + `doc ready`（115 稳定元件）成功，再完成 fresh dump 与 DRC。
- 失败批号与原因：15、29（均为非超时 reconciled=false + via-missing/length mismatches，伴随连接器掉线）；两次均不 save、fresh dump 确认零铜后拆单网重跑成功，无遗留铜。
- 未修改 config.inf；未使用 autoroute/route-short；未并发、未重复、未整批 plan-apply；未追加任何其他板。

## 主要证据路径

- 备份与基线：`_before.json`、`_before_drc.json`
- 最终：`_after_chunks.json`、`_final_chunks_drc.json`
- 批次日志与进度：`chunk_logs/chunk_XX_{selfcheck,dryrun,apply,save,health}.log`、`chunk_logs/chunk_XX.exit`、`chunk_logs/progress.jsonl`
- 重试：`chunk_logs/retry_15/net_0{1,2,3}*`、`chunk_logs/retry_29/net_0{1..7}*`
- 恢复：`chunk_logs/_recover1.log`、`_recover2.log`、`_final_recover.log`、`_diag_chunk15_fail.json`、`_diag_chunk29_fail.json`、`_health_after_*.txt`
- 运行脚本：`chunk_logs/_run_chunk.sh`、`chunk_logs/_run_plan.sh`
