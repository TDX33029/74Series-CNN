# 7 块板连接器返工 —— 无人值守执行交接手册

**版本**：2026-12-03 04:35 CST 初稿；04:45 CST 按现场核对修订；04:56 CST 增补 FAQ/路径/电源口径，并加入 B09A-12 phase C 已 apply 后 DRC 7 的实测（加入 phase C 风险、B09A-12 已 rip/已 apply 后 re-rip、route 环境变量、SEAM 旧审计警示）；**05:10 CST 按仿真虚拟验证报告 `REWORK_VIRTUAL_VERIFY_VERDICT_20261203.md` 更新：16/16 PASS、DUT 不含连接器、仿真基线 vs 当前 EDA 差异、B10A 22 处改名**  
**适用对象**：未参与原理图绘制、未参与联合仿真的执行对话/执行代理  
**范围**：B05A-1、B07A-1、B08A-1、B09A-12、B10A-1、B10A-2、B10A-3，共 7 块板。B06 缺板问题不在本任务内，见 `B06_MISSING_BOARD_ISSUE_20261203.md`。  
**配套机器清单**：`Simulation3/verification_20261201/REWORK_MANIFEST_7BOARDS_20261203.json`（下文简称 **MANIFEST**）。

> 本手册不启动任何 EDA 操作。执行前先读 `AGENTS.md` 和 `DISPATCH_REWORK_FINAL_20261203.md`；若与本手册冲突，以 `AGENTS.md` + `DISPATCH` 为准，并停下来报告，不要自行改口径。
>
> **铁律**：严禁 `autoroute` / 自动布线 / `pcb beautify` 掩盖；AI 只布信号线，电源铺铜不在本任务。所有写入必须单写者、套 `edalock`。

---

## 0. 先看这一页：当前现场不是零起点

截至 **2026-12-03 04:35**，项目里已经有另一条执行链路做了不少事。**不要从头重做**，否则会把已通过的焊盘重合、已导入的网标又改回去。

| 板 | 连接器搬位 | 原理图网标 | PCB 导入 | 剩余 |
|---|---|---|---|---|
| B05A-1 | 已执行，摘要 `ok:true`、60/60、worst 0.0（04:12） | 无改动 | 无需导入 | rip-up + 重布 51 网 + DRC |
| B07A-1 | 已执行，60/60（04:12） | 无改动 | 无需导入 | rip-up + 重布 51 网 + DRC |
| B08A-1 | 已执行，60/60（04:13） | 无改动 | 无需导入 | rip-up + 重布 99 网 + DRC |
| B09A-12 | 已执行，J2→L2@3052.762，60/60（04:13） | 无改动 | 无需导入 | phase C 04:55 曾 apply 3 网（43 lines/11 vias），随即又 rip 掉（同一 43/11），当前 target 3 网 0 铜；apply 时实测 **Clearance 7**，re-rip 后未重测。必须按本手册 `--no-rip` 重布 3 网 + DRC=0 |
| B10A-1 | 已执行，J3/J4→L1/L2，60/60（04:11） | J4.50/51 已改（04:20） | 已导入（04:32，`verified:true`） | rip-up + 重布 52 网 + DRC |
| B10A-2 | 不动 | J3.50~58 + J2.50/51 已改（04:28） | 已导入（04:33，`verified:true`） | 只重布 9 个唯一网 + DRC |
| B10A-3 | 不动 | J1.50~58 已改（04:30） | 已导入（04:34，`verified:true`） | 只重布 9 个唯一网 + DRC |

证据文件：

- 5 块端板：`.work_b05r_route_20261202/out/<outname>/rework_move_summary.json`，以及同目录 `rework_save.txt`、`rework_reload.txt`、`rework_dump_after.json`。`<outname>` 分别是 `B05A-1_POOL1_PCB`、`B07A-1_POOL2_PCB`、`B08A-1_FC1_PCB`、`B09A-12_FC2_PCB`、`B10A-1_ARGMAX_PCB`。
- B10A-1：`rework/B10A-1_pins_after.json`、`rework/B10A-1_import.txt`、`rework/B10A-1_after_import.json`。
- B10A-2：`rework/B10A-2fix_pins_after.json`、`rework/B10A-2_import.txt`、`rework/B10A-2_after_import.json`。
- B10A-3：`rework/B10A-3_pins_after.json`、`rework/B10A-3_import.txt`。
- B09A-12 phase C：`c_rip_0.json`（04:36，3 网，31 lines/4 vias，`ok:true`）；`c_apply_summary.json`（04:55:01，3 网/43 lines/11 vias，**DRC Clearance 7**，tracks 1142/vias 211）；`c_rip_0.json`（04:55:25，又 rip 同一 3 网 43 lines/11 vias）；`c_dump.json`（04:55:32，current tracks 1099/vias 200，target 3 网 0 铜，其他网铜仍在）。`c_plan_norm.json` 与 `c_seed.json` 对比有 8 个非目标网被改/清空（FC_IMAGE_LAST、FC_NEURON2、FC_RQ_SAT7 被清成 0 线，另 5 个线数变化），是 `--rip-max 6` 的污染；`c_plan_delta.json` 不能直接 apply。
- 虚拟验证：`Simulation3/verification_20261201/REWORK_VIRTUAL_VERIFY_VERDICT_20261203.md`（总判定）、`rework_verify/REWORK_BASELINE_20261203.json`（搬位前基线）、`REWORK_TARGET_GEOMETRY_20261203.json`、`REWORK_TARGET_SEAM_AUDIT_20261203.json`、`REWORK_NETLIST_DIFF_20261203.json`、`REWORK_TARGET_SIM_20261203.log`、`DUT_BEFORE_patch2.v`、`DUT_AFTER_virtual.v`。**基线/目标几何是虚拟的，不是当前 EDA 现场。**

**但上述“已执行”不等于“已验收”**：

- `step1` 的 60/60 是它自己脚本的复核，执行代理仍必须用 `pcb list --include-bbox --include-pads` 独立重算焊盘交集。
- B10A 的 `import` 返回了 `verified:true`，但同时带 `staleRisk`；**没有 `pcb save → doc reload → 再读` 之前，不能把导入结果当成已落地**。
- 虚拟验证已结束：05:05 日志出现 `ALL 16 VECTORS: PASS`（三段 8/8、4/4、4/4，Errors 0）；报告 `REWORK_VIRTUAL_VERIFY_VERDICT_20261203.md` 判虚拟目标 PASS。**但 16 向量不能检验连接器接缝**，见 §9/Q43；不要把虚拟 PASS 当实物验收。

**当前还有进程在动**：04:32~04:34 有进程做过 B10A-1/2/3 导入；04:53 左右 `run_16vec_sim.ps1` 仍在跑虚拟返工仿真；同一时段 `rework/phase_c_prep.py` 已对 B09A-12 做 rip（04:36），`phase_c_route.py` 已在 04:53 跑完离线 route，并写出 `c_plan_norm.json`；04:55 它还把 `c_plan_delta` apply 了（DRC **Clearance 7**），随后又 re-rip 掉同一 3 网，当前 target 3 网 0 铜、内存态未保存。**phase C 的 plan 已被 `--rip-max 6` 污染（8 个非目标网被改/清空，见 Q38），不能 apply `c_plan_delta.json`。** 当前没有 phase_c 写进程；仿真已在 05:05 以 `ALL 16 VECTORS: PASS` 结束，但执行前仍要做 §2 的单写者检查。

### 0.1 仿真虚拟验证已 PASS，但它冻结的是“搬位前基线”

`REWORK_TARGET_SIM_20261203.log` 已在 05:05 出现 `ALL 16 VECTORS: PASS`；完整报告 `REWORK_VIRTUAL_VERIFY_VERDICT_20261203.md` 判“方案在虚拟目标上 PASS”：`main 40/40`、`alt 33/40`、`alt_invalid_with_real_nets=0`、5 块搬位板 `51/51/99/3/52`、B10 共 **22 处改名**、16/16 PASS。

**但这份报告的基线冻结在 04:11 搬位之前**（`REWORK_BASELINE_20261203.json`）。它说“B10A-1.J4.50/51 和 B10A-2.J2.50/51 还是 SPARE”指的是**基线**，不是当前 EDA；当前 EDA 在 04:20~04:34 已经改完并导入。不要按报告把已改的再改一遍，也不要把报告里的旧坐标当现状。

| 项 | 仿真基线（报告） | 当前 EDA（04:35 现场） |
|---|---|---|
| B05A-1 / B07A-1 / B08A-1 J3 | L2 `235.3460` | L1 `175.5845`（已搬） |
| B05A-1 / B07A-1 / B08A-1 J4 | L2 `3052.7620` | L2 `235.3465`（已搬） |
| B09A-12 J2 | L1 `175.5845` | L2 `3052.762`（已搬） |
| B10A-1 J3 / J4 | J3 L2 `235.3465` / J4 L2 `3052.7620` | J3 L1 `175.5845` / J4 L2 `235.3465`（已搬） |
| B10A-1 J4.50/51 | `SPARE_50/51` | `RESULT_IN2/3`（已改并导入） |
| B10A-2 J2.50/51 | `SPARE_50/51` | `RESULT_IN2/3`（已改并导入） |
| B10A-3 J1.50~58 | `SPARE_50~58` | 九网（已改并导入） |

**仿真报告的 16/16 是虚拟目标模型上的 16/16，不是当前 EDA 的 16/16；它也没有证明连接器接缝。** 详见 §9 与 Q43。

---

## 1. 7 块板的目标（返工后，不是现状）

连接器目标常量（单位 mil，全部是 **bbox 中心**，不是 anchor）：

| 常量 | 值 |
|---|---:|
| `TOP_L1_Y`（J1 在 L1） | 2993.0 |
| `TOP_L2_Y`（J2 在 L2） | 3052.762 |
| `BOT_L1_Y`（J3 在 L1） | 175.5845 |
| `BOT_L2_Y`（J4 在 L2） | 235.3464534 |
| 层间 bbox 中心差 | 59.7619534 |

板框 `3937.008 × 3228.3465`，六层；连接器 30p×2，60 脚 = 4 GND + 4 +5V + 2 +VLED + 50 信号。每道接缝 2 个连接器 = 100 个信号网。

层分配（F1）：L1 GND / L2 +5V / L15 GND / L16 +5V / L17 GND / L18 +VLED。六层都允许走信号；GND/+5V 是铺铜岛，不是整层平面。`plan-apply` 的层映射固定为 `0=1,1=2,2=15,3=16,4=17,5=18`，不要改。

| 板 | 工程 UUID | 原理图 UUID / 页 UUID | PCB UUID | 连接器目标 | 受影响唯一网数 |
|---|---|---|---|---:|
| B05A-1 | `2a6c04d9a5634c1a9af943051daac1b3` | `892e01174d36fd7a` / `7b9bcb4e2a7bb4b7` | `65990a1f5e3909e3` | J3 L1 (1968,175.5845)；J4 L2 (1968,235.3464534) | 51 |
| B07A-1 | `78a055e2e4a14292a593ca57aec5a066` | `959250d96d4151c1` / `02d7b74eff625f3f` | `90c8649c9e720602` | 同上 | 51 |
| B08A-1 | `197637d5cdfa4d5cbfd230d61ead03b7` | `7970e75274086e63` / `81a8e2d07e3c3a5a` | `17506e5b22207bef` | 同上 | 99 |
| B09A-12 | `dd45b3642e5d47e3ac763f4cfff3b711` | `c88a98dad436b881` / `1c09479fa479dec6` | `b23c9915a72b7728` | J1 L1 (1968,2993.0) 不动；J2 L2 (1968,3052.762) | 3 |
| B10A-1 | `5e8116b7091c4a7cbbeb685238d0ff3b` | `7c068d0d033531d0` / `2647f1c25ba73b41` | `1311d710476d2ca7` | J3 L1 (1968,175.5845)；J4 L2 (1968,235.3464534) | 52 |
| B10A-2 | 同上 | `7b7c0c93fa220072` / `8e5ec9589ffea2cf` | `2857cc1aac535d86` | 不动（标准中间板对） | 9 |
| B10A-3 | 同上 | `43b9f431f7492fa1` / `e3323ddb111fed80` | `b3e6eeccfc3d7564` | 不动（标准中间板对） | 9 |

**B10A-2 的 9 个唯一网 / 11 个引脚**：J3.50~58 九个脚 + J2.50/51 两个脚；J3.57/58 与 J2.50/51 是同一对 `RESULT_IN2/3`，所以 **rip-up 只 rip 9 个网名，不要按 11 个网处理**。板内对应关系：J3.50←J1.44、J3.51←J1.30、J3.52←J1.29、J3.53←J1.60、J3.54←J1.50、J3.55←J1.51、J3.56←J1.52；J3.57/58←J2.50/51。逐脚网名仍以 MANIFEST 为准。

**B05A-1 / B07A-1 的 J4.11 是 `RESET_N`**：它们与下游 B05A-2 / B07A-2 的 J2.11 入口一致，所以这两块是 51 根（J3 50 + J4.11 1）。**B10A-1 不是这个结构**，J4.11 是 `SPARE_11`，不要混。B05A-1 的 64p `J20401.52`、B07A-1 的 64p `J20601.52` 仍是 `RESET_N`，搬位不改它。

**B10A-1 的 52 根**：J3 的 50 个信号网（J3.50~58 是 `SCORE_ADDR3/4/5`、`SCORE_DATA16/2/25/29/5/6`，**不是** B10A-2 那组九网）+ J4.50/51 的 `RESULT_IN2/3`。J4.11 是 `SPARE_11`，不在 52 根内。

**B10A-3 的 9 个网**：J1.50~58，分别到 64p `J20901` 的 39/26/25/57/47/48/49/42/43。**64p `J20901` 的这九个脚位在改前就已经是正确九网，不是 SPARE；B10A-3 缺的只是 `J1.50~58` 这一跳。不要改 `J20901` 的脚位。**

**B10A 三块原理图合计 22 处引脚改名，当前 EDA 已全部改完并导入，不要重做**：B10A-1 2 处（`J4.50/51: SPARE→RESULT_IN2/3`）+ B10A-2 11 处（`J3.50~58` 九处 + `J2.50/51` 两处）+ B10A-3 9 处（`J1.50~58` 九处）= **22 处**。仿真报告里说的“B10A-1.J4.50/51 和 B10A-2.J2.50/51 还是 SPARE”是 04:11 前的基线，不是当前 EDA；当前 `pins_after` 和 PCB dump 都已是 `RESULT_IN2/3`。执行时只核对，不再改名。仿真报告同时核过 **B10A 九网无同一网多驱动**；执行时仍要用 net-path 再复核一次，不能因为报告说 PASS 就跳过。

**B09A-12 的 3 个网**：J2.11=`FC2_ACC9`、J2.12=`FC2_BUSY_N`、J2.13=`RESET_N`。J1 完全不动；只搬 J2 到顶部 L2，并重布这 3 个网。

**B08A-1 的 99 根含 `J4.59=CLK`**：CLK 跨全部板是用户明确要求保留的结构，不许因为难布就删/改名。B08A-1 是 J3 50 网 + J4 49 网；J3/J4 网名交集为 0，所以是 99 个唯一网。

完整逐脚表见 **MANIFEST** 的 `affected_pins`；`affected_nets` 是去重后的网名，`route_count` 等于去重网数。执行时以 MANIFEST 为准，不要手抄。

---

## 2. G0：只读预检（必须全过，才允许写）

### 2.1 确认没有第二个写者

```powershell
cd D:\Document\tempPrj\74Series-CNN
python .work_b05r_route_20261202\edalock.py status
Get-CimInstance Win32_Process |
  Where-Object { $_.CommandLine -match 'rework|route_board|plan-apply|rip-up|eda_drc|step1_move|step2_bind' } |
  Select-Object ProcessId,Name,CommandLine
```

判据：

- `eda.lock` 不存在，或存在但 PID 已死/超过 4×900 s 心跳；否则 **等**，不要删别人的锁。
- 没有 `step1_move_conns.py` / `step2_bind_nets.py` / `route_board.py` / `apply_plan.py` / `pcb plan-apply` 正在跑。
- `easyeda health` 只返回一个 74CNN 窗口；不要碰用户另一个 EDA 窗口 `BM1746N1`。窗口 id 从 `found.raw.windows[0].windowId` 取，不要用顶层散落的历史 id。

### 2.1.1 所有 `easyeda` 命令的套锁格式（先读这一条）

本手册为了可读性，后面把命令写成 `easyeda ...`。**实际执行必须套单写锁**，否则会和别的对话/进程抢焦点：

```powershell
python .work_b05r_route_20261202\edalock.py run -- easyeda pcb save --doc <PCB> --project <PROJ>
python .work_b05r_route_20261202\edalock.py run -- easyeda doc reload <PCB> --project <PROJ>
```

- `edalock.py run --` 会自动设 `MSYS_NO_PATHCONV=1`；你不需要再手工设。
- `edalock.py status` 是唯一不需要套锁的命令。
- `pcb list` / `pcb dump` / `pcb track-list` 是只读，但也会切文档/抢前台；**建议同样套锁**，至少不要在另一个写者持锁时跑。
- `pcb plan-apply`、`pcb rip-up`、`pcb save`、`doc reload`、`pcb import-changes`、`pcb drc` 必须套锁。
- 不要删别人的 `eda.lock`；持锁进程死了/心跳超过 4×900 s 才可按 §2.1 处理。

### 2.2 确认工程/文档正确

每块板执行前：

```powershell
easyeda project open --project-uuid <PROJ> --skip-version-check
easyeda doc switch <PCB> --project <PROJ>
easyeda doc reload <PCB> --project <PROJ>
```

- 不要用 `--allow-discard-unsaved`，除非你已经 `sch save` 过当前页。B10A-2 曾在失败后留下未保存的内存改动；`--allow-discard-unsaved` 会把它们直接丢掉。
- 工程名在 EDA 里可能是 `B05R_*` / `B10R_*`，不是 `B05A_*` / `B10A_*`；**只用 UUID 匹配**，不要用名字猜。
- `project info` 的 `context.projectUuid` 必须等于 MANIFEST 的 `project_uuid`。不等就停，不要 `doc open` 硬找。

### 2.3 独立复核 5 块端板的连接器

对 B05A-1 / B07A-1 / B08A-1 / B10A-1：

```powershell
easyeda pcb list --include-bbox --include-pads --doc <PCB> --project <PROJ> > work\<board>\g0_pcb_list.json
```

判据：

- J3：`layer=1`，`bbox.center=(1968,175.5845)`，容差 ≤0.01 mil（这是常量，能做到精确）。
- J4：`layer=2`，`bbox.center=(1968,235.3464534)`，容差 ≤0.01 mil。
- J3 与 J4 的 **焊盘坐标集合交集 = 60/60**，最大最近邻偏差 ≤0.05 mil。
- 60 个焊盘中电源脚仍为 10 个（4 GND + 4 +5V + 2 +VLED），不要因为搬位把电源脚网改掉。

对 B09A-12：

- J1：`layer=1`，`bbox.center=(1968,2993.0)`，不动。
- J2：`layer=2`，`bbox.center=(1968,3052.762)`。
- J1∩J2 焊盘 60/60，偏差 ≤0.05 mil。

**快速一眼判据**：同一侧 J3/J4（或 J1/J2）的 `bbox.center.y` 差必须是 **59.762 ± 0.05 mil**；如果是 0（两个 bbox 同 y），焊盘必然错开 59.7 mil，是 K45 的典型假 PASS。B10A-2/3 的 J1/J2、J3/J4 也按这条复核。

**绝对不要用 anchor 判错**。`pcb list` 的 `x/y` 是封装 anchor；连接器双排封装的 anchor 与 bbox 中心差 ±29.881 mil，且符号随层翻转。B10A-2/3 的 anchor 可能显示 205.4655 / 3022.881，但对应 bbox 中心正好是 175.5845 / 235.346 / 2993 / 3052.762。看到 anchor 不等于错，必须看 `bbox.center` 或 `--include-bbox` 的 center 字段。

如果预检发现 5 块端板中任意一块的 bbox 或焊盘不对：

```powershell
python .work_b05r_route_20261202\rework\step1_move_conns.py <board_key> --dry
```

`--dry` 只读；确认它要做的动作与 MANIFEST 一致后，去掉 `--dry` 重跑。该脚本是**幂等**的，带 `edalock`，只动 J3/J4（B09 只动 J2），并会备份、save、reload、复核 60/60。**不要手工 `pcb move` 连接器**，否则 layer2 的 59.762 修正会再次搞错。

### 2.4 独立复核 B10A 原理图与 PCB 焊盘

B10A-1：

- 原理图 `J4.50=RESULT_IN2`、`J4.51=RESULT_IN3`，`J4.11=SPARE_11`。
- PCB `J4.50=RESULT_IN2`、`J4.51=RESULT_IN3`，`J4.11=SPARE_11`。
- **B10A-1 的 52 根不含 J4.11**。旧报告里若写“J4.11=RESET_N”，那是搬位前的陈旧 dump；现场备份 `backup_pre_rework_20261203/B10A-1_ARGMAX_PCB.json` 的 J4.11 就是 `SPARE_11`。不要把它改成 `RESET_N`，否则会多出一根单端网，52 变 53。

B10A-2：

- 原理图 J3.50~58 = `RESET_N, ARGMAX_DONE, ARGMAX_BUSY_N, SCORE_RD, SCORE_ADDR3, SCORE_ADDR4, SCORE_ADDR5, RESULT_IN2, RESULT_IN3`；J2.50/51 = `RESULT_IN2/3`。
- PCB 同样；B10A-2 的 11 个引脚只对应 9 个唯一网。

B10A-3：

- 原理图 J1.50~58 = 上述九网。
- PCB 同样；J20901 的 39/26/25/57/47/48/49/42/43 必须仍是这些网。

复核方法：

```powershell
easyeda sch list --page <PG> --include-pins --doc <PG> --project <PROJ> > work\<board>\g0_sch_pins.json
easyeda pcb list --include-bbox --include-pads --doc <PCB> --project <PROJ> > work\<board>\g0_pcb_pads.json
```

判据：目标脚一个不差；非目标脚没有被顺手改成别的网；器件数量、位号集合与导入前一致；没有重复 uniqueId。

### 2.5 记录当前铜量（不要相信旧 dump）

```powershell
easyeda pcb track-list --doc <PCB> --project <PROJ> > work\<board>\g0_tracks.json
easyeda pcb via-list  --doc <PCB> --project <PROJ> > work\<board>\g0_vias.json
easyeda pcb dump --include-copper --out work\<board>\g0_dump.json --doc <PCB> --project <PROJ>
```

旧 `.work_b05r_route_20261202/B05/...json` 等 dump 的 `routedLines` 全是 0，是**路由前快照**，不是现场。仿真对话曾说 B05A-1 有写到一半的铜、B09A-12 是旧连接器位置下的铜；一切以现场 `track-list` / `via-list` 为准。

对每块板，把 **受影响网**逐网记录：

```powershell
$m = Get-Content Simulation3\verification_20261201\REWORK_MANIFEST_7BOARDS_20261203.json -Raw | ConvertFrom-Json
$b = $m.boards | Where-Object { $_.board -eq "<BOARD>" }
$b.affected_nets | Set-Content work\<board>\affected_nets.txt -Encoding UTF8

foreach ($n in (Get-Content work\<board>\affected_nets.txt)) {
  easyeda pcb track-list --net $n --doc <PCB> --project <PROJ>
  easyeda pcb via-list --net $n --doc <PCB> --project <PROJ>
}
```

把“有铜/无铜”写进 `g0_copper.json`。这一步决定 §5 是 rip 还是跳过。

### 2.6 G0 停止条件

任一条成立就停，写 `HANDOFF_BLOCKED.md`，不要继续：

- 有第二个 EDA 写者，或 `eda.lock` 活着。
- 工程 UUID / PCB UUID / 原理图页 UUID 任一不匹配。
- 5 块端板连接器 bbox 或焊盘 60/60 不通过。
- B10A 目标脚有任何一个与 MANIFEST 不符。
- 器件数量、位号集合变化，或出现重复 uniqueId。
- `pcb dump` 报 `partial`、`copperLayers != 6`、板框不是 3937.008×3228.3465。
- 当前铜量读不出来（`availability` 不是 available，或命令超时且重试一次仍失败）。

---

## 3. G1：原理图网标（只在预检发现不符时才写）

> 按当前证据，B10A-1/2/3 的原理图网标都已经改好，正常情况下 **G1 只读、不写**。只有 §2.4 发现某个目标脚仍不对，才执行本节。**不要为了“保险”把所有脚 disconnect/connect 一遍**，那会制造不必要的 stub 和 checkpoint。

### 3.1 单脚修正的标准命令

```powershell
easyeda sch autoconnect --pin J3:50 --kind net_label --net RESET_N --replace `
  --doc <PG> --project <PROJ>
```

- `autoconnect` 会自己选方向/偏移，避开已有 flag、pin fanout、标题栏；**幂等**：已经是目标网会跳过；是别的网会先删旧 flag+wire 再连。比 `sch connect` 更适合无人值守。
- 每改一个脚，立刻：

```powershell
easyeda sch save --doc <PG> --project <PROJ>
easyeda doc reload <PG> --project <PROJ>
easyeda sch list --page <PG> --include-pins --doc <PG> --project <PROJ>
```

确认该脚已经是目标网，再改下一个。不要一次改 9 个再统一保存；一次失败会丢掉整批未保存改动（B10A-2 第一次就是这样，J3.50~55 的写入没有走到 save）。

### 3.2 如果 `autoconnect` 仍失败

先 `--dry-run` 看它选的方向/偏移和拒绝原因：

```powershell
easyeda sch autoconnect --pin J3:57 --kind net_label --net RESULT_IN2 --replace `
  --doc <PG> --project <PROJ> --dry-run --json
```

如果报告端点被占，改用 `sch connect` 显式指定方向/偏移（这是 `autoconnect` 的底层动作）：

```powershell
easyeda sch connect --pin J3:57 --kind net_label --net RESULT_IN2 `
  --direction up --offset 20 --doc <PG> --project <PROJ>
```

方向按引脚朝向选：J3 在连接器右/左侧时，默认外向可能是左或右；`up`/`down` 只是换一条不撞已有图元的路。**不要在不改方向/偏移的情况下重试同一个端点**，CLI 已经重试过两次，第三次不会变好。

如果 `sch connect` 报 `HOST_API_UNSUPPORTED`（V3 宿主不支持 net_label），**停**。不要偷偷换成 netport/netflag 冒充 net_label；这会让网表类型和原页不一致。记录后交回。

### 3.3 如果引脚有 NC 标志

`sch list` 的 pin 上 `noConnected=true` 时，先清 NC：

```powershell
easyeda sch no-connect --designator J3 --pin 57 --clear --doc <PG> --project <PROJ>
```

再 `autoconnect`。不要直接 connect 一个带 NC 的脚。

### 3.4 回滚

`sch` 的每个写命令都会自动记 checkpoint。改坏一个脚时：

```powershell
easyeda sch checkpoint list --doc <PG> --project <PROJ>
easyeda sch checkpoint restore <checkpoint-id> --doc <PG> --project <PROJ> --dry-run
easyeda sch checkpoint restore <checkpoint-id> --doc <PG> --project <PROJ>
easyeda sch save --doc <PG> --project <PROJ>
```

注意：restore 会撤销该 checkpoint **之后的所有命令**。所以“一脚一 save”也是把回滚爆炸半径压到最小的办法。restore 本身不 save，必须再 save+reload+read。

### 3.5 G1 验收

- 目标脚全部等于 MANIFEST 的 target net。
- 非目标脚没有变化。
- `sch save` 返回成功；`doc reload` 后重读仍一致。
- `sch connectivity` 与 `sch list --include-pins` 的 net 名一致；不能只看一个。
- 每个写过的脚有 checkpoint id 记录；失败可回滚。

---

## 4. G2：PCB 同步（当前 B10A-1/2/3 已导入，正常情况下只读）

> 按当前证据，B10A-1/2/3 的 `pcb import-changes` 已在 04:32~04:34 返回 `imported:true, verified:true, partial:false, duplicateUniqueIds:[]`。**不要因为“我没做过”就再导入一遍**；先按 §2.4 读 PCB 焊盘。只有焊盘与原理图不一致，才执行本节。

### 4.1 导入前备份

```powershell
easyeda pcb dump --include-copper --out work\<board>\g2_pre_import.json --doc <PCB> --project <PROJ>
easyeda sch list --page <PG> --include-pins --include-wires --doc <PG> --project <PROJ> > work\<board>\g2_sch_before.json
```

### 4.2 导入

```powershell
easyeda pcb import-changes --schematic <SCH> --doc <PCB> --project <PROJ> > work\<board>\g2_import.txt
```

- **不要加 `--sync-attrs`**。默认导入就不会把 PCB 属性列清空；`--sync-attrs` 反而可能触发 “PCB and schematic netlist does not match” 的 Netlist Error。除非你已经理解这个坑并有单独验收，否则永远不加。
- 默认的 `sync-designators` 是后置修复，只修 `U?` 占位；如果导入后发现位号被改，立即停，不要继续 `sync-designators` 第二次。
- 导入返回必须同时满足：`imported:true`、`verified:true`、`partial:false`、`apiTimedOut:false`、`duplicateUniqueIds:[]`、`componentsAfter == componentsBefore`。任一不满足就停。
- 返回里的 `⚠ staleRisk` 是正常的：导入后引擎状态旧。必须：

```powershell
easyeda pcb save --doc <PCB> --project <PROJ>
easyeda doc reload <PCB> --project <PROJ>
easyeda pcb list --include-bbox --include-pads --doc <PCB> --project <PROJ>
```

以 **save+reload 后**的读回为准，不要用导入瞬间的读数。

### 4.3 导入后验收

- J4.50/51（B10A-1）、J3.50~58 + J2.50/51（B10A-2）、J1.50~58（B10A-3）全部等于目标网。
- 器件数、位号集合、每个器件的 bbox 中心与导入前一致（允许 ≤2 mil 的浮点差）；任何器件被挪动/改名/删除都停。
- 没有重复 uniqueId。
- `pcb dump` 仍 `copperLayers=6`、板框仍 3937.008×3228.3465。
- 若 `pcb drc` 报 `Netlist Error`：先查 designator/uniqueId 是否一致；**不要**用 `--sync-attrs` 掩盖。

### 4.4 如果导入后某一个 pad 网仍不对

先确认原理图那一脚是对的（`sch list`）。如果原理图对、PCB 错：

1. 允许再导入一次（只一次），并重新 save/reload/read。
2. 仍不对，才用官方桥的精确 pad 修改作为**异常兜底**（这不是布线，是网同步）：
   - `easyeda pcb list --include-pads` 拿到该 pad 的 `primitiveId`；
   - 通过 `easyeda-api` 的 `/execute` 调 `await eda.pcb_PrimitivePad.modify('<padId>', {net:'RESULT_IN2'})`；
   - 再 `pcb save`、`doc reload`、`pcb list` 复核。
   - 这是例外，必须在日志里写明“import 未能落地，使用 pad.modify 兜底”，不能静默当正常流程。

**B10A-1 J4.11 的特别说明**：现场备份和原理图都是 `SPARE_11`。导入后如果它变成 `RESET_N`，说明导入/网表有串线，**停**；不要把它将错就错当成第 53 根。B10A-1 只允许 52 根：J3 的 50 + J4.50/51 的 2。

### 4.5 5 块端板不需要 import

B05A-1 / B07A-1 / B08A-1 / B09A-12 / B10A-1 的搬位只改连接器位置/层，不改网名。B10A-1 的 J4.50/51 已经单独导入。**不要对这 5 块板跑 `import-changes` 去“同步搬位”**；搬位不是网表变更，导入反而可能把布局/位号动乱。

---

## 5. G3：按网 rip-up（只清受影响网，绝不清全板）

### 5.1 哪些板要 rip

| 板 | 动作 | 原因 |
|---|---|---|
| B05A-1 / B07A-1 / B08A-1 | rip 全部受影响网（51/51/99） | 连接器 J3/J4 搬位，旧铜仍连在旧焊盘位置，必须清掉重布 |
| B09A-12 | rip 3 网（已由 phase C 执行）；重布必须用本手册 `--no-rip` | J2 从旧位置搬到顶部 L2，旧铜失效；phase C 的 `--rip-max 6` 污染了它的 plan，不能直接 apply |
| B10A-1 | rip 52 网 | J3 搬位 + J4 搬位；J4.50/51 新网可能没有旧铜，但有就一起清 |
| B10A-2 | 先检查再决定 | 只新增 9 个唯一网；如果 `track-list --net` 显示 0 铜，**跳过 rip**；如果有旧 SPARE 铜，见 §5.4 |
| B10A-3 | 先检查再决定 | 同上 |

### 5.2 命令

```powershell
# 单网，最稳
easyeda pcb rip-up --net "RESET_N" --doc <PCB> --project <PROJ>

# 多网，逗号分隔；不要一次塞 99 个导致命令行过长
easyeda pcb rip-up --net "NET_A,NET_B,NET_C" --doc <PCB> --project <PROJ>
```

- **必须带 `--net`**。省略 `--net` = 清全板 routing，这是绝对禁止的。
- B09A-12 已在 04:36 被 phase C rip 了 3 网（`c_rip_0.json`，31 lines/4 vias）；04:55 又 apply 后 re-rip 了同一 3 网（43 lines/11 vias）。`c_apply_summary.json` 明确写 **“not saved”**：当前 `c_dump` 是 EDA 内存态，不一定是磁盘态。执行前必须先 `pcb save` + `doc reload` + 再读；不要拿未保存的内存态当已落地。先按 §5.3 读回；如果 3 个网的 track/via 已经是 0，**跳过 rip**，直接 dump/route。当前 `out/B09A-12_FC2_PCB/c_dump.json`（04:55:32）是 target 3 网 0 铜、其他网 1099 lines/200 vias 的模型；可以用它当 `model_after_rip.json`，但必须先 save/reload 并用 `pcb track-list/via-list` 确认 target 3 网仍为 0。
- 不要碰 GND / +5V / +VLED / 任何电源网。
- 每批 15~20 个网；每批后 `pcb save`，但**不要每批都 reload**（reload 很贵；全部 rip 完再统一 reload+read）。
- `pcb rip-up` 只删 tracks+vias，不动板框/锁定件。若它报有 locked/arc 拒绝：**停**，不要 `track-lock --all --unlock`。只对确认为本次受影响网的 track id 解锁，并记录 id；不确定就交回。

### 5.3 rip 后验收（必须全部为 0）

```powershell
easyeda pcb save --doc <PCB> --project <PROJ>
easyeda doc reload <PCB> --project <PROJ>

foreach ($n in (Get-Content work\<board>\affected_nets.txt)) {
  $t = easyeda pcb track-list --net $n --doc <PCB> --project <PROJ>
  $v = easyeda pcb via-list  --net $n --doc <PCB> --project <PROJ>
  # 解析 count；任何非 0 都停
}
```

判据：每个受影响网的 `track count == 0` 且 `via count == 0`。只要有一个网还剩铜，**不要开始路由**；否则新铜和旧铜重叠，后面 DRC 一定炸。

### 5.4 B10A-1/2/3 的旧 SPARE 铜

导入把 pad 的 net 从 `SPARE_50` 改成真实网，但**旧铜如果原来在 SPARE 网上，不会自动跟着改网**。B10A-1 的 J4.50/51、B10A-2 的 J3.50~58 + J2.50/51、B10A-3 的 J1.50~58 都要查。先查：

```powershell
foreach ($n in 50..58) {
  easyeda pcb track-list --net ("SPARE_" + $n) --doc <PCB> --project <PROJ>
  easyeda pcb via-list  --net ("SPARE_" + $n) --doc <PCB> --project <PROJ>
}
```

- 如果 SPARE 网有铜：把这些 SPARE 网加入 rip 列表，先清掉，再路由真实网。
- 如果 SPARE 网无铜：跳过 rip。
- 这些 SPARE_50~58 是**允许清除的例外**，不是“未受影响网”。在 `g0_copper.json` 里记 `allowed_stale_spare`，最终“其他网指纹不变”判据要排除这些网；不要因为它们变了就误判失败。
- 不要因为 SPARE 网“看起来没用”就留着；它会在 DRC 里变成孤立铜/间距错误。

### 5.5 rip 后必须重新 dump

```powershell
easyeda pcb dump --include-copper --out work\<board>\model_after_rip.json --doc <PCB> --project <PROJ>
```

这个 dump 是路由器的输入。不要拿旧 dump 或 route 前的 dump 当模型；连接器已经搬位，旧 dump 的焊盘位置都不对。

---

## 6. G4：离线只重布受影响网

### 6.1 Python 解释器

必须用 Python 3.10：

```powershell
C:\Users\Lenovo\AppData\Local\Programs\Python\Python310\python.exe
```

当前 shell 的 `python` 是 3.13 sandbox runtime，`verify_plan.py` 会因缺 `shapely` 直接失败。不要用错。

### 6.2 生成 `only.json` 与空 seed

从 MANIFEST 的 `affected_nets` 生成，不要手写：

```powershell
$m = Get-Content Simulation3\verification_20261201\REWORK_MANIFEST_7BOARDS_20261203.json -Raw | ConvertFrom-Json
$b = $m.boards | Where-Object { $_.board -eq "<BOARD>" }
$b.affected_nets | ConvertTo-Json -Compress | Set-Content work\<board>\only.json -Encoding UTF8
'[]' | Set-Content work\<board>\seed_empty.json -Encoding UTF8
```

`only.json` 必须是**去重后的网名数组**；B10A-2 是 9 个，不是 11 个。

### 6.3 路由器命令

```powershell
$env:MSYS_NO_PATHCONV = '1'
$env:ROUTE_STEP = '10'
$env:ROUTE_PAD_INFLATE = '14'          # K54：EDA 焊盘比 dump 宽约 0.5 mil，留余量
$env:ROUTE_PASS0_EXPAND = '250000'     # pass0 廉价上限，失败只花几秒
$env:ROUTE_ITER_EXPAND = '1000000,3000000,8000000'
$env:ROUTE_ORDER = 'short'             # 短逃逸网优先，避免被长干线封死

C:\Users\Lenovo\AppData\Local\Programs\Python\Python310\python.exe `
  .work_b04r_route_20261202\scripts\router_neg18.py `
  --model work\<board>\model_after_rip.json `
  --out work\<board>\plan_raw.json `
  --report work\<board>\route_report.json `
  --seed work\<board>\seed_empty.json `
  --only work\<board>\only.json `
  --w 2.0 `
  --iters 4 `
  --time 3600 `
  --no-rip
```

要点：

- `--seed` 必须是空数组文件 `[]`，不能省略。省略 seed 时 `--only` 可能被忽略，路由器会把全板网都重布。
- `--no-rip` 必须加。否则路由器为了布通可能 rip **未受影响**的阻塞网，破坏别的铜。布不通就让它 failed，交回；不要牺牲别的网。
- `--w 2.0` 是吞吐关键：这批板单边 3500 mil，`w=1.35` 要 20~40 s/边，`w=2.0` 只要 4~6 s；不加会在 `--time` 内跑不完，把没轮到的网误报成 failed。
- `--time 3600` 是单板上限；到点没布完，先看报告里哪些网 failed，不要直接应用半成品。
- `ROUTE_PASS0_EXPAND` / `ROUTE_ITER_EXPAND` / `ROUTE_ORDER` 是 K57 的关键环境变量。不要删。没有 `ROUTE_ORDER=short` 时，171 mil 的短逃逸网会被排在 3500 mil 长干线后面，长干线一失败就误报“布不通”。

### 6.4 过滤成只含受影响网

路由器即使只布 9/51/99 个网，输出 plan 仍可能带 seed/其他条目。应用前过滤：

```powershell
C:\Users\Lenovo\AppData\Local\Programs\Python\Python310\python.exe -c "
import json
only=set(json.load(open(r'work\<board>\only.json',encoding='utf-8')))
plan=json.load(open(r'work\<board>\plan_raw.json',encoding='utf-8'))
plan=[e for e in plan if e.get('net') in only]
json.dump(plan,open(r'work\<board>\plan_filtered.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('nets',len(plan),'failed',sum(1 for e in plan if e.get('failed')))
"
```

判据：

- `plan_filtered.json` 的网集合 == `only.json` 的网集合；多一个少一个都停。
- 每个条目有 `net`、`width`、`lines`、`vias`、`failed`。
- 如果 `failed` 非 0：**不要进入 §7**。先看 `route_report.json` 是预算问题还是几何无解；最多再跑一次 `--iters 6 --time 5400`，仍 failed 就交回，标记“该板未完成”。连接器关键网不允许按 F2 长期留白后宣布完成。

### 6.5 离线校验

```powershell
C:\Users\Lenovo\AppData\Local\Programs\Python\Python310\python.exe `
  .work_b04r_route_20261202\scripts\verify_plan.py `
  --dump work\<board>\model_after_rip.json `
  --plan work\<board>\plan_filtered.json `
  --out work\<board>\verify.json
```

判据：

- `errors == 0` 才允许写入 EDA。
- `failed` 可以为 0；本任务要求 0，不接受“留待用户”的连接器关键网。
- 若报 `ModuleNotFoundError: shapely`，你用错解释器，换 Python 3.10。
- 若报 via-track 间距 4.02 / 5.98：当前校验器应使用 `VIA_TRACK_CLR = 5.98`；旧版 4.02 是 K51 的坑，必须修/换新版，并以真实 DRC 为准。

### 6.6 路由失败时的定点重试

只对失败网重试，不要全板重跑：

```powershell
# 用已布通的网作 seed，只重布 failed 网
# 1) 从 plan_filtered.json 删掉 failed 条目，作为 seed
# 2) only.json 只留 failed 网
router_neg18.py --model model_after_rip.json --out plan_retry.json --report rep_retry.json `
  --seed plan_seed.json --only failed_nets.json --w 2.0 --iters 6 --time 3600 --no-rip
```

最多 2 次。仍失败就停，不要为了“布通”去 rip 别的网或改板框。

---

## 7. G5：写入 EDA（分块 plan-apply）

### 7.1 绝对不要用 `apply_plan.py`

`apply_plan.py` 当前在写入前会 `pcb rip-up` **全板**（第 111 行附近），只适合“整板计划”。本任务是按网局部返工，用它会把未受影响的铜全部清掉。**禁用 `apply_plan.py` 处理这 7 块板。**

用 `pcb plan-apply` 直接写过滤后的 plan。

### 7.2 先 dry-run

```powershell
easyeda pcb plan-apply --plan work\<board>\plan_filtered.json `
  --project-uuid <PROJ> --doc <PCB> --project <PROJ> `
  --layer-map "0=1,1=2,2=15,3=16,4=17,5=18" `
  --dry-run
```

`plan_filtered.json` 只含受影响网，所以**默认的 `--replace-nets` 就是 plan 的网**；一般不需要再传。只有当你把 seed 网也塞进 plan 时，才需要显式 `--replace-nets`，并把所有 plan 网都列进去。

判据：

- dry-run 报告“其他网铜完全一致”；任何其他网会被删/改，停。
- 报告要创建的 track/via 数与 plan 一致。
- 如果 plan 里有 failed 条目，先按 §6.4 处理；不要带 failed 写入。

### 7.3 分块写入

```powershell
easyeda pcb plan-apply --plan work\<board>\chunk_01.json `
  --project-uuid <PROJ> --doc <PCB> --project <PROJ> `
  --layer-map "0=1,1=2,2=15,3=16,4=17,5=18" `
  --passes 2
```

- 每块 **15 个网**（B08 99 网分 7 块；B05/B07 51 网分 4 块；B10A-1 52 网分 4 块；B10A-2/3 9 网 1 块；B09 3 网 1 块）。K53：密集板 25 网/块曾 806 s 超时并卡死连接器；15 网/块更稳。
- 每块后：

```powershell
easyeda pcb save --doc <PCB> --project <PROJ>
easyeda doc reload <PCB> --project <PROJ>
```

- `plan-apply` 自己会做“其他网必须完全一致”的核对；它失败就停，不要用 `--passes 5` 硬压。
- `plan-apply` 不保存、不重建铺铜、不跑 DRC；save/reload/DRC 都要你显式做。
- 如果某块 806 s 超时/`connector did not respond`：停。按 K53 用 `tools/eda_recover.py --recover` 重启 EDA，重新取 window id，再从**最后一个已 save 的块**继续；不要盲目重放未确认的块。

### 7.4 写入后验收

```powershell
easyeda pcb track-list --doc <PCB> --project <PROJ> > work\<board>\after_tracks.json
easyeda pcb via-list   --doc <PCB> --project <PROJ> > work\<board>\after_vias.json
```

- 每个受影响网至少 1 条 track，总长度 >0；不能是 0 条。
- track 数应与 plan 的线段数同量级（±几根）；多出很多说明旧铜没清干净。
- 每个受影响网 `pcb net-path --from <padA> --to <padB> --net <net> --json` 至少 2 个代表网通过。不要 99 个网全跑 net-path（太慢），但每板至少 2 个，包含一个连接器到内部器件、一个连接器到连接器。
- 未受影响网的 track/via 指纹（net + primitiveId + 长度）与 §2.5 完全一致；任何变化都停。

---

## 8. G6：真实 DRC

### 8.1 前置

```powershell
easyeda doc switch <PCB> --project <PROJ>
```

PCB 必须在前台；后台/遮挡窗口 DRC 不会完成。

### 8.2 跑 DRC

```powershell
easyeda pcb drc --json --timeout 180 --doc <PCB> --project <PROJ> > work\<board>\drc.json
```

- `--json` 的 x/y 是**真实 mil**；raw 模式里的 `0.59843` 才是 10 mil 单位。不要看错。
- 超时就停，把窗口切前台再跑**一次**；不要循环重试，越重试越卡（K8/DRC 说明）。

### 8.3 判据

- **Clearance Error 总数必须 = 0**（整板，不只是受影响网）。
- **受影响网的 Connection Error 必须 = 0**。
- 其他网的 Connection Error 可以存在（未布线），但要记录；不能拿“总数很多”当借口掩盖受影响网。
- 任何 `Track to Track`、`Pad to Track`、`Via to Track`、`SMD Pad ↔ TH Pad` 都按真实 DRC 规则算；离线 verify 只是预检，真实 DRC 是唯一裁判。
- 如果 Clearance >0：
  1. 从 `drc.json` 找出冲突对象和网；
  2. 只对相关受影响网 `pcb rip-up --net`；
  3. 离线改 plan（加宽间距/换层/绕开），重跑 verify；
  4. 重新 plan-apply 该网；
  5. 再 DRC。
  最多 2 轮；仍不 0 就停，不要用 `pcb beautify`/自动布线掩盖。

### 8.4 板框/层数复核

```powershell
easyeda pcb dump --out work\<board>\final_dump.json --doc <PCB> --project <PROJ>
```

- `copperLayers == 6`
- `partial` 字段不存在（不是 `["no board outline drawn yet..."]`）
- `outline` 顶层尺寸 = 3937.008 × 3228.3465
- 连接器 60/60 焊盘仍成立（搬位/布线/DRC 后再复核一次，防止后续操作把连接器动了）

---

## 9. G7：网表导出 + 联合仿真（不能拿虚拟模型冒充实物）

### 9.1 为什么必须重导

`rework_verify/current_full_compat_patch2_VIRTUAL_REWORK.json` 是**虚拟目标**，它证明“如果 7 块板按目标网表连接，16 向量会过”。它不等于 EDA 实物已经变成那个网表。PCB DRC 通过也不等于电气通过。必须从改动后的原理图重新导出 7 块板网表，重建模型，再跑 16 向量。

**而且 16 向量本身检验不到连接器。** 仿真报告已实测：DUT 生成器把 35 个连接器全部 skip，网按名字全局合并；返工前 `DUT_BEFORE_patch2.v` 与返工后 `DUT_AFTER_virtual.v` 的 SHA256 **字节级相同**（`1772f64c…`）。所以：

- 16/16 PASS 只证明“22 处改名没有破坏逻辑网表”；
- 它**不证明**“连接器搬位后 J3/J4 的 60 个焊盘真的对上”；
- 接缝成立只能由 §2.3 的焊盘 60/60 + §4 的跨板接缝审计回答；实物还要 §8 的真实 DRC。

实物返工后如果重生成 DUT，仍应是 `1772f64c…`；若变了，说明你不只改了连接器/网名，立刻停并查。

### 9.2 导出

对 7 块板逐块：

```powershell
easyeda sch netlist --type protel --doc <PG> --project <PROJ> > Simulation3\<MOD>\<BOARD>.net
```

`<MOD>`：B05/B07/B08/B09/B10。导出后检查文件里含 `PROTEL`；没有就重试一次，仍没有就停（不要拿空文件进 merge）。

### 9.3 重建并对比

```powershell
C:\Users\Lenovo\AppData\Local\Programs\Python\Python310\python.exe Simulation3\merge_joint_current.py
C:\Users\Lenovo\AppData\Local\Programs\Python\Python310\python.exe Simulation3\make_current_compat.py
C:\Users\Lenovo\AppData\Local\Programs\Python\Python310\python.exe Simulation3\sim_current\gen_current_dut.py
```

对比必须分两个对象，不要混：

**A. 最终网表 vs `REWORK_BASELINE_20261203.json`（改前基线）**：

- 5 块搬位板：pin→net 成员关系应与基线**完全一致**（搬位不改网名）；差异只允许连接器 pad 坐标，不允许网表成员变化。
- B10A-1：只允许 J4.50/51 从 `SPARE_50/51` 变 `RESULT_IN2/3`；J4.11 保持 `SPARE_11`；不允许别的变化。
- B10A-2：只允许 J3.50~58 + J2.50/51 从 SPARE 变九网；共 11 个 pin membership 增、11 个 SPARE membership 减；不允许别的变化。
- B10A-3：只允许 J1.50~58 从 SPARE 变九网；9 增 9 减。

**B. 最终网表 vs `current_full_compat_patch2_VIRTUAL_REWORK.json`（虚拟目标）**：

- 这 7 块板必须 **逐脚 0 diff**；因为虚拟目标就是“22 处改名后的目标状态”，当前 EDA 也已完成这些改名。若还有 diff，说明 EDA 里的网标/导入没有真正落地，**停**，不能用虚拟 PASS 冒充。
- 如果 A 对不上，说明目标改错/没改全；如果 B 对不上，说明没到目标。两者都停，先查 `pins_after` 与 PCB dump，不要继续跑仿真。

### 9.4 16 向量

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File Simulation3\verification_20261201\run_16vec_sim.ps1
```

脚本会分三段：0~7、8~11、12~15。判据：

- 每段 `TB RESULT: PASS`、`Errors: 0`、每个 `VECTOR n: PASS`。
- 最后必须出现 `ALL 16 VECTORS: PASS`。
- 期望 argmax：0~7 = `0,1,2,3,4,5,6,7`；8~11 = `0,8,8,8`；12~15 = `9,8,9,8`。
- **当前 `REWORK_TARGET_SIM_20261203.log` 已在 05:05 出现 `ALL 16 VECTORS: PASS`（16/16）**；但这是**虚拟目标模型**上的通过，不是当前 EDA/实物板的通过，也不检验连接器接缝。实物返工后必须重跑。

---

## 10. 所有可能问题与预答（无人值守 FAQ）

### Q1. 仿真说连接器还在旧位置（J3 L2@235.346、J4 L2@3052.762、J2 L1@175.584）

这是**返工前基线**，不是当前。04:11~04:13 的 `rework_move_summary.json` 已经显示 5 块端板搬位并 60/60。先看文件时间：如果 summary 晚于仿真报告，仿真报告就是旧的。以现场 `pcb list --include-bbox` 为准。若现场确实还是旧位置，才按 §2.3 跑 `step1`；不要在旧报告上直接重做。

### Q2. `pcb list` 返回的 x/y 怎么和 MANIFEST 对不上？

`pcb list` 的 `x/y` 是 anchor。连接器 anchor 与 bbox 中心差 ±29.881 mil，符号随层翻转。必须看 `--include-bbox` 的 `bbox.center`。B10A-2/3 的 anchor 205.4655/3022.881 是**正确**的，对应 bbox 175.5845/235.346/2993/3052.762。不要按 anchor 去 `pcb move`。

### Q3. 我把 J4 的 bbox 中心也对到 175.5845，为什么焊盘 0/60？

因为 J3(L1) 与 J4(L2) 的 bbox 中心必须差 **59.762 mil**，焊盘才重合。J4 的目标是 235.3464534，不是 175.5845。把两个连接器 bbox 中心设成同一个 y，焊盘必然错开 59.7 mil。这是 K45。

### Q4. `pcb modify --center` 改完读回还是差 3.15 / 29.88，越迭代越不收敛

K40：`--center` 没有偏移，但“读→改→读”循环里第二次 `pcb list` 读到的是上一轮之前的 bbox。正确做法：每件**只下发一次** `--center`；全部下发完 → `pcb save` → `doc reload` → 统一复核一次。确有超差才按实测差值补第二次。不要在循环里靠残差推断。

### Q5. `pcb modify` 报不能同时改 rotation

`--center` 不能同时改 rotation。分两步：先 `pcb modify --rotation` / `--layer` patch，再单独 `--center`。连接器搬位脚本已经处理；手工时不要合并。

### Q6. `pcb list` 的 bbox 全是 0

没加 `--include-bbox`。所有几何复核都必须带这个参数；不带时 `if ctr is None: continue` 会跳过所有件，造出假 PASS（K39）。

### Q7. 打开工程报 `no document named or with uuid`

K32：目标文档属于另一个工程，前台停在别的工程。先 `project open --project-uuid <PROJ>`，并确认 `project info` 的 `context.projectUuid` 等于 MANIFEST；再 `doc switch <PCB>`。不要用 `doc open` 硬找。

### Q8. `--window` 报 `STALE_WINDOW`

K22/K33：桥的 `/eda-windows` 可能返回过期 id。从 `easyeda health` 的 `found.raw.windows[0].windowId` 取；或直接用 `--project <uuid>` 路由，避免 window churn。不要猜 id。

### Q9. EDA 读请求排队、`queued read unanswered`、写完读不到

K18/K20：先停掉所有后台渲染/并发读，只留一个进程；`pcb save` → `doc reload` → 单发一次读。不要在一个进程写、另一个进程同时 `getAllPrimitiveId`，那会把 `pendingRequests` 堆死。EDA 真卡死用 `python tools/eda_recover.py --recover`，重启后重新取 window id。

### Q10. `import-changes` 后 DRC 报 `Netlist Error: PCB and schematic netlist does not match`

先查 designator/uniqueId 是否一致、是否有重复 uniqueId。**不要用 `--sync-attrs` 去掩盖**；本流程默认不加 `--sync-attrs`。如果导入返回 `verified:true` 但 DRC 报错，停，按 §4.4 查 pad 网/位号，不要继续布线。

### Q11. `import-changes` 把器件挪了/位号变了

立即停。导入正常情况下不应移动已布局器件；`componentsBefore/After` 必须相等，`duplicateUniqueIds` 必须空。若变了，不要继续 `save` 覆盖备份；记录后交回。没有“一键 restore dump”的命令，备份只用于对照/重建。

### Q12. B10A-1 J4.11 到底是不是 RESET_N？

不是。现场备份 `B10A-1_ARGMAX_PCB.json` 的 J4.11 = `SPARE_11`，原理图 `pins_after` 也是 `SPARE_11`。旧报告里的 `RESET_N` 是更早的陈旧 dump。B10A-1 只允许 52 根（J3 50 + J4.50/51 2）。不要把 J4.11 改成 RESET_N，也不要把它当第 53 根。

### Q13. B10A-2 到底是 9 根还是 11 根？

**11 个引脚，9 个唯一网**。J3.50~58 九个脚，J2.50/51 两个脚；J3.57/58 与 J2.50/51 都是 `RESULT_IN2/3`。rip-up 只 rip 9 个网名，路由器的 `only.json` 也只放 9 个网名。按 11 个网去 rip 会重复/找不到网。

### Q14. `pcb rip-up` 报 locked / arc，清不掉

停。不要 `pcb track-lock --all --unlock`。只对确认属于本次受影响网的 track id 解锁：先用 `pcb track-list --net` 拿 id，再 `pcb track-lock --ids <id> --unlock`，记录 id。Arc 被 plan-apply 拒绝时，只能改 plan 绕开/换层，不能强行删 arc。

### Q15. `apply_plan.py` 能不能直接用？

不能。它写入前会 `pcb rip-up` 全板，清掉未受影响的铜。本任务只用 `pcb plan-apply`，并且先按网 rip。`apply_plan.py` 只适合“全板计划”。

### Q16. `plan-apply` 后旧铜还在，DRC 报 Track to Track 重叠

K56：`plan-apply` 只重写 plan 里的网，不删计划外旧铜。本流程已在 §5 按网 rip，理论上没有旧铜；如果还有，说明 rip 没清干净或 SPARE 旧铜没清。停，按 §5.3/§5.4 重新 rip，再 apply。不要用 `--passes` 硬压。

### Q17. `plan-apply` 报 `board does not match the plan … length ... vs ...`

K52：`rip-up` 后引擎状态旧，先 `pcb save` + `doc reload` 再 apply。若已 save/reload 仍报，检查 plan 的 `replace-nets` 是否包含所有 plan 网、layer-map 是否 6 层正确；不要重试 3 次以上。

### Q18. `plan-apply` 806 s 超时 / `connector did not respond`

K53：停。用 `tools/eda_recover.py --recover` 重启 EDA，重新取 window id，从最后一个已 save 的块继续；把块降到 10~15 网。不要盲目重放未确认的块。

### Q19. 路由器把没轮到的网全标 failed

K57：不是几何无解，是预算/排序。确认 `--w 2.0`、`--seed` 空数组、`--only` 生效、`--time` 足够；短网优先由路由器内部 `ROUTE_ORDER=short` 处理。若仍 failed，先看 `route_report` 是“没尝试”还是“尝试后失败”。没尝试就加时间重跑；尝试后失败才考虑定点重试。

### Q20. `verify_plan.py` 报 `ModuleNotFoundError: shapely`

用错 Python。必须 `C:\Users\Lenovo\AppData\Local\Programs\Python\Python310\python.exe`（已装 shapely 2.1.2）。不要用当前 shell 的 3.13。

### Q21. `verify_plan.py` 说 via-track 4.02 通过，但 EDA DRC 报 5.98 错

K51：真实规则 via↔track/via↔via/pad↔track 是 **5.98 mil**，track↔track 才是 4.02。旧校验器把 4.02 用在 via-track 会漏报。当前校验器应已用 `VIA_TRACK_CLR = 5.98`；若没有，先修再用，并以真实 DRC 为准。布线器 `ROUTE_PAD_INFLATE=14` 也是为此留余量（K54）。

### Q22. `pcb drc` 超时/一直不返回

DRC 需要 PCB 前台且 canvas 可重算。`doc switch <PCB>` 切前台，跑**一次** `--timeout 180`；超时就停，不要循环。后台/遮挡窗口永远跑不完。

### Q23. DRC JSON 的坐标/间距怎么是 0.59843？

raw 模式是 10 mil 单位；`--json` 已转真实 mil。用 `--json`，不要把 `0.59843` 当 0.6 mil 读；它是 5.98 mil。

### Q24. DRC 只剩其他网的 Connection Error，能算过吗？

本任务判据是：**整板 Clearance=0**，且**受影响信号网 Connection=0**。其他网未布线的 Connection 可以存在，但要记录；不能拿“总数很多”掩盖受影响网。GND / +5V / +VLED 的 Connection Error 属 F4 的用户电源铺铜范围，单独列出，不计入受影响信号网，也不要求 AI 去补电源。若整板 Clearance 有错，必须修到 0。B09A-12 的 `c_apply_summary` 里 Connection 180 包含 `FC_NW11`/`FC_WA_C2`/`FC_INDEX399_HI_N` 等非目标网和 GND/+5V/+VLED；这些不是 target 3 网，不要为了它们把整板重布；只要求 `FC2_ACC9`/`FC2_BUSY_N`/`RESET_N` 的 Connection=0。

### Q25. 原理图 `sch connect` 报端点被占 / `create failed!`

K21：不要在同一端点重试。先 `autoconnect --dry-run` 看方向；改用 `sch connect --direction up/down --offset 20` 换端点。仍失败就用 `sch disconnect --pin` 清旧 stub，或 `sch checkpoint` 回滚后重来。**任何写进 EDA 原理图的导线必须 dx==0 或 dy==0**；不要画 45° 斜线（K21 的根因）。这是原理图限制，不是 PCB 限制：PCB 走线允许 45°，但优先水平/竖直/45°（F3）。

### Q26. 原理图写入返回 `HOST_API_UNSUPPORTED`

V3 宿主不支持 `net_label`。停。不要用 netport/netflag 替换；那会改变网表类型。记录页/脚/命令，交回。

### Q27. 原理图脚有 NC 标志，connect 失败

先 `sch no-connect --designator Jx --pin n --clear`，再 `autoconnect`。不要直接 connect 带 NC 的脚。

### Q28. 保存原理图时提示有未保存改动/工程切换要 discard

先 `sch save`。不要用 `--allow-discard-unsaved`，除非你确认这些改动已经备份且可以丢。B10A-2 第一次失败就留下未保存的 J3.50~55；discard 会直接丢掉。

### Q29. 5 块端板要不要重新 import？

不要。搬位不改网名；B10A-1 的 J4.50/51 已经单独导入。对这 5 块板跑 `import-changes` 只会增加布局/位号风险。

### Q30. 仿真虚拟模型已经 PASS，能不能直接说实物通过？

不能。`current_full_compat_patch2_VIRTUAL_REWORK.json` 是虚拟目标，不是 EDA 实物网表。必须按 §9 重导 7 块板网表、重建模型、跑 16 向量；且三段都 PASS 才算。

### Q31. 仿真报告已经 16/16 PASS，能直接说“接缝通过/实物通过”吗？

不能。16/16 是**虚拟目标模型**上的 PASS，证明的是“22 处改名没有破坏逻辑网表”，不是“连接器搬位后接缝通了”。DUT 生成器把 35 个连接器全部 skip，网按名字全局合并；A/B 对照的 `DUT_BEFORE_patch2.v` 与 `DUT_AFTER_virtual.v` 字节级同 hash `1772f64c…`。接缝只能由 §2.3/§4 的焊盘级几何审计回答；实物还要真实 DRC。只有当前 EDA 重导网表后再跑 16 向量，且 `ALL 16 VECTORS: PASS`，才能报“实物后逻辑未坏”。

`tb_numeric_current.v` 的 nvec 上限 8，必须分 0~7、8~11、12~15 三段。截至 05:05，`REWORK_TARGET_SIM_20261203.log` 是 16/16 PASS（8/8 + 4/4 + 4/4），Errors 0。

### Q32. 用户另一个 EDA 窗口 `BM1746N1` 会不会被抢？

所有命令必须带 `--project <74CNN 工程 UUID>` / `--doc <目标 UUID>`；不要用全局前台/默认窗口。窗口 id 只从 74CNN 的 health 结果取。不要对 `BM1746N1` 发任何命令。

### Q33. 两个代理同时干活怎么办？

AGENTS E1/E6：任何时刻只允许一个代理占用 EDA。看到 `eda.lock` 活着、或另一个进程在跑 `step1/step2/route/apply`，等它退出；不要“只读一下”就并发。离线路由/仿真可以并发，但写 EDA 必须单写者。

### Q34. 板框/层数怎么又变成 2 层/没板框？

`pcb import-changes` 或某些操作可能重建板；每次写入后 `pcb dump` 复核 `copperLayers=6`、`partial` 不存在、`outline` 尺寸。若变了，停；不要用 `pcb outline-set` 随便补，先查是哪一步改的。

### Q35. 连接器焊盘 60/60 但 bbox 超出板框 19.65 mil，算不算错？

K45 的已知几何副作用：为了焊盘重合，layer2 连接器外壳轮廓会超出板框约 19.65 mil；焊盘本身在框内，真实 DRC Clearance=0。**不判 FAIL**，但要在日志注明。不要为了“外壳在框内”把焊盘又错开 59.7 mil。搬位后 4 GND / 4 +5V / 2 +VLED 与铺铜的连接由用户电源处理；AI 不铺铜，也不要求 AI 把电源 Connection 补成 0。

### Q36. 52 块板 DRC 没跑完，能否先宣布这 7 块完成？

不能。本任务只对 7 块板负责；7 块板自己的 DRC 必须 0。其他 45 块板的 DRC 是另一个任务，不要混在一起报“全系统通过”。

### Q37. B06 缺板会不会影响这 7 块？

B06 是独立阻塞，见 `B06_MISSING_BOARD_ISSUE_20261203.md`。本任务不碰 B06；7 块返工完成也不代表整机可工作。不要在 7 块板的报告里宣称 B06 已解决。

### Q38. 现场已经有 `phase_c_*.py` 脚本，能不能直接让它跑完？

先停，审计这三个脚本再决定。它们不是本手册生成的，存在以下风险：

- `phase_c_prep.py` 调 `project open --allow-discard-unsaved`。如果当前原理图页还有未保存改动，会被直接丢掉。跑之前必须先 `sch save` 所有相关页；不确定就改脚本去掉这个参数。
- `phase_c_route.py` 用 `--rip-max 6`，不是 `--no-rip`。它为了布通可能 rip **未受影响**的阻塞网，直接破坏别的铜。局部返工必须改成 `--no-rip`；如果已经跑过，先比对未受影响网的铜指纹，变了就停并恢复/重布。
- **B09A-12 的实测已经证明这个风险**：04:53 的 `c_plan_norm.json` 相对 `c_seed.json` 有 8 个非目标网被改/清空 —— `FC_IMAGE_LAST`、`FC_NEURON2`、`FC_RQ_SAT7` 从有铜变 0 线，`FC_RQ_SAT6`、`FC_RQ_SAT_POS`、`FC2_ACC12/13/15` 线数变化。`c_route_summary.json` 只报 target 3 网 43 lines/11 vias、target errors 0，但 `c_plan_delta.json` 是在被污染的整体 plan 上截出来的，**不能直接 apply**。B09A-12 必须按 §5~§7 用 `--no-rip` 重新路由；`c_plan_delta.json` 只能当参考，不能当成品。
- **更糟的是它已经 apply 过**：`c_apply_summary.json` 04:55:01 显示 3 网 43 lines/11 vias 已写入，`otherNetsIntact:true`，但真实 DRC **Clearance 7**；随后 04:55:25 又 rip 掉同一 3 网 43/11，`c_dump` 04:55:32 变成 tracks 1099/vias 200、target 3 网 0 铜。也就是说 B09A-12 现在处于“apply 失败后又清掉”的中间态；**不要相信 `c_apply_summary` 的 `ok:true`，必须从当前 `c_dump` 重新按 `--no-rip` 路由，并以重跑 DRC=0 为准**。
- **B09 可能用 `--no-rip` 布不通**：phase C 能“布通”3 网，是靠 rip 非目标阻塞网；用 `--no-rip` 时这 3 网可能直接 `failed`。如果 failed，**不要为了布通去 rip FC_IMAGE_LAST/FC_NEURON2/FC_RQ_SAT7 等非目标网**；停，写 `HANDOFF_BLOCKED.md`，报“B09 需要用户裁决局部重排/是否允许牺牲某网”。这是 F2/G1 的边界，不是继续硬压。
- **B09 的 `c_report.json` 会吓人**：它报 `routed 142 / failed 6`，是因为 `--seed` 把所有既有铜（142 网）都算进报告；6 个 failed 是 `FC_NW11`、`FC_WA_C2`、`FC_NEURON2`、`FC_IMAGE_LAST`、`FC_INDEX399_HI_N`、`FC_RQ_SAT7`，全是 seed/非目标网，不在 target 3 网内。`c_route_summary.json` 的 target 是 `nets 3 / failed [] / errors_target []`。不要拿 `c_report.failed 6` 当“target 布不通”。
- **B09 数量基线**：当前 `c_dump` 是 1099 tracks / 200 vias；phase C apply 后曾是 1142 / 211。若重布 3 网成功，最终应回到 **~1142 / ~211**（43 lines/11 vias 的增量）；多出很多说明旧铜没清干净或污染，少于 1099 说明误删了别的网。数量只作旁证，最终仍以 DRC + net-path 为准。
- `phase_c_apply.py` 按 20 网/块写入，且用 `doc open` 而不是 `doc switch`。B08 这种 99 网密集板按 K53 应降到 15 网/块；`doc open` 在跨工程时可能报 `no document named or with uuid`，应改用 `doc switch <PCB> --project <PROJ>`。

如果这三个脚本已经被执行过，不要假设结果有效：按 §2.5 重新读未受影响网的铜指纹；按 §5.3 复核受影响网是否 0 铜；按 §8 重跑真实 DRC。任何一步不符就停，不要继续叠加。

### Q39. `SEAM_FIT_PHYSICAL_20261203.json` 已经 40/40 全过，能不能直接当这 7 块搬位后的验收？

不能。它的时间戳是 **01:11**，早于 04:11~04:13 的 5 块端板搬位；它证明的是**搬位前模型**（当时连接器还在旧位置也能算 60/60，因为上下两板一起按旧位置算）。`SEAM_EDGE_AUDIT_20261203.json` 也是 01:41，同样早于搬位。搬位后必须重新从 EDA 读焊盘（`pcb list --include-bbox --include-pads` 或 `pcb dump`），按 §2.3 的 60/60 焊盘交集重算。**不要拿旧审计文件当“搬位后物理已通过”。**

### Q40. `apply_plan.py` 到底能不能用？

不能用于这 7 块板的局部返工。它在写入前会 `pcb rip-up` 全板（第 111 行附近），只适合“整板计划”；用它会把未受影响的铜全部清掉。必须用 `pcb plan-apply` 直接写过滤后的 plan（§7）。

### Q41. 能不能一边跑 40 个离线路由进程，一边 `plan-apply`？

不能。K55 实测：46 块板并行布线（40+ 进程）时 EDA 连接器会整体失联，`easyeda health` 的 windows 变空、`document.current` 超时。离线路由并发 **≤5**，留 15 核给 EDA；写入必须串行。正确节奏是“全部板离线 route/verify 完 → 再逐板串行 rip/apply/DRC”，不要边 route 边写。

### Q42. `ROUTE_ORDER=short` 和 `ROUTE_PASS0_EXPAND` 真的有用吗，还是玄学？

有用，且是 K57 的实测结论。这批板每块 116 个长连接器网，3500 mil 的边在空板上 `w=1.35` 要 22~41 s，`w=2.0` 只要 4~6 s；223~260 条边按旧配置 pass0 要 1 小时以上，`--time` 一到就把**没轮到**的网全标 failed。`ROUTE_ORDER=short` 让 171 mil 的短逃逸网先布（单网 0.2 s），`ROUTE_PASS0_EXPAND=250000` 让 pass0 失败只花几秒，`ROUTE_ITER_EXPAND=1000000,3000000,8000000` 只对真正待修的网逐级放开。三个都不要删。

### Q43. 仿真报告 16/16 PASS，为什么还不能说“连接器接缝通了”？

因为 DUT 生成器把**全部 35 个连接器都 skip**，网是按名字全局合并的；连接器在仿真模型里根本不是实例。虚拟验证做了严格 A/B：返工前 `DUT_BEFORE_patch2.v` 与返工后 `DUT_AFTER_virtual.v` 的 SHA256 完全相同，都是 `1772f64c2422212bf2ff8da8cfb65d32a56df2243570a6b1b05d254c58b9a563`（字节级一致）。

所以 16/16 只证明“22 处改名没有破坏逻辑网表”，**不证明**“J3/J4 搬位后 60 个焊盘真的对上”。接缝成立只能由 §2.3 的焊盘 60/60 + §4 的跨板接缝审计回答；实物还要 §8 的真实 DRC。三者不能互相替代。

实物返工后如果重生成 DUT，必须仍是 `1772f64c…`；变了说明你不只改了连接器/网名，立刻停并查。重跑 16 向量时也必须看 `ALL 16 VECTORS: PASS`，不要拿虚拟模型的结果冒充实物结果。

---

## 11. 停止条件与交付判据

### 11.1 每块板必须留下的文件

```text
work/<board>/
  g0_pcb_list.json
  g0_sch_pins.json
  g0_pcb_pads.json
  g0_tracks.json
  g0_vias.json
  g0_dump.json
  g0_copper.json
  g2_pre_import.json          # 仅 B10A
  g2_import.txt               # 仅 B10A
  g2_after_import.json        # 仅 B10A
  model_after_rip.json
  only.json
  seed_empty.json
  plan_raw.json
  plan_filtered.json
  route_report.json
  verify.json
  drc.json
  final_dump.json
  final_tracks.json
  final_vias.json
  HANDOFF_STATUS.json
```

`HANDOFF_BLOCKED.md`（任一停止条件触发时写，写完就停）：

```markdown
# BLOCKED: <board> / <stage>
- 触发条件：<§11.2 的哪一条>
- 最后一条已确认成功的命令：<命令 + 时间>
- 现场证据：<g0_*.json / rip / track-list / drc 文件路径>
- 未完成：<具体网/脚>
- 建议下一步：<“人工裁决 / 用 EDA checkpoint 恢复 / 重取窗口”，不要继续自动重试>
```

`HANDOFF_STATUS.json` 至少：

```json
{
  "board": "B05A-1",
  "stage": "route|apply|drc|done|blocked",
  "affected_nets": 51,
  "routed_nets": 51,
  "failed_nets": 0,
  "clearance_errors": 0,
  "affected_connection_errors": 0,
  "other_nets_unchanged": true,
  "connector_pads_60_60": true,
  "netlist_diff_ok": true,
  "timestamp": "2026-12-03T..."
}
```

### 11.2 立即停止的条件（任一）

- 第二个 EDA 写者 / `eda.lock` 活着。
- 工程/PCB/页 UUID 不匹配。
- 连接器 bbox 或焊盘 60/60 不通过。
- B10A 目标脚与 MANIFEST 不符。
- `import-changes` 器件数/位号/uniqueId 变化，或 `partial/apiTimedOut`。
- rip 后受影响网仍有 track/via。
- 路由 `failed != 0`，或 verify `errors != 0`。
- `plan-apply` 任何块失败/超时，或 dry-run 说其他网会变。
- DRC Clearance != 0，或受影响网 Connection != 0。
- 网表 diff 超出预期，或 16 向量任一段不是 `TB RESULT: PASS` / `Errors: 0`。
- 任何 `sch` 写返回 `HOST_API_UNSUPPORTED`，或 `pcb` 写返回 `STALE_WINDOW` 且重取 window 后仍失败。

### 11.3 每块板的最终 PASS 判据

| 项 | 判据 |
|---|---|
| 连接器几何 | J3/J4 或 J1/J2 的 bbox 中心与 MANIFEST 差 ≤0.01 mil；焊盘交集 60/60，最大偏差 ≤0.05 mil |
| 层 | J3/J1 L1，J4/J2 L2；不要同层 |
| 受影响网 | 每个网有铜、net-path 代表路径通过；无 failed |
| DRC | 整板 Clearance=0；受影响网 Connection=0 |
| 其他网 | track/via 指纹与 G0 一致；无未受影响网被 rip/改 |
| 板框 | `copperLayers=6`，`partial` 不存在，3937.008×3228.3465 |
| 网表 | 5 块搬位板 0 成员变化；B10A-1 2 增 2 减；B10A-2 11 增 11 减；B10A-3 9 增 9 减 |
| 仿真 | `ALL 16 VECTORS: PASS`，三段时间全 PASS |

### 11.4 最终报告必须区分

- **已执行**（有命令返回/文件）
- **已复核**（独立重读通过）
- **已验收**（DRC 0 + 网表 diff + 16 向量）
- **未完成**（failed/blocked 的具体网/脚）

不要把“import 返回 verified:true”写成“PCB 已验收”；不要把“虚拟 16/16”写成“实物/接缝通过”；不要把“7 块板完成”写成“整机可用”。

---

## 12. 建议的执行顺序（单板串行）

1. 等当前写者/仿真退出；`edalock status` 干净。
2. 读 MANIFEST，按板循环：
   - G0 预检（§2）→ 不过就 `HANDOFF_BLOCKED.md`，停。
   - 若连接器不对 → `step1 --dry` → `step1`；再 G0。
   - 若 B10A 网标/焊盘不对 → G1/G2 单脚修正；再 G0。
   - 记录受影响网当前铜量。
   - G3 按网 rip → 每个网 0 铜。
   - `pcb dump --include-copper` 出新模型。
   - G4 离线路由 9/51/99 网 → 过滤 → verify 0 error、0 failed。
   - G5 分块 15 网 plan-apply → save/reload → 网级验收。
   - G6 DRC → Clearance 0、受影响网 Connection 0。
   - 写 `HANDOFF_STATUS.json`。
3. 7 块板全部 DRC 通过后，G7 重导网表、重建模型、跑 16 向量。
4. 只有三段全 PASS，才写最终 `7BOARDS_REWORK_ACCEPTED.md`。

建议每块板硬超时 3 小时；超过就停并记录当前阶段。无人值守最怕“卡在一个网里不出来”，而不是“没布完”。

---

## 附 A. 关键文件索引

- 规则：`AGENTS.md`
- 7 块方案：`Simulation3/verification_20261201/DISPATCH_REWORK_FINAL_20261203.md`
- 机器清单：`Simulation3/verification_20261201/REWORK_MANIFEST_7BOARDS_20261203.json`
- 虚拟几何：`Simulation3/verification_20261201/rework_verify/REWORK_TARGET_GEOMETRY_20261203.json`
- 虚拟网表 diff：`Simulation3/verification_20261201/rework_verify/REWORK_NETLIST_DIFF_20261203.json`
- 虚拟 16 向量日志：`Simulation3/verification_20261201/rework_verify/REWORK_TARGET_SIM_20261203.log`
- 搬位脚本：`.work_b05r_route_20261202/rework/step1_move_conns.py`
- 原理图绑定脚本（旧，仅参考）：`.work_b05r_route_20261202/rework/step2_bind_nets.py`
- 原理图连接读取：`.work_b05r_route_20261202/rework/sch_conn.py`
- 路由器：`.work_b04r_route_20261202/scripts/router_neg18.py`
- 离线校验：`.work_b04r_route_20261202/scripts/verify_plan.py`
- 单写锁：`.work_b05r_route_20261202/edalock.py`
- EDA 恢复：`tools/eda_recover.py`
- 仿真复跑：`Simulation3/verification_20261201/run_16vec_sim.ps1`
- B06 独立问题：`Simulation3/verification_20261201/B06_MISSING_BOARD_ISSUE_20261203.md`

## 附 B. 当前证据哈希/时间（用于判断“谁更新”）

- `rework_move_summary.json`：5 份，04:11~04:13，全部 `ok:true`、60/60、worst 0.0。
- `B10A-1_import.txt`：04:32:12，`imported:true`、`verified:true`、`components 121→121`。
- `B10A-2_import.txt`：04:33:18，`imported:true`、`verified:true`、`components 55→55`。
- `B10A-3_import.txt`：04:34:04，`imported:true`、`verified:true`、`components 91→91`，带 `dialogLagged:true`。
- `REWORK_TARGET_SIM_20261203.log`：05:05 完成，`ALL 16 VECTORS: PASS`，16/16、Errors 0；虚拟目标模型，不是当前 EDA。
- `REWORK_VIRTUAL_VERIFY_VERDICT_20261203.md`：虚拟验证总报告，2026-12-03；`main 40/40`、`alt 33/40`、`alt_invalid_with_real_nets=0`、5 块搬位板 `51/51/99/3/52`、B10 22 处改名、16/16 PASS；明确 16 向量不检验连接器。
- `REWORK_BASELINE_20261203.json`：04:11 搬位前基线；不能当当前 EDA 现状。
- 5 块端板搬位备份：`.work_b05r_route_20261202/backup_pre_rework_20261203/`，5 个 `*_PCB.json`，04:11~4:13。

> 这些时间戳只用于判断“某份报告是不是在返工之后”。真正的验收仍以现场重读 + DRC + 网表 + 16 向量为准，不以任何报告自报的 PASS 为准。
