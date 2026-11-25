# B06-4_CONV2 分批布线应用报告

- 板名：B06-4_CONV2（PCB28）
- 板 uuid：`8b2be0a7c5d0d05d`
- 工程：74CNN-BRD / `86c1d8c59be2462ebb49fab075a5c297`
- 计划：`tools/routing_batch/plans/B06-4_CONV2/chunks/manifest.json`（21 批，131 个目标网，整网不拆分）
- 最终 EDA 窗口：`f207b44c-76a8-42e8-8607-a03725995795`（期间因连接器断连/18s 超时经 force-recover 更换；早期批次使用 `b5fe1b22-...` → `fb463648-...` → `838204ef-...`）
- 驱动脚本：`tools/routing_batch/run_chunks_b06_4.py`（严格串行、单例、每批 selfcheck → dry-run → apply → save → health；apply 超时 1800 s）

## 备份与基线
- `_before.json`：`pcb dump --include-copper`，108 器件、copper lines=0 / vias=0（基线全板无铜）；板框为 bbox 近似。
- `_before_drc.json`：`pcb drc --json --timeout 120`，总违规 624，全部 Connection Error；**信号未连接 441**、电源未连接 183、Clearance 0。

## 逐批结果（27 条执行记录：21 原批 + 第15批 6 个子批）
| 批次 | 网数 | selfcheck | dry-run | apply ok/reconciled | 创建 lines+vias | save | 备注 |
|---|---|---|---|---|---|---|---|
| 01 | 2 | PASS | ok | True/True | 132+9 | saved=true |  |
| 02 | 2 | PASS | ok | True/True | 105+5 | saved=true |  |
| 03 | 3 | PASS | ok | True/True | 135+13 | saved=true |  |
| 04 | 3 | PASS | ok | True/True | 120+18 | saved=true |  |
| 05 | 3 | PASS | ok | True/True | 116+16 | saved=true |  |
| 06 | 3 | PASS | ok | True/True | 114+11 | saved=true |  |
| 07 | 3 | PASS | ok | True/True | 106+10 | saved=true |  |
| 08 | 4 | PASS | ok | True/True | 127+11 | saved=true |  |
| 09 | 4 | PASS | ok | True/True | 121+13 | saved=true |  |
| 10 | 4 | PASS | ok | True/True | 108+17 | saved=true |  |
| 11 | 5 | PASS | ok | True/True | 130+20 | saved=true |  |
| 12 | 5 | PASS | ok | True/True | 126+17 | saved=true |  |
| 13 | 5 | PASS | ok | True/True | 125+13 | saved=true |  |
| 14 | 5 | PASS | ok | True/True | 115+14 | saved=true |  |
| 15 | 6 | PASS | ok | False/False | 124+8 | 未 save | 非超时失败，按主控指示拆 15a-f 重跑；未 save |
| 15a | 1 | PASS | ok | True/True | 21+3 | saved=true | 按网1批重跑 |
| 15b | 1 | PASS | ok | True/True | 20+4 | saved=true | 按网1批重跑 |
| 15c | 1 | PASS | ok | True/True | 22+2 | saved=true | 按网1批重跑 |
| 15d | 1 | PASS | ok | True/True | 21+2 | saved=true | 按网1批重跑 |
| 15e | 1 | PASS | ok | True/True | 20+3 | saved=true | 按网1批重跑 |
| 15f | 1 | PASS | ok | True/True | 20+3 | saved=true | 按网1批重跑 |
| 16 | 7 | PASS | ok | True/True | 130+12 | saved=true |  |
| 17 | 9 | PASS | ok | True/True | 136+13 | saved=true |  |
| 18 | 12 | PASS | ok | True/True | 127+18 | saved=true |  |
| 19 | 16 | PASS | ok | True/True | 127+21 | saved=true |  |
| 20 | 20 | PASS | ok | True/True | 121+29 | saved=true |  |
| 21 | 10 | PASS | ok | True/True | 42+10 | saved=true |  |

- 成功批次 26 条（01-14、15a-f、16-21），全部 `ok:true`、`reconciled:true`、`otherNetsIntact:true`、`saved:true`、health ok。
- 唯一失败批：15（非超时，`ok:false/reconciled:false`，34 项 mismatches：17 via-missing + 17 length；预期创建 124 lines+17 vias，实际 124+8）。**未 save**。
- 第15批失败后 fresh dump 证实 6 网残留铜已自然回滚为零（lines=0/vias=0），无需 rip-up；同时确认 01-14 的 51 网铜仍在、components/outline/silk 三哈希 MATCH，之后才继续拆批。
- 15a-f 按每网 1 批重跑全部成功；131 个目标网全部应用归零，无重复、无并发。

## 终检（reload → dump → DRC）
- `doc reload` 首次因 18s 连接器超时失败，经授权 `python -I tools/eda_recover.py --force-recover --doc 8b2be0a7c5d0d05d` 恢复后重开文档成功。
- `_after_chunks.json`：108 器件、copper lines=2502、vias=307。
- `_final_chunks_drc.json`：总违规 281（Connection Error 280 + Clearance Error 1）。

| 指标 | 前 | 后 |
|---|---|---|
| 信号网未连接点（排除 GND/+5V/+VLED，仅 Connection Error） | 441 | 97 |
| 电源网未连接点 | 183 | 183 |
| Clearance Error | 0 | 1 |
| 目标网未归零数 | 131/131 | 0/131 |

- 残余 97 个信号点分布在 40 个**计划外**网，均为 TH Pad/SMD Pad 的真实未连接点，属规划阶段未解出的网，按约定留待用户/其他清理流程处理。
- 独立离线复核 `verify_applied.py`：固定对象 components 108→108、outline 3→3、silk 324→324 哈希均 MATCH；其 `RESULT: FAIL` 仅因不加规则过滤把 1 项 Clearance Error 计入 C2_ADD_SEL1（显示 98 vs 本文精确 97）。

## Clearance 与连通特例（铁律 7：只报告，不回退）
- 唯一 Clearance 违规：`Board Outline to Via`，网 `/B06_S08_CONV2/C2_ADD_SEL1`，坐标 (4, -2523.35) mil，距离 0.203 mm < 0.300 mm。板框为 AABB 近似（连接器 `unexpected-start:R`），属几何近似导致的违规。
- 该网焊盘连通性独立证明：`pcb net-path --from J20504.14 --to U8136.14 --net /B06_S08_CONV2/C2_ADD_SEL1 --json` → `connected:true`，路径 10 个图元、1 个过孔、740.0 mil，层序 1→15（`_netpath_add_sel1.json`）。Clearance 违规留给用户处理，本代理未回退。
- 无其它 Clearance 违规；固定对象 J / 板框(layer 11) / LED/Q/R/RP 前后哈希完全一致，零改动；`config.inf` 未修改。

## 残余信号未连接网清单（计划外，留待用户）
| 网 | 残余信号未连接点 | 说明 |
|---|---|---|
| RESET_N | 6 | 计划外网，留待用户 |
| /B06_S08_CONV2/C2_SP_LAST | 5 | 计划外网，留待用户 |
| /B06_S08_CONV2/C2_ICKY | 4 | 计划外网，留待用户 |
| /B06_S08_CONV2/C2_ICX | 4 | 计划外网，留待用户 |
| /B06_S08_CONV2/C2_IC_LAST | 4 | 计划外网，留待用户 |
| /B06_S08_CONV2/C2_IC1 | 3 | 计划外网，留待用户 |
| /B06_S08_CONV2/C2_KY_EN | 3 | 计划外网，留待用户 |
| /B06_S08_CONV2/C2_OC_EN | 3 | 计划外网，留待用户 |
| C2_REQ_START | 3 | 计划外网，留待用户 |
| $2N2685 | 2 | 计划外网，留待用户 |
| $2N2688 | 2 | 计划外网，留待用户 |
| $2N2691 | 2 | 计划外网，留待用户 |
| $2N2697 | 2 | 计划外网，留待用户 |
| $2N2700 | 2 | 计划外网，留待用户 |
| $2N2704 | 2 | 计划外网，留待用户 |
| $2N2743 | 2 | 计划外网，留待用户 |
| $2N2759 | 2 | 计划外网，留待用户 |
| $2N2761 | 2 | 计划外网，留待用户 |
| $2N2764 | 2 | 计划外网，留待用户 |
| $2N2773 | 2 | 计划外网，留待用户 |
| $2N2775 | 2 | 计划外网，留待用户 |
| $2N2778 | 2 | 计划外网，留待用户 |
| $2N2785 | 2 | 计划外网，留待用户 |
| $2N2789 | 2 | 计划外网，留待用户 |
| $2N2792 | 2 | 计划外网，留待用户 |
| $2N2794 | 2 | 计划外网，留待用户 |
| $2N2796 | 2 | 计划外网，留待用户 |
| $2N2803 | 2 | 计划外网，留待用户 |
| $2N2817 | 2 | 计划外网，留待用户 |
| /B06_S08_CONV2/C2_A_LOAD | 2 | 计划外网，留待用户 |
| /B06_S08_CONV2/C2_KY_PE_N | 2 | 计划外网，留待用户 |
| /B06_S08_CONV2/C2_LOOP_CLR_N | 2 | 计划外网，留待用户 |
| /B06_S08_CONV2/C2_MC2_0 | 2 | 计划外网，留待用户 |
| /B06_S08_CONV2/C2_MC2_1 | 2 | 计划外网，留待用户 |
| /B06_S08_CONV2/C2_MC2_2 | 2 | 计划外网，留待用户 |
| /B06_S08_CONV2/C2_MC2_4 | 2 | 计划外网，留待用户 |
| /B06_S08_CONV2/C2_MC2_5 | 2 | 计划外网，留待用户 |
| /B06_S08_CONV2/C2_MC2_6 | 2 | 计划外网，留待用户 |
| /B06_S08_CONV2/C2_MEM_STAT_ACK | 2 | 计划外网，留待用户 |
| /B06_S08_CONV2/C2_MEM_STAT_BUSY | 2 | 计划外网，留待用户 |

## 异常记录
1. 原窗口 `b5fe1b22-...` 在打开目标板时 18s 超时并断连（`windows=[]`），普通 recover 失败；授权 force-recover 后以新窗口打开工程与板。
2. 第15批 reconcile 失败（见上）；按主控决策拆 15a-f 成功。
3. chunk15 后与终检 reload 两次连接器降级/断连，均按授权 force-recover 处理；终检在新窗口只读完成。
4. 全程未使用 autoroute/route-short/GUI 自动布线，未并发 plan-apply，未修改 config.inf。

## 证据路径（相对 `tools/routing_batch/applied/B06-4_CONV2/`）
`_before.json`, `_before_drc.json`, `chunk_logs/progress.jsonl`, `chunk_logs/chunk_*_status.json`, `chunk_logs/chunk_*_selfcheck.log`, `chunk_logs/chunk_*_dryrun.json`, `chunk_logs/chunk_*_apply.json`, `chunk_logs/chunk_*_save.json`, `chunk_logs/_chunk15_memory_dump.json`, `chunk_logs/baseline_stats.json`, `chunk_logs/final_stats.json`, `chunk_logs/_reload.txt`, `_after_chunks.json`, `_final_chunks_drc.json`, `_netpath_add_sel1.json`。
