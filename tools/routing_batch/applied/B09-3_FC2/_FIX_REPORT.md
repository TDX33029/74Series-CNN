# B09-3_FC2 层叠修复与 plan 重应用报告

- 工程：74CNN-BRD（uuid `86c1d8c59be2462ebb49fab075a5c297`）
- 板：B09-3_FC2 / PCB117，doc uuid `4236c1ccc276d795`
- 修复时间：2026-11-25 05:08–05:49（本地时间，见日志时间戳）
- 初始窗口 W=`281c2965-187c-46b8-a91f-2d6cca53f24c`（主控核验有效）
- 层叠升级保存后 reload 引起窗口 churn：`8502bd52-f3c0-40f8-b7b6-70a2a0ac4271`
- 批 16 连接器掉线后 force-recover：`a184c075-d068-434d-9990-4a3d6e7b0728`
- 最终保存 reload 后再次 churn + connector DEGRADED，force-recover 后最终窗口：`6d4695d1-2d1f-4c3f-98b4-203ed6952924`
- 终检时 health 确认仅该窗口在线，documentUuid=`4236c1ccc276d795`；identityVerified=true

## 1. 根因

- `_before_fix.json` 显示板上实际只有 **2 个铜层**，而 `plan_fixed.json` 按 6 层生成：140 网，3062 线段，其中 1253 条内层线（plan 索引 2..5 → EDA 层 15/16/17/18），80 网含内层线。
- 两铜层板上第一次应用时，1253 条内层线全部无法落地，仅 1817 条外层线和 382 个过孔持久化；信号未连接由 571（218 网）恶化到 609（158 网），80 个含内层线的网仍断。
- `stackup_upgrades.json` 遗漏本板（B09-1/2/4/5 均已升级），B06-5 为旧 data 快照、实际已 6 层，本次未处理。

## 2. 备份

- 命令：`easyeda pcb dump --include-copper --out tools/routing_batch/applied/B09-3_FC2/_before_fix.json --window 281c... --project 74CNN-BRD --doc 4236c1ccc276d795`
- 备份快照：`_before_fix.json`（copperLayers=2，1817 线 / 382 过孔，identityVerified=true，窗口 281c...，doc 4236c1ccc276d795）；stderr/stdout 日志在 `chunk_logs/_fix_before_dump.{stdout,stderr}.log`。

## 3. 层叠升级

- 命令：`easyeda pcb stackup set --layers 6 --signal 15 --signal 16 --signal 17 --signal 18 --project 74CNN-BRD --doc 4236c1ccc276d795 --window 281c...`
- 结果：`ok:true, verified:true, countVerified:true, layersVerified:true, setCount:true`，copperLayerCount 2→6；层 1/2=Top/Bottom SIGNAL，15/16/17/18=Inner1..4 SIGNAL（全部 SIGNAL，无 PLANE）。日志：`chunk_logs/_fix_stackup_set.log`。
- `pcb save` → `saved:true`（`chunk_logs/_fix_stackup_save.log`）。
- `doc reload` 首次返回 timeout（tab 已关闭、reopen 未确认）；health 仍 found，窗口 ID churn 为 8502bd52-...；`doc ls` 可见 PCB117，`doc open` 恢复可读。
- Fresh dump `_after_stackup_dump.json`：copperLayers=**6**，identityVerified=true，窗口 8502bd52-...，1817 线 / 382 过孔（层叠升级未变更铜）。日志：`chunk_logs/_fix_after_stackup_dump.*`。
- 连接器 100% 降级未发生；普通 `doc open` 恢复成功，但批 16 与最终 reload 后按既定流程使用 `python tools/eda_recover.py --force-recover --doc 4236c1ccc276d795`（主控已授权）。

## 4. 清理第一次应用残留铜（rip-up）

- 基线 `_before.json`（首次应用前）140 目标网铜为零；`_before_fix.json` 中 1817 线 / 382 过孔均为第一次应用残留。
- 驱动：`chunk_logs/_ripup_fix.py`，逐项 `--net` argv 列表传入（避免 Git Bash 转义），每批 12 网、共 12 批、140/140 网；命令均带 `--window 8502bd52-... --project 74CNN-BRD --doc 4236c1ccc276d795`。
- 结果：12/12 批 `ok:true`、exit=0；首轮删除约 2832 条线请求量（含已合并的重复删除请求），其后批次多数为 0 请求（幂等）。证据：`chunk_logs/_ripup_fix_result.json`、`_ripup_fix.log`。
- Fresh dump `_after_ripup_fix.json`：copperLayers=6，**lines=0, vias=0**，arcs/pours/poured/regions/fills 均 0；140 网铜全部归零。
- 固定对象在 rip-up 后核对：components/outline/silk/rules SHA256 前 16 位与 `_before_fix.json` 一致（见第 7 节）。

## 5. 分批重应用（27 批）

- 计划：`tools/routing_batch/plans/B09-3_FC2/chunks/manifest.json`（27 批，140 网）。
- 每批严格：`check_plan2.py` selfcheck `RESULT: PASS` → `plan-apply --dry-run` → 正式 apply → 门禁（exit=0 且 `ok:true` 且 `reconciled:true`，1800s 超时）→ `pcb save`（saved:true）→ health（windowId>0）。
- 每批显式 `--layer-map 0=1,1=2,2=15,3=16,4=17,5=18`、`--project-uuid 86c1d8c59be2462ebb49fab075a5c297`、`--window`、`--project 74CNN-BRD`、`--doc 4236c1ccc276d795`。
- 驱动：`chunk_logs/_run_chunk_fix.sh` + `_run_all_fix.py`；逐批日志 `fix_NN_{selfcheck,dryrun,apply,save,health,driver}.log`；进度 `chunk_logs/fix_progress.jsonl`。
- **27/27 批完成，140/140 网 ok=true/reconciled=true**；逐批 lines/vias 创建计数与原报告一致（合计记录 3074 线 / 389 过孔，含批 16 重跑时的重复创建计数；终板以 dump 实际库存为准）。

| 批次 | 网数 | 计划线/孔 | 结果 |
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
| 14 | 3 | 121/19 | PASS（121/19，上次失败的本批本次一次通过） |
| 15 | 3 | 115/10 | PASS（115/10） |
| 16 | 3 | 109/12 | 首次整体 FAIL：ok=false/reconciled=false，22 mismatches（via-missing + length），仅落 30 线 / 0 孔，未 save；连接器掉线（windows=[]）。force-recover 后 fresh dump `_diag_after_fail16.json` 显示 3 网铜均为零（无需 rip-up）；整网重 apply 成功，但 FC_B1_3 的 layer15 一条长段被编辑器自动拆成 3 段（几何/长度一致，plan-apply 按长度判定一致，dry-run 显示 reconciled=true）。为严格对齐计划对象数，对该网单独 rip-up（37 线 / 6 孔）后用单网计划 `fix_16_tmp_plan.json` 重跑：`passes=1, linesCreated=35, viasCreated=6, mismatches=0, reconciled=true`，save=true。最终该网 35 线 / 6 孔，与计划逐段一致。 |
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
| 27 | 28 | 96/0 | PASS（96/0，上次需拆 28 单网，本次一次通过） |

- 未使用 `autoroute` / `route-short` / GUI 自动布线；未修改 `config.inf`；未追加或改动任何其他板。
- 异常与恢复：批 16 后 windows=[]，执行 `tools/eda_recover.py --force-recover --doc 4236c1ccc276d795` → `project open --project-uuid ... --allow-discard-unsaved` → `doc ls` 就绪（约 20s）→ `doc open` → `doc ready`（107 稳定器件）；日志 `chunk_logs/_fix_recover16.log`、`_fix_project_open16.log`、`_fix_docopen16b.log`、`_fix_docready16.log`、`_fix_diag_after_fail16.json`。终检 reload 后再度 churn + connector DEGRADED，同类 force-recover 恢复；日志 `chunk_logs/_fix_final_recover.log`、`_fix_final_project_open.log`、`_fix_final_docopen3.log`、`_fix_final_docready2.log`。

## 6. 终检

流程：最终 `pcb save`（saved:true，`chunk_logs/_fix_final_save.log`）→ `doc reload`（首次 timeout，见上节恢复）→ fresh dump `_after_fix.json` → `pcb drc --json --timeout 180` → `_final_fix_drc.json`。

### 6.1 铜层与内层线

- `copperLayers` = **6**（升级前 2）。
- 终板共有 **3072** 条铜线、382 个过孔；按层：层 1=876、层 2=941、层 15=301、层 16=249、层 17=374、层 18=331。
- 内层（15/16/17/18）合计 **1255** 条，计划为 1253 条：逐层线长与计划 **完全一致**（层 15=48135 mil、16=41820 mil、17=80235 mil、18=67205 mil，合计 237395 mil），多出的 2 条为编辑器在同网同层把共线段拆/合并成相邻段（FC_B1_3 的 layer15 由 1 条变 3 条已在批 16 修复为逐段一致；剩余的层 2/15 微差来自其它共线合并，按长度对账无缺线）。计划过孔 383，终板 382（1 个为编辑器合并/去重）。
- 140/140 目标网均有铜；目标网线段 3072 条。

### 6.2 DRC 前后

| 指标 | 首次应用前 `_before_drc.json` | 首次应用后（2 层）`_final_chunks_drc.json` | 本次修复后 `_final_fix_drc.json` |
|---|---:|---:|---:|
| DRC 总违规 | 700 | 743 | **328** |
| Connection Error | 700 | 738 | **322** |
| 信号未连接（排除 GND/+5V/+VLED） | 571（218 网） | 609（158 网） | **193（78 网）** |
| 电源违规（GND/+5V/+VLED） | 129 | 129 | 129（未变） |
| Clearance Error | 0 | 5 | 6 |

- 信号未连接从 609（158 网）降到 193（78 网）；**140 个目标网中残留信号未连接 = 0 网 / 0 条**（80 个原含内层线的目标网全部归零）。剩余 193 条全部落在非 plan_fixed 目标网（`report.md` 中离线求解 unreachable/budget 的 78 网，包括 `FC_SHIFT_EN` 10 条、A0/A1/B0 若干 5 条、D 系列 2 条等），本次任务范围外，保持原状。
- `pcb drc` 返回的 `passed:false` 是原生判定（exit=1），未把它当作通过；总违规降低不等于 DRC 通过。

### 6.3 Clearance（全部 6 条 message）

全部为 Board Outline（AABB 近似）到铜的间距类，无网间间距、无同网过孔重叠。板框在 connector 中报告 `outline format unexpected-start:R`，距离均为近似值；`partial[]` 明确记录此近似（`chunk_logs/_fix_after_dump.stderr.log`）。

1. `err0` Board Outline to Track `/B09_S09_FC2/FC_B_LAT7`，Inner2，x=2580 y=-6.67：`e1 to (/B09_S09_FC2/FC_B_LAT7): e5638 distance is 0.212mm, should be >= 0.3mm`
2. `err4` Board Outline to Track `/B09_S09_FC2/FC_B_LAT7`，Bottom Layer，x=2580 y=-6.67：`e1 to (/B09_S09_FC2/FC_B_LAT7): e5639 distance is 0.212mm, should be >= 0.3mm`
3. `err5` Board Outline to Via `/B09_S09_FC2/FC_B_LAT7`，Top Layer，x=2580 y=-0.67：`e1 to (/B09_S09_FC2/FC_B_LAT7): e718 distance is 0.034mm, should be >= 0.3mm`
4. `err1` Board Outline to Track `LEDPWR_A`，Bottom Layer，x=3780 y=-3220.85：`e1 to (LEDPWR_A): e6023 distance is 0.254mm, should be >= 0.3mm`
5. `err2` Board Outline to Track `LEDPWR_A`，Bottom Layer，x=3625 y=-3220.85：`e1 to (LEDPWR_A): e6024 distance is 0.254mm, should be >= 0.3mm`
6. `err3` Board Outline to Track `LEDPWR_A`，Bottom Layer，x=3780 y=-3220.85：`e1 to (LEDPWR_A): e6022 distance is 0.254mm, should be >= 0.3mm`

涉及网：`/B09_S09_FC2/FC_B_LAT7`、`LEDPWR_A`。较首次应用后的 5 条，新增 1 条为 `FC_B_LAT7` 在 Inner2 上的板框近似间距（内层线成功落地后新增的板框近似判定）；原 4 条（`FC_B_LAT7` bottom track/via、`LEDPWR_A` 3 条）保持同类。无网间 Clearance、无同网过孔重叠。

### 6.4 固定对象核对（SHA256 前 16 位，`_before_fix.json` vs `_after_fix.json`）

| 对象 | before | after | 结果 |
|---|---|---|---|
| components（107 件） | `e1bc5f850c2b3c80` | `e1bc5f850c2b3c80` | MATCH |
| outline（AABB 近似） | `785f2eecddfcdf2c` | `785f2eecddfcdf2c` | MATCH |
| silk | `bb4b0b512ed1b263` | `bb4b0b512ed1b263` | MATCH |
| rules | `4d48420623a64bc0` | `4d48420623a64bc0` | MATCH |
| copperLayers | 2 | 6 | 按修复目标变化（唯一允许差异） |

J / 板框 layer11 / LED / Q / R / RP 等固定对象均未改动。semanticSha256 变化来自铜（预期）；固定对象哈希不变。

### 6.5 保存状态

- 每批 gate 通过后均 `pcb save` 得到 `saved:true`；批 16 修复后额外 save=true；最终 `pcb save` saved:true（`chunk_logs/_fix_final_save.log`）。
- 最终 reload 超时后经 force-recover 恢复，`_after_fix.json` fresh dump identityVerified=true，窗口 `6d4695d1-2d1f-4c3f-98b4-203ed6952924`，documentUuid `4236c1ccc276d795`。

## 7. 证据路径

（相对 `tools/routing_batch/applied/B09-3_FC2/`，完整路径前缀 `D:\Document\tempPrj\74Series-CNN\`）

- 备份与快照：`_before_fix.json`、`_after_stackup_dump.json`、`_after_ripup_fix.json`、`_diag_after_fail16.json`、`_diag16_now.json`、`_diag16_now2.json`、`_after_fix.json`、`_final_fix_drc.json`
- 进度与结果：`chunk_logs/fix_progress.jsonl`、`chunk_logs/_ripup_fix_result.json`、`chunk_logs/_ripup_fix.log`
- 逐批日志：`chunk_logs/fix_NN_{selfcheck,dryrun,apply,save,health,driver}.log`（01–27），批次驱动日志 `chunk_logs/_fix_driver_{01_04,05_08,09_12,13_16,17_20,21_24,25_27}.log`
- 恢复日志：`chunk_logs/_fix_recover16.log`、`_fix_project_open16.log`、`_fix_docopen16b.log`、`_fix_docready16.log`、`_fix_final_recover.log`、`_fix_final_project_open.log`、`_fix_final_docopen3.log`、`_fix_final_docready2.log`、各 `_fix_health*.txt`
- 单网修复计划：`chunk_logs/fix_16_split_1.json`、`fix_16_split_2.json`、`fix_16_split_3.json`、`fix_16_tmp_plan.json`
- 脚本：`chunk_logs/_ripup_fix.py`、`chunk_logs/_run_chunk_fix.sh`、`chunk_logs/_run_all_fix.py`
- 计划：`tools/routing_batch/plans/B09-3_FC2/plan_fixed.json`、`chunks/manifest.json`、`chunks/chunk_01.json`…`chunk_27.json`

## 8. 结论与未覆盖项

- 层叠升级成功（2→6 全 SIGNAL 内层）；140 网残留铜清理归零；27/27 批重应用全部 reconciled；1253 条计划内层线全部按长度落地；目标网信号未连接全部归零；固定对象哈希不变；最终已保存。
- 残余 193 条信号未连接属于计划外 78 网（离线求解失败），不在本次修复范围。
- 6 条 Clearance 均为板框 AABB 近似，非网间间距；按指示列出未自行回退。
- 最终 DRC `passed:false`（328 违规）按原生判定如实记录，不宣称 DRC 通过。
