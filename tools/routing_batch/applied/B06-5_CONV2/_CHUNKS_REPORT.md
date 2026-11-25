# B06-5_CONV2 分批布线应用报告

- 板名：B06-5_CONV2（PCB88），板 uuid `8f37d401e8303546`
- 工程：74CNN-BRD / `86c1d8c59be2462ebb49fab075a5c297`
- 计划：`tools/routing_batch/plans/B06-5_CONV2/chunks/manifest.json`（21 批，185 个目标网，整网不拆分；由 check_plan2.py 预自检）
- 驱动脚本：`tools/routing_batch/run_chunks_b06_5.py`（严格串行、单进程、每批 selfcheck → dry-run → apply → save → health；apply 超时 1800 s）
- 窗口历程：初始 `f207b44c-76a8-42e8-8607-a03725995795` → 第15批失败后 force-recover 换 `0b52661d-4a30-4ab6-89c5-07a78c32a957` → 终检 reload 超时后再次 force-recover 换 `90e25c0d-fd1b-40f5-8159-62668a3751d9`
- 所有 EDA 命令均显式带对应窗口、`--project 74CNN-BRD`，写操作带 `--doc 8f37d401e8303546`；每次 plan-apply 均带 `--layer-map 0=1,1=2,2=15,3=16,4=17,5=18` 与 `--project-uuid 86c1d8c59be2462ebb49fab075a5c297`。全程只用 `pcb plan-apply`，无 autoroute / route-short / GUI 自动布线。

## 备份与基线
- `_before.json`：`pcb dump --include-copper`，111 器件、铜线 0 / 过孔 0（基线全板无布铜）。板框为 AABB 近似（非矩形板框，边距为近似值）。
- `_before_drc.json`：`pcb drc --json --timeout 180`，总违规 671，全部 Connection Error；**信号未连接 430**、电源未连接 241、Clearance 0。

## 逐批结果（21 原批 + 8 个拆分子批）
| 批次 | 网数 | selfcheck | dry-run | apply ok/reconciled | 创建 lines+vias | save | 备注 |
|---|---|---|---|---|---|---|---|
| 01 | 2 | PASS | ok | True/True | 100+7 | saved=true | |
| 02 | 3 | PASS | ok | True/True | 128+16 | saved=true | |
| 03 | 3 | PASS | ok | True/True | 124+15 | saved=true | |
| 04 | 3 | PASS | ok | True/True | 113+13 | saved=true | |
| 05 | 3 | PASS | ok | True/True | 107+11 | saved=true | |
| 06 | 4 | PASS | ok | True/True | 133+15 | saved=true | |
| 07 | 4 | PASS | ok | True/True | 119+17 | saved=true | |
| 08 | 4 | PASS | ok | True/True | 124+8 | saved=true | |
| 09 | 4 | PASS | ok | True/True | 113+10 | saved=true | |
| 10 | 5 | PASS | ok | True/True | 124+17 | saved=true | |
| 11 | 5 | PASS | ok | True/True | 113+15 | saved=true | |
| 12 | 6 | PASS | ok | True/True | 128+11 | saved=true | |
| 13 | 6 | PASS | ok | True/True | 116+16 | saved=true | |
| 14 | 7 | PASS | ok | True/True | 127+14 | saved=true | |
| 15 | 8 | PASS | ok | **False/False** | 94+0 | 未 save | 非超时失败，40 项 mismatches（16 via-missing + 24 length）；未 save |
| 15a | 1 | PASS | ok | True/True | 17+2 | saved=true | C2_T1_4，按每网1批重跑 |
| 15b | 1 | PASS | ok | True/True | 16+3 | saved=true | C2_W1_9 |
| 15c | 1 | PASS | ok | True/True | 17+2 | saved=true | C2_W1_C0 |
| 15d | 1 | PASS | ok | True/True | 18+0 | saved=true | C2_IC1 |
| 15e | 1 | PASS | ok | True/True | 16+2 | saved=true | C2_OC25_3 |
| 15f | 1 | PASS | ok | True/True | 15+3 | saved=true | C2_W1_8 |
| 15g | 1 | PASS | ok | True/True | 15+2 | saved=true | C2_T1_C1 |
| 15h | 1 | PASS | ok | True/True | 15+2 | saved=true | C2_W1_6 |
| 16 | 11 | PASS | ok | True/True | 126+20 | saved=true | |
| 17 | 14 | PASS | ok | True/True | 128+14 | saved=true | |
| 18 | 20 | PASS | ok | True/True | 134+14 | saved=true | |
| 19 | 25 | PASS | ok | True/True | 143+6 | saved=true | |
| 20 | 38 | PASS | ok | True/True | 144+4 | saved=true | |
| 21 | 10 | PASS | ok | True/True | 30+0 | saved=true | |

- 成功 28 条 apply 记录（21 原批中除 15 外的 20 批 + 8 个 15a-h 子批），全部 `ok:true`、`reconciled:true`、`otherNetsIntact:true`、`saved:true`、health ok。累计应用 **185 个目标网**。
- 唯一失败批：15（非超时，`ok:false/reconciled:false`）。按铁律5：立即停止、不 save；随后连接器断连（`windows=[]`），执行授权 `python -I tools/eda_recover.py --force-recover --doc 8f37d401e8303546`，重开工程与目标文档后 fresh dump 发现 8 网中 7 网残留铜为 0，唯 `C2_T1_4` 残留 9 条 line；用 `pcb rip-up --net /B06_S08_CONV2/C2_T1_4` 清除（9 lines，0 vias），复测 8 网全部归零并 save 检查点，再将 chunk_15 按每网1批拆成 15a-h 全部重跑成功。未从头重来已完成批次。
- 终检 `doc reload` 再次遇 18s 连接器超时（reopen 未确认），第二次授权 force-recover 换窗 `90e25c0d-...` 后重开工程与文档成功，完成 fresh dump + DRC。

## 终检（reload → dump → DRC）
- `_after_chunks.json`：111 器件、铜 lines=2505、vias=259，锁定铜 0。
- `_final_chunks_drc.json`：总违规 256（Connection Error 248 + Clearance Error 8）。

| 指标 | 前 | 后 |
|---|---|---|
| 信号网未连接点（排除 GND/+5V/+VLED） | 430 | 7 |
| 电源网未连接点 | 241 | 241 |
| Clearance Error | 0 | 8 |
| 目标网缺铜数 | 185/185 | 0/185 |

### Clearance 违规（按铁律6仅报告，不自行回退，留待主控/清理代理决定）
8 项全部为 `Board Outline to Track/Via`，根因为 dump 报告的非矩形板框 AABB 近似（`unexpected-start:R`），测得的 0.127mm / 0.203mm 小于 0.3mm 规则。涉及 6 个目标网：

| 网 | 批 | 违规数 | 类型 |
|---|---|---|---|
| /B06_S08_CONV2/C2_MX1_9 | 18 | 3 | Board Outline to Track |
| /B06_S08_CONV2/C2_SP_LAST | 3 | 1 | Board Outline to Via |
| /B06_S08_CONV2/C2_T1_4 | 15a | 1 | Board Outline to Via |
| /B06_S08_CONV2/C2_T1_6 | 11 | 1 | Board Outline to Via |
| /B06_S08_CONV2/C2_WA_C0 | 7 | 1 | Board Outline to Via |
| C2_ACC17 | 7 | 1 | Board Outline to Via |

### 残余信号未连接（7 点 / 3 个计划外网，均零铜，真实未连接，非 Teardrop 假象）
| 网 | 点数 | 焊盘 |
|---|---|---|
| /B06_S08_CONV2/C2_SP_TC0 | 3 | U8014_10, U8013_15, U8014_7 |
| /B06_S08_CONV2/C2_W_ADDR4 | 2 | U8041_4, U8125_3 |
| /B06_S08_CONV2/C2_W_ADDR5 | 2 | U8041_1, U8125_6 |

这 3 个网不在 21 批计划的 185 网中，留待用户/其他清理流程处理。

## 固定对象核对（before vs after 语义哈希）
| 对象 | before | after | 结果 |
|---|---|---|---|
| components | 111 / f9da2ea7f7818d9c | 111 / f9da2ea7f7818d9c | MATCH |
| outline (含 layer11 板框) | 3 / 785f2eecddfcdf2c | 3 / 785f2eecddfcdf2c | MATCH |
| silk | 333 / 6a1937cd1e60083f | 333 / 6a1937cd1e60083f | MATCH |
| rules | 10 / 4d48420623a64bc0 | 10 / 4d48420623a64bc0 | MATCH |
| copperLayers | 6 | 6 | MATCH |

J / 板框 layer11 / LED / Q / R / RP 等固定对象均未被改动。

## saved 状态
- 每成功批次后 `pcb save` 返回 `ok:true`、`result.saved:true`；终检前最后一次 save 为 chunk21；第15批失败未 save（按铁律），rip-up 后的检查点 save `saved:true`。
- 目标文档 uuid 在每次写操作前后均由 CLI 以 `--doc` 实时核对（health 上下文为 PCB88 / 8f37d401e8303546）。

## 证据路径
- 基线：`tools/routing_batch/applied/B06-5_CONV2/_before.json`、`_before_drc.json`、`chunk_logs/baseline_stats.json`
- 终检：`_after_chunks.json`、`_final_chunks_drc.json`、`chunk_logs/final_stats.json`、`chunk_logs/final_reload.txt`、`chunk_logs/final_health2.txt`
- 逐批证据：`chunk_logs/chunk_<tag>_{selfcheck.log,dryrun.json,apply.json,save.json,status.json}`（tag 01..21、15a..15h）
- 进度：`chunk_logs/progress.jsonl`（含每4批里程碑及异常记录）
- 异常恢复：`chunk_logs/chunk_15_apply.json`、`chunk15_fresh_dump.json`、`chunk15_after_ripup_dump.json`、`ripup_chunk15_C2_T1_4.txt`、`force_recover_after_15.log`、`force_recover_final.log`
- 驱动脚本：`tools/routing_batch/run_chunks_b06_5.py`

未修改 config.inf。本代理未自行回退任何 Clearance 违规网，等主控决定。
