# B09-3_FC2 分批 plan-apply 报告

- 工程：74CNN-BRD（uuid `86c1d8c59be2462ebb49fab075a5c297`）
- 板：B09-3_FC2（PCB117，doc uuid `4236c1ccc276d795`）
- 计划：`tools/routing_batch/plans/B09-3_FC2/chunks/manifest.json`（27 批，整网不拆分，共 140 目标网；manifest 合计 3062 线段 + 383 过孔，逐批文件实际 140 网）
- 层映射（每批显式传入）：`0=1,1=2,2=15,3=16,4=17,5=18`；`--project-uuid` 显式传入；所有 EDA 命令带 `--window/--project`，写操作带 `--doc`
- 窗口：初始 W=`c37c10ab-4c11-4546-b905-55449bbe7923`；第 14 批失败后连接器掉线，普通 recover 后新 W=`98f57edf-0a51-45d2-9100-b2a6ecfcbc2d`；第 27 批失败后再次掉线，普通 recover 后新 W=`281c2965-187c-46b8-a91f-2d6cca53f24c`（最终 reload 成功，未用 force-recover）
- 证据目录：`tools/routing_batch/applied/B09-3_FC2/`（`chunk_logs/` 含逐批 selfcheck/dryrun/apply/save/health/driver 日志、`progress.jsonl`、诊断与恢复日志）

## 1. 逐批结果

每批流程：`check_plan2.py` selfcheck PASS → `plan-apply --dry-run` → 正式 apply（Bash timeout 1800000ms）→ `ok=true & reconciled=true & exit=0` 门禁 → `pcb save`（saved:true）→ health。同一时刻只有一个 apply 进程，严格按 manifest 顺序。

| 批次 | 网数 | 计划线/孔 | 结果（实际创建线/孔） |
|---|---:|---:|---|
| 01 | 1 | 70/9 | PASS（70/9） |
| 02 | 2 | 124/21 | PASS（124/20） |
| 03 | 2 | 120/18 | PASS（120/18） |
| 04 | 2 | 114/17 | PASS（114/17） |
| 05 | 2 | 107/16 | PASS（107/16） |
| 06 | 2 | 104/18 | PASS（104/18） |
| 07 | 2 | 108/9 | PASS（108/9） |
| 08 | 2 | 99/13 | PASS（99/13） |
| 09 | 2 | 95/13 | PASS（95/13） |
| 10 | 2 | 96/10 | PASS（96/10） |
| 11 | 2 | 93/12 | PASS（93/12） |
| 12 | 2 | 91/11 | PASS（91/11） |
| 13 | 3 | 128/17 | PASS（128/17） |
| 14 | 3 | 121/19 | 首次整体 apply FAIL：ok=false/reconciled=false，33 mismatches（via-missing + length），仅落 121 线/7 孔，未 save；连接器掉线。普通 recover 后 fresh dump 确认 3 网铜均为零（无需 rip-up）→ 拆 3 个单网计划重跑，40/7、41/6、40/6 全 PASS + saved |
| 15 | 3 | 115/10 | PASS（115/10） |
| 16 | 3 | 109/12 | PASS（109/12） |
| 17 | 4 | 131/18 | PASS（131/18） |
| 18 | 4 | 123/19 | PASS（123/19） |
| 19 | 4 | 121/15 | PASS（121/15） |
| 20 | 4 | 116/13 | PASS（116/13） |
| 21 | 5 | 129/17 | PASS（129/17） |
| 22 | 6 | 130/20 | PASS（130/20） |
| 23 | 7 | 131/13 | PASS（131/13） |
| 24 | 8 | 126/14 | PASS（126/14） |
| 25 | 12 | 124/22 | PASS（124/22） |
| 26 | 23 | 141/7 | PASS（141/7） |
| 27 | 28 | 96/0 | 首次整体 apply FAIL：ok=false/reconciled=false，28 length mismatches，仅落 73 线/0 孔，未 save；连接器掉线。普通 recover 后 fresh dump 见 3 网部分铜（$4N102 5/0、$2N2453 5/0、$2N2383 2/0，均为计划内层/外层子集），plan-apply 按网整网替换故无需单独 rip-up → 拆 28 个单网计划顺序重跑，全部 PASS + saved（其中 2 网铜已完整，0 新建线；其余 1~5 线/网） |

合计：27 批全部完成，140/140 目标网均由 plan-apply 确认 `ok=true/reconciled=true`（chunk 14、27 经单网拆分重跑）。25 批一次通过，2 批拆分后完成。无 autoroute / route-short / GUI 自动布线，无其他板被改动，config.inf 未修改。

## 2. 前后对比（DRC）

权威快照：应用前 `_before.json` / `_before_drc.json`，全部完成后 `pcb save → doc reload → _after_chunks.json` / `_final_chunks_drc.json`。

| 指标 | 前 | 后 |
|---|---:|---:|
| DRC 总违规 | 700 | 743 |
| Connection Error | 700 | 738 |
| 信号未连接数（排除 GND/+5V/+VLED） | 571（218 网） | 609（158 网） |
| 电源违规（GND/+5V/+VLED） | 129 | 129（未变） |
| Clearance Error | 0 | 5 |

### 关键发现：板仅 2 铜层，计划按 6 层生成

- `_before.json` 与 `_after_chunks.json` 的 `copperLayers` 均为 **2**；而离线计划 `route_targeted.py` 按 6 层（索引 0..5）生成（见 `plans/B09-3_FC2/report.md`）。
- 指定层映射后，索引 0（→层 1）计划 876 段全部持久化（板上层 1 = 876 段）；索引 1（→层 2）计划 933 段持久化（板上层 2 = 941 段，含合并差异）。
- 索引 2/3/4/5（→层 15/16/17/18）合计 **1253 段内层线**无法在该板存在，reload 后回读中全部缺失；140 个目标网中 80 个含内层线段，且这 80 网恰为最终仍有 Connection Error 的全部目标网（100% 相关）。无内层线段的 60 个目标网 DRC 连接错误已归零。
- 实时铜回读：目标网 383 个计划过孔持久化 382 个；线段 3062 计划中仅 1809 个外层段落地（另 8 段来自其他来源/合并）。
- 结论：**并非 apply 进程失败**，所有 plan-apply 均通过逐网几何/长度核验；残留问题源于计划与板层数的先天不匹配，需主控决策（改板为 6 层，或按 2 层重新生成计划），本代理不自行回退或改板。

### 目标网归零情况

- 140 个目标网在最终 dump 中均有铜；其中 **60 网 Connection Error 已归零**，**80 网仍有错误**（均含被丢弃的内层线段）。
- 非目标清单的 78 个离线布线失败网（`report.md` 中 unreachable/budget）保留原状，贡献 193 条信号未连接；另有 `FC_SHIFT_EN`(10)、`CLK`(6) 等。

### Clearance（全部 5 条 message，均为板框近似类）

所有 5 条 `rule=Clearance Error`、`objType=Board Outline to Track/Via`、`ruleName=copperThickness1oz`；板框为 AABB 近似（connector 报告 outline format unexpected-start:R），edge 距离均近似，非网间间距、非同网过孔重叠：

1. `err3` Board Outline to Track `/B09_S09_FC2/FC_B_LAT7`，Bottom Layer，x=2580 y=-6.67：`e1 to (/B09_S09_FC2/FC_B_LAT7): e2516 distance is 0.212mm, should be >= 0.3mm`
2. `err4` Board Outline to Via `/B09_S09_FC2/FC_B_LAT7`，Top Layer，x=2580 y=-0.67：`e1 to (/B09_S09_FC2/FC_B_LAT7): e330 distance is 0.034mm, should be >= 0.3mm`
3. `err0` Board Outline to Track `LEDPWR_A`，Bottom Layer，x=3780 y=-3220.85：`e1 to (LEDPWR_A): e2900 distance is 0.254mm, should be >= 0.3mm`
4. `err1` Board Outline to Track `LEDPWR_A`，Bottom Layer，x=3625 y=-3220.85：`e1 to (LEDPWR_A): e2901 distance is 0.254mm, should be >= 0.3mm`
5. `err2` Board Outline to Track `LEDPWR_A`，Bottom Layer，x=3780 y=-3220.85：`e1 to (LEDPWR_A): e2899 distance is 0.254mm, should be >= 0.3mm`

涉及违规网：`/B09_S09_FC2/FC_B_LAT7`、`LEDPWR_A`。无网间 Clearance、无同网过孔重叠。按铁律 6，本代理不自行回退，留待主控决定。

### 残余 Teardrop/Via 特例说明

最终 DRC 中 Via/Teardrop 对象 Connection Error 共 323 条、涉及 80 网（即上述含内层线段的网）。其表现是过孔/泪滴自身被判为"disconnected from other objects of the same network"，同网焊盘与外层铜已按计划落地；内层缺失导致这些过渡对象失去对端。焊盘连通性依计划线端点与焊盘坐标逐一核对：所有目标网焊盘均在 80 mil 内有计划端点，但内层过渡无法在 2 层板上实现。此项与前节同源，不单独回退。

## 3. 固定对象核对（before vs after，SHA256 前 16 位）

| 对象 | before | after | 结果 |
|---|---|---|---|
| components（107 件） | `e1bc5f850c2b3c80` | `e1bc5f850c2b3c80` | MATCH |
| outline（AABB 近似） | `785f2eecddfcdf2c` | `785f2eecddfcdf2c` | MATCH |
| silk | `bb4b0b512ed1b263` | `bb4b0b512ed1b263` | MATCH |
| rules | `4d48420623a64bc0` | `4d48420623a64bc0` | MATCH |
| copperLayers（2 层） | `d4735e3a265e16ee` | `d4735e3a265e16ee` | MATCH |

J / 板框 layer11 / LED / Q / R / RP 等固定对象均未改动。

## 4. 保存与恢复

- 每批 gate 通过后均 `pcb save` 得到 `saved:true`；最终再次 `pcb save`（`_final_save.log`，saved:true）→ `doc reload`（`_final_reload.log`，✓ saved→closed→reopened）→ fresh dump/DRC。
- 失败批次（14、27）未 save；两次均普通 recover（`tools/routing_batch/recover_and_open.py` 受 GBK 解码异常影响改手动执行 `tools/eda_recover.py --recover` + `project open` + `doc open`），未使用 force-recover。
- health 最终确认窗口 `281c2965-187c-46b8-a91f-2d6cca53f24c` 文档 `4236c1ccc276d795` 在线。

## 5. 证据路径

- 计划：`tools/routing_batch/plans/B09-3_FC2/chunks/manifest.json`、`chunk_01.json`…`chunk_27.json`
- 报告目录：`tools/routing_batch/applied/B09-3_FC2/`
- 快照：`_before.json`、`_before_drc.json`、`_after_chunks.json`、`_final_chunks_drc.json`
- 日志：`chunk_logs/progress.jsonl`、`chunk_logs/_driver_01_04.log`…`_driver_23_27.log`、`chunk_logs/chunk_*_{selfcheck,dryrun,apply,save,health,driver}.log`、`chunk_logs/_recover1.log`、`_recover2.log`、`_diag_chunk14_fail.json`、`_diag_chunk27_fail.json`
- 拆分计划：`chunk_logs/chunk_14_split_[1-3].json`、`chunk_logs/chunk_27_split_01.json`…`chunk_27_split_28.json`
- 汇总：`chunk_logs/_before_drc_summary.json`、`chunk_logs/_after_drc_summary.json`

## 6. 留待主控/用户

1. **板层数问题**：2 层板无法承载 6 层计划中的 1253 条内层线，导致 80 目标网仍报连接错误；需决定改板层级或按 2 层重生成计划后重跑（本代理未自行处理）。
2. **Clearance 5 条**：仅板框近似类，网 `/B09_S09_FC2/FC_B_LAT7`、`LEDPWR_A`，不自行回退。
3. **78 个离线失败网**未布线（unreachable/budget），维持原状。
