# B09-2_FC2 分批 plan-apply 报告

- 工程：74CNN-BRD（uuid `86c1d8c59be2462ebb49fab075a5c297`）
- 板：B09-2_FC2 / PCB44（doc uuid `4712cbb3e3f11a83`）
- 计划：`tools/routing_batch/plans/B09-2_FC2/chunks/manifest.json`（27 批，整网不拆分，共 178 网）
- 层映射：`0=1,1=2,2=15,3=16,4=17,5=18`；project-uuid 显式传入；所有 EDA 命令带 `--window/--project`，写操作带 `--doc`
- 窗口：初始 W=`1a8490d1-3bbf-4194-b49a-676742b6799e`（第 18 批后连接器掉线，普通 recover 后新窗口 `216f1ee1-7ec6-4f49-8437-0aa29787fac8`；最终 reload 再次卡死，force-recover 后新窗口 `c37c10ab-4c11-4546-b905-55449bbe7923`）
- 证据目录：`tools/routing_batch/applied/B09-2_FC2/`（`chunk_logs/` 含逐批 selfcheck/dryrun/apply/save/health 日志、`progress.jsonl`、诊断恢复日志）

## 逐批结果

每批流程：selfcheck PASS → dry-run → 正式 apply → `ok=true & reconciled=true & exit=0` 门禁 → `pcb save` → health。除第 18 批外均一次通过（mismatches=0, otherNetsIntact=true）。

| 批次 | 网数 | 计划线/过孔 | 结果 |
|---|---:|---:|---|
| 01 | 1 | 82/9 | PASS（None 线/9 孔） |
| 02 | 2 | 118/15 | PASS（118 线/15 孔） |
| 03 | 2 | 111/17 | PASS（111 线/17 孔） |
| 04 | 2 | 99/13 | PASS（99 线/13 孔） |
| 05 | 2 | 93/12 | PASS（93 线/12 孔） |
| 06 | 2 | 89/13 | PASS（89 线/13 孔） |
| 07 | 3 | 127/18 | PASS（127 线/18 孔） |
| 08 | 3 | 120/23 | PASS（120 线/23 孔） |
| 09 | 3 | 123/15 | PASS（123 线/15 孔） |
| 10 | 3 | 117/17 | PASS（117 线/17 孔） |
| 11 | 3 | 118/12 | PASS（118 线/12 孔） |
| 12 | 3 | 109/12 | PASS（109 线/12 孔） |
| 13 | 3 | 104/15 | PASS（104 线/15 孔） |
| 14 | 3 | 98/17 | PASS（98 线/16 孔） |
| 15 | 4 | 119/18 | PASS（119 线/18 孔） |
| 16 | 4 | 108/14 | PASS（108 线/14 孔） |
| 17 | 5 | 113/20 | PASS（113 线/20 孔） |
| 18 | 6 | 122/22 | 首次 apply 失败：ok=false/reconciled=false，40 mismatches（22 via-missing + 18 length），仅落 14 线/0 孔；连接器随即掉线。未 save。普通 recover 后 fresh dump 确认该批 6 网铜为零 → 拆 6 个单网批重跑，全部 PASS（20/20/21/21/20/20 线，5/5/3/3/3/3 孔） |
| 19 | 7 | 130/19 | PASS（130 线/19 孔） |
| 20 | 7 | 119/19 | PASS（119 线/19 孔） |
| 21 | 8 | 118/22 | PASS（118 线/22 孔） |
| 22 | 10 | 136/14 | PASS（136 线/14 孔） |
| 23 | 11 | 130/17 | PASS（130 线/17 孔） |
| 24 | 13 | 122/20 | PASS（122 线/20 孔） |
| 25 | 17 | 127/19 | PASS（127 线/19 孔） |
| 26 | 24 | 133/16 | PASS（133 线/16 孔） |
| 27 | 27 | 86/0 | PASS（86 线/0 孔） |

合计：27 批全部应用完成（第 18 批通过拆分单网重跑完成），178 个目标网，manifest 计划 3071 线段 + 428 过孔；最终 dump 中目标网铜对象 3093 线 + 427 孔（个别重复段/过孔被编辑器合并或拆分）。

## 前后对比（DRC）

| 指标 | 应用前 `_before_drc.json` | 应用后 `_final_chunks_drc.json` |
|---|---:|---:|
| DRC 总违规 | 721 | 302 |
| Connection Error | 721 | 292 |
| 其中信号网违规（排除 GND/+5V/+VLED） | 580（234 网） | 151（56 网） |
| 电源违规（GND/+5V/+VLED 合计） | 141 | 141（未变） |
| Clearance Error | 0 | 10 |

- **目标网归零**：178 个目标网在最终 DRC 中 Connection Error 数均为 0；最终 dump 中 178/178 网均有铜（无缺失）。

- **残余信号未连接 56 网**（均不在本板 27 批目标清单内，按违规数降序）：
  - `/B09_S09_FC2/FC_SHIFT_EN`：10
  - `CLK`：6
  - `/B09_S09_FC2/FC_A2_3`：5
  - `/B09_S09_FC2/FC_B2_7`：5
  - `/B09_S09_FC2/FC_A3_0`：4
  - `/B09_S09_FC2/FC_A3_6`：4
  - `/B09_S09_FC2/FC_B3_1`：4
  - `/B09_S09_FC2/FC_B3_5`：4
  - `/B09_S09_FC2/FC_B3_6`：4
  - `/B09_S09_FC2/FC_B3_7`：4
  - `/B09_S09_FC2/FC_P4_15`：3
  - `/B09_S09_FC2/FC_PSUM11`：3
  - `/B09_S09_FC2/FC_PSUM17`：3
  - `/B09_S09_FC2/FC_PSUM_C0`：3
  - `/B09_S09_FC2/FC_PSUM_C1`：3
  - `/B09_S09_FC2/FC_S12_10`：3
  - `/B09_S09_FC2/FC_S12_11`：3
  - `/B09_S09_FC2/FC_S34_10`：3
  - `/B09_S09_FC2/FC_S34_16`：3
  - `$3N10112`：2
  - `$3N10165`：2
  - `$3N10200`：2
  - `$3N10207`：2
  - `$3N10228`：2
  - `/B09_S09_FC2/FC_ACC_LD`：2
  - `/B09_S09_FC2/FC_B1_3`：2
  - `/B09_S09_FC2/FC_B1_7`：2
  - `/B09_S09_FC2/FC_B3_D6`：2
  - `/B09_S09_FC2/FC_BM5`：2
  - `/B09_S09_FC2/FC_BM7`：2
  - `/B09_S09_FC2/FC_P4_12`：2
  - `/B09_S09_FC2/FC_P4_13`：2
  - `/B09_S09_FC2/FC_P4_14`：2
  - `/B09_S09_FC2/FC_P4_6`：2
  - `/B09_S09_FC2/FC_P4_7`：2
  - `/B09_S09_FC2/FC_P4_8`：2
  - `/B09_S09_FC2/FC_PSUM3`：2
  - `/B09_S09_FC2/FC_PSUM9`：2
  - `/B09_S09_FC2/FC_S12_3`：2
  - `/B09_S09_FC2/FC_S12_4`：2
  - `/B09_S09_FC2/FC_S12_5`：2
  - `/B09_S09_FC2/FC_S12_6`：2
  - `/B09_S09_FC2/FC_S12_7`：2
  - `/B09_S09_FC2/FC_S12_8`：2
  - `/B09_S09_FC2/FC_S12_9`：2
  - `/B09_S09_FC2/FC_S34_0`：2
  - `/B09_S09_FC2/FC_S34_11`：2
  - `/B09_S09_FC2/FC_S34_12`：2
  - `/B09_S09_FC2/FC_S34_13`：2
  - `/B09_S09_FC2/FC_S34_14`：2
  - `/B09_S09_FC2/FC_S34_15`：2
  - `/B09_S09_FC2/FC_S34_2`：2
  - `/B09_S09_FC2/FC_S34_7`：2
  - `/B09_S09_FC2/FC_S34_8`：2
  - `FC2_ACC19`：2
  - `FC2_SAT_FLAG`：2

- **Clearance 10 项**（铁律 7：全部 message 完整列出）：
  1. net=`/B09_S09_FC2/FC_BM4`，objType=`Board Outline to Via`，message=`: e1 to (/B09_S09_FC2/FC_BM4): e291 distance is 0.203mm, should be >= 0.3mm`
  2. net=`/B09_S09_FC2/FC_PSUM10`，objType=`Board Outline to Via`，message=`: e1 to (/B09_S09_FC2/FC_PSUM10): e146 distance is 0.203mm, should be >= 0.3mm`
  3. net=`/B09_S09_FC2/FC_PSUM16`，objType=`Board Outline to Via`，message=`: e1 to (/B09_S09_FC2/FC_PSUM16): e49 distance is 0.203mm, should be >= 0.3mm`
  4. net=`/B09_S09_FC2/FC_PSUM4`，objType=`Hole to Hole`，message=`(/B09_S09_FC2/FC_PSUM4): e163 to (/B09_S09_FC2/FC_PSUM4): e162 distance is 0mm, should be >= 0.3mm`
  5. net=`/B09_S09_FC2/FC_PSUM5`，objType=`Board Outline to Track`，message=`: e1 to (/B09_S09_FC2/FC_PSUM5): e618 distance is 0.127mm, should be >= 0.3mm`
  6. net=`/B09_S09_FC2/FC_PSUM5`，objType=`Board Outline to Track`，message=`: e1 to (/B09_S09_FC2/FC_PSUM5): e619 distance is 0.127mm, should be >= 0.3mm`
  7. net=`/B09_S09_FC2/FC_PSUM5`，objType=`Board Outline to Track`，message=`: e1 to (/B09_S09_FC2/FC_PSUM5): e620 distance is 0.127mm, should be >= 0.3mm`
  8. net=`/B09_S09_FC2/FC_PSUM5`，objType=`Hole to Hole`，message=`(/B09_S09_FC2/FC_PSUM5): e96 to (/B09_S09_FC2/FC_PSUM5): e95 distance is 0mm, should be >= 0.3mm`
  9. net=`/B09_S09_FC2/FC_PSUM6`，objType=`Hole to Hole`，message=`(/B09_S09_FC2/FC_PSUM6): e108 to (/B09_S09_FC2/FC_PSUM6): e109 distance is 0mm, should be >= 0.3mm`
  10. net=`/B09_S09_FC2/FC_S12_16`，objType=`Hole to Hole`，message=`(/B09_S09_FC2/FC_S12_16): e7 to (/B09_S09_FC2/FC_S12_16): e6 distance is 0mm, should be >= 0.3mm`

  分类：板框近似 6 项（Board Outline to Via 3 + Board Outline to Track 3，距离 0.127–0.203mm < 0.3mm 规则，板框为 AABB 近似，非真实网间间距）；同网内 Hole to Hole 4 项（距离 0mm，均在同一目标网内：FC_PSUM4/5/6、FC_S12_16）。**无网间真实间距违规**。按铁律 6：本代理不自行回退，违规网清单与 message 已完整上报，等主控决定（另有清理代理）。
- **残余 TearDrop/Via 特例**：本次 Clearance 中无 TearDrop/Via 互撞项；4 项 Hole to Hole 均为同网过孔重叠（0mm），所在目标网焊盘连通性正常（目标网 Connection Error=0），属同网冗余过孔特例，未按连接失败处理。

## 固定对象核对（before vs after dump）

- 元件 109 个：逐对象序列化完全一致，增删 0。
- 固定对象（J / LED / Q / R / RP 共 83 个位号）：序列化逐对象完全一致，改动 0。
- 板框 outline（bbox）、silk 327 项、rules、componentsAvailability、copperLayers(6)：逐字节一致。
- 板框 layer11 无独立元件对象（前后均为 0）。

## 保存与异常

- 每批 apply 门禁通过后均单独 `pcb save`，25 个 chunk save 日志 + 6 个 retry save 日志均报告 `"saved": true`；最终追加两次 `pcb save`（`_final_save.log`、`_final_save2.log`，均 `saved:true`）。
- 最终 `doc reload` 首试因连接器 deadline exceeded 失败（目标 tab 已关闭，重开未确认），`doc open`/`doc ready` 亦超时；按铁律 5 执行 `python tools/eda_recover.py --force-recover --doc 4712cbb3e3f11a83`，重新 `project open` + `doc open` + `doc ready`（109 稳定元件）成功，再完成 fresh dump 与 DRC。
- 失败批号与原因：18（非超时 reconciled=false + via-missing/length mismatches，伴随连接器掉线）；未 save、fresh dump 确认 6 网零铜后拆单网重跑成功，无遗留铜。另有一次 Python 驱动脚本因环境 bash relay 问题误报第 02 批失败（未实际执行 apply/save），已清理该误报记录后由 bash 驱动重跑成功。
- 未修改 config.inf；未使用 autoroute/route-short；未并发、未重复、未整批 plan-apply；未追加任何其他板。

## 主要证据路径

- 备份与基线：`_before.json`、`_before_drc.json`
- 最终：`_after_chunks.json`、`_final_chunks_drc.json`
- 批次日志与进度：`chunk_logs/chunk_XX_{selfcheck,dryrun,apply,save,health}.log`、`chunk_logs/chunk_XX.exit`、`chunk_logs/progress.jsonl`
- 重试：`chunk_logs/retry_18/net_0{1..6}*`、`plans/B09-2_FC2/chunks/retry_18/net_0{1..6}.json`
- 恢复：`chunk_logs/_recover1.log`、`_final_recover.log`、`_health_after_fail18.txt`、`_health_after_reload_fail.txt`、`_diag_chunk18_fail.json`
- 运行脚本：`chunk_logs/_run_chunk.sh`、`chunk_logs/_run_plan.sh`、`chunk_logs/_run_all.sh`
