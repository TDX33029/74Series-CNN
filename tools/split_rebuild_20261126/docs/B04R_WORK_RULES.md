# B04R 重组工程 · 工作规范、流程与恢复手册

> 本文件是 B04 组重组（B04R）**当前唯一的工作手册**，用于上下文丢失、换会话、换代理后立即恢复状态。
> 历史文档、历史 DRC 结论只作参考；一切以本文件和 EDA 现场重新导出的数据为准。
>
> - 工程：`74CNN-BRD-1129`（备份工程）
> - project uuid：`f915e75a7ef6476a9362d994bfcd2727`
> - EDA：嘉立创 EDA 专业版 V4.1.105
> - 日期：2026-11-30
> - 当前范围：B04 组 11 块重组板；**布局已完成；B04-1 仅完成布线规划，未写任何铜**

---

## 0. 先看这里：当前状态一句话

B04 组已由原 6 块源板重组为 **11 块 100 × 82 mm 六层板**；原理图 11/11 验收通过；PCB 器件摆放 11/11 完成、保存、复核通过；旧 `B04-1_CONV1`～`B04-6_CONV1` 六块板已删除。当前工程 53 个 Board，B04R 11 块板已统一命名为 `B04R_CONV1-1`～`B04R_CONV1-11`，PCB/原理图文档分别加 `-PCB` / `-SCH` 后缀。

**2026-11-30 用户裁决后的定向修改（已完成）**：

- Board1 的 `R126/R135/R140/R146` 已连同**原理图/网表成员关系**迁到 Board2，不再是 Board1 的 PCB 孤立件；Board2 背面落位：`R126(3200,180)`、`R135(3200,312)`、`R140(3200,444)`、`R146(3260,444)`，分别贴近 `LED23/LED46/LED48/LED51`。
- Board1 的 `R127/R134/R141` 已从原理图、网表、PCB 全部删除（`R141` 原本是无引脚空件，`R127/R134` 是 `GND↔+5V` 假负载）。
- 修改后：Board1 **82 件**、Board2 **151 件**，全组 **663 件**（含 11 个 J1）。
- 最终实测：B1 `Clearance=0 / Connection=433`，B2 `Clearance=0 / Connection=624`，两板均 **无 Netlist Error**；J1 64/64 焊盘坐标一致，pin1 `GND` 在下方。
- 🚨 **`pcb import-changes` 会打乱已有器件坐标并重置 J1**：B1 实测导入后大量已有件被移、J1 从 `(107.5,1614.17)` 跑到板外；不要把它当作“纯同步”。正确顺序是：导入后立即 `pcb list --include-bbox` 逐件复核，再用 `place_b04r_bulk.py` 按计划整体回位；B2 导入后只修了 J1，其余 147 件未动。详见 7.22。

**尚未做**：B04-1 的实际铜箔走线、电源铺铜、最终 DRC 清零。`Connection Error` 是未布线飞线计数，属正常；`Clearance Error` 当前全部为 0。

**2026-11-30 新增**：B04-1 的**布线规划**已落到 `docs/B04R_B1_ROUTE_PLAN.md`、`B04R_B1_ROUTE_MAP.png`、`B04R_B1_ROUTE_NETS.csv`、`B04R_B1_ROUTE_PLAN.json`；当前 `routedLines=0`，未写任何铜。

---

## 1. 工程、窗口与工具（严禁混用）

### 1.1 两个 EDA 窗口

| 工程 | project uuid | 说明 |
|---|---|---|
| `74CNN-BRD-1129` | `f915e75a7ef6476a9362d994bfcd2727` | 本项目，B04R 工作目标 |
| `BM1746N1` | `9b188c4042f44cc19f6760862cdfeddd` | 用户另一窗口，**绝对不能操作、不能抢占** |

- 官方桥：`localhost:49620`（`easyeda-api` / 官方 skill）。
- 第三方 connector：`localhost:60832`（`easyeda-agent` / CLI）。
- 第三方 connector 的 `windowId` 每次重连都会变；真实 id 从 `easyeda health` 的 `found.raw.windows[0].windowId` 取，不要用桥里过期的 id。
- 官方桥裸 `POST /execute` 可能落到最后连接的 `BM1746N1`；必须用 `reconcile/br.py` 的 `br.ex()`，它按 project uuid 找窗口。
- 所有 CLI 命令带 `MSYS_NO_PATHCONV=1`（Git Bash 环境），并显式 `--project` / `--doc`，不许依赖前台焦点。

### 1.2 工具分工

| 工作 | 工具 |
|---|---|
| 原理图渲染 / 官方 API | 官方桥 + `easyeda-api` skill；`reconcile/render_group.py` |
| PCB 落地 / 摆件 / DRC | 第三方 CLI + `easyeda-agent` skill；`reconcile/land_b04r_fast.py`、`place_b04r_bulk.py` |
| 离线规划 / 装箱 / 校验 | Python 脚本，不碰 EDA，可并发 |
| 禁止 | `autoroute` 自动布线；任何自动布线命令；在用户 `BM1746N1` 窗口做任何写操作 |

---

## 2. 不可违反的硬约束

### 2.1 机械与层

- 每块板框 **100 × 82 mm = 3937.008 × 3228.3465 mil**，严格不许改；超过 100 mm 会额外收费。
- **六层板，六层全部走信号**；GND / +5V / +VLED 由用户铺铜/铺岛处理。
- 板框需要自己画；旧板框全错，允许重画，但尺寸必须是上述值。
- 无安装孔、无定位孔、无工艺边要求。
- PCB 坐标单位 **mil**；原理图坐标单位 **0.01 inch（10 mil）**，两者相差 10 倍，禁止直接把原理图坐标 ×10 当 PCB 坐标。

### 2.2 连接器

- 每板 **只放 1 个 64p（2×32）连接器 J1**，位于左短边，竖放 `rot=90`。
- **严禁新增任何外部连接器**；方案二（30p×2 正反排针互联）已被用户明确拒绝。
- 连接器 **带电源的一端朝下**：pin1 在板下边缘、net `GND`；`pin1 y=64.2`，`pin64 y=3164.2`。
- J1 bbox 实测 `x 5.00..210.00`、`y 0.90..3227.44`；64 个焊盘网络必须逐脚对照 `B04R_connmap.json`，未映射脚保持空网。
- 连接器对齐要按 **焊盘物理重合** 判，不能只看 bbox 中心；但 B04R 首板实际是单连接器，不存在正反成对，仍要保证电源端朝下与 64 脚正确。
- 板4 的 54 个信号脚已占满，第 55 个外部网按用户确认 **飞线**，不新增连接器。

### 2.3 原理图与网表

- 原理图使用 **网络标签（net label）**，不使用网络端口（port）；这是用户明确要求。
- 拆分不改变逻辑功能：**不丢器件、不改网络连接、不删 LED**；拆完必须能拼回原网表。
- 每块板的原理图、PCB、J1 必须属于同一块 Board；PCB 器件集合 = build 的 front + back + J1。
- 任何上游文件改动后，下游必须全跑：离线 gate → 渲染 → 网表验收 → PCB 落地 → 坐标复核 → DRC。禁止“只改一处、拿旧结论交差”。

### 2.4 PCB 布局

- **仅正面放 IC 和 LED；背面只放 LED 附属电阻、三极管、无锚点偏置/备用件。**
- 芯片全部正面，零重叠（含 DIP 塑料本体、焊盘铜箔）。
- 同层焊盘间距 ≥ 6 mil；跨层 SMD ↔ TH 焊盘/孔也要 ≥ 6 mil，不能只查同层。
- 芯片横放优先；必要时竖放。丝印重叠不用管；本体重叠、焊盘间隙、排针对齐、走线必须管。
- 布局完成后必须 `pcb save` → `doc reload` → `pcb list --include-bbox` 复核；`pcb list` 不加 `--include-bbox` 时 bbox 全 0，会假 PASS。

### 2.5 LED 规则

- 所有 LED 放每板 **最右侧**，纵向排列、`rot=0` 横放；一列放不下再向左侧起第二列。
- LED 从下往上分三组：**电源指示 → 控制线指示 → 数据线指示**；组与组之间留间距（单列 220 mil、双列 190 mil 是当前实现值）。
- 驱动件（Rled / Q / Rbase）与 LED 同 y 对齐，过孔最短；不能为了塞下而 y 平移，违反 C2。
- 用户明确说 **LED 优先级最低**：放不下可以任意处理，甚至删除；删除方式 = **PCB 不排列该 LED**，用户最后手动收尾，不需要改原理图/网表。
- LED 实际安装朝外，不影响布局。

### 2.6 布线分工

- **AI 只布信号线**。GND / +5V / +VLED 的铺铜、电源平面、过孔缝合由用户手动处理；AI 不铺铜、不做 power-plane、不 via-stitch、不给电源网造铜或过孔。
- 当前阶段 **B04 组已获准进入布线**；仍必须先出逐网计划并 dry-run，再按计划逐条写铜。
  用户已明确禁用官方自动布线；旧废弃铜必须清干净后再写。
- 布线前必须先有可复核的分层/优先级/端点表：`docs/B04R_B1_ROUTE_PLAN.md` + `B04R_B1_ROUTE_NETS.csv`；禁凭记忆直接下铜。
- **严禁自动布线**；逐网手工/脚本走线；难布网单网预算 10–15 分钟，超时标记“留待用户处理”，不许死磕。
- 走线优先水平/竖直/45°；其他角度仅在不得已时用，并在报告中说明理由。
- DRC 中电源网的 Connection Error 属用户负责范围，不判 AI 布线 FAIL。

### 2.7 布线执行口径（2026-12-01 起）

- 现场先盘点：`pcb track-list` + `pcb via-list`。旧试布线若 Clearance 非 0，按
  `primitiveId` 精确删除，`save` → `doc reload` 后复核 `tracks=0`，再重新写入。
- 离线计划必须逐网列 `lines` / `vias`，并明确 `failed` 网；计划用 `mil`、`y up`。
- 写入只用第三方 `easyeda pcb plan-apply`，且先 `--dry-run`：
  核对 `linesCreated`、`viasCreated`、`replaceNets`、`otherNetsIntact=true`。
- 正式写入后：`pcb save` → `doc reload` → `pcb track-list` / `pcb via-list` 复核数量 →
  `pcb drc`。判据：**Clearance=0**；Connection Error 只统计、不判失败。
- B1 基线：旧 677 条铜已清除，清后 DRC 为 `Clearance=0 / Connection=518`；
  定稿计划 131 网、3169 段、6 via，缺 10 个 Rbase 网。B2~B11 未开始。
- B1 计划写入结果要以 `b1_plan_apply.json` 的 `reconciled=true` 和现场
  `track-list`/`via-list` 双重复核为准，不能只看 CLI 退出码。
- 2026-12-01 首次 `plan-apply` 在写入第 **574/3169** 段时，`pcb.line.create`
  报 `connector did not respond / context canceled`；不是几何失败，是命令上下文被中断。
  随后的 `pcb.route.delete`（574 条）与 `pcb.save` 审计均为 True；但 `doc reload`
  后自动化窗口断开，最终 `tracks` 读回未完成。恢复窗口后第一件事是复核 `tracks=0`。

---

## 3. 当前 11 块板状态（2026-11-30）

### 3.1 名称

| 序 | EDA Board 名 | PCB 文档名 | 原理图文档名 |
|---:|---|---|---|
| 1 | `B04R_CONV1-1` | `B04R_CONV1-1-PCB` | `B04R_CONV1-1-SCH` |
| 2 | `B04R_CONV1-2` | `B04R_CONV1-2-PCB` | `B04R_CONV1-2-SCH` |
| 3 | `B04R_CONV1-3` | `B04R_CONV1-3-PCB` | `B04R_CONV1-3-SCH` |
| 4 | `B04R_CONV1-4` | `B04R_CONV1-4-PCB` | `B04R_CONV1-4-SCH` |
| 5 | `B04R_CONV1-5` | `B04R_CONV1-5-PCB` | `B04R_CONV1-5-SCH` |
| 6 | `B04R_CONV1-6` | `B04R_CONV1-6-PCB` | `B04R_CONV1-6-SCH` |
| 7 | `B04R_CONV1-7` | `B04R_CONV1-7-PCB` | `B04R_CONV1-7-SCH` |
| 8 | `B04R_CONV1-8` | `B04R_CONV1-8-PCB` | `B04R_CONV1-8-SCH` |
| 9 | `B04R_CONV1-9` | `B04R_CONV1-9-PCB` | `B04R_CONV1-9-SCH` |
| 10 | `B04R_CONV1-10` | `B04R_CONV1-10-PCB` | `B04R_CONV1-10-SCH` |
| 11 | `B04R_CONV1-11` | `B04R_CONV1-11-PCB` | `B04R_CONV1-11-SCH` |

原理图页名统一为 `P1`。用户只要求“板子有名字”；当前采用“组名-序号”口径，若后续要改成功能名，需三件套一起改，不能只改 Board 名。

### 3.2 器件与 DRC

| 板 | 器件总数 | IC | LED | 背面件 | J1 已映射脚 | DRC Connection | DRC Clearance |
|---|---:|---:|---:|---:|---:|---:|---:|
| B04R_CONV1-1 | 82 | 17 | 16 | 48 | 40 | 433 | 0 |
| B04R_CONV1-2 | 151 | 16 | 37 | 97 | 55 | 624 | 0 |
| B04R_CONV1-3 | 42 | 9 | 8 | 24 | 43 | 275 | 0 |
| B04R_CONV1-4 | 29 | 16 | 3 | 9 | 64 | 399 | 0 |
| B04R_CONV1-5 | 22 | 17 | 1 | 3 | 57 | 402 | 0 |
| B04R_CONV1-6 | 49 | 7 | 10 | 31 | 31 | 240 | 0 |
| B04R_CONV1-7 | 22 | 17 | 1 | 3 | 49 | 314 | 0 |
| B04R_CONV1-8 | 113 | 16 | 24 | 72 | 40 | 495 | 0 |
| B04R_CONV1-9 | 51 | 14 | 9 | 27 | 40 | 345 | 0 |
| B04R_CONV1-10 | 50 | 9 | 10 | 30 | 31 | 226 | 0 |
| B04R_CONV1-11 | 52 | 23 | 7 | 21 | 42 | 449 | 0 |

合计 **663 件**（含 11 个 J1；2026-11-30 定向删除 3 个假负载/空件后由 666 减为 663）。Connection Error 是未布线飞线计数，不是布线失败。

### 3.3 LED 三组计数

| 板 | 电源/控制/数据 | 备注 |
|---|---|---|
| B04R_CONV1-1 | 0 / 7 / 9 | 无电源指示 |
| B04R_CONV1-2 | 7 / 5 / 25 | 双列；其中电源指示 4 颗（LED23/46/48/51），同 y 带另有 3 颗控制/数据 |
| B04R_CONV1-3 | 0 / 4 / 4 | |
| B04R_CONV1-4 | 0 / 0 / 3 | 仅数据 |
| B04R_CONV1-5 | 0 / 1 / 0 | 仅控制 |
| B04R_CONV1-6 | 0 / 1 / 9 | |
| B04R_CONV1-7 | 0 / 1 / 0 | 仅控制 |
| B04R_CONV1-8 | 0 / 23 / 1 | 双列，控制为主 |
| B04R_CONV1-9 | 0 / 5 / 4 | |
| B04R_CONV1-10 | 0 / 8 / 2 | |
| B04R_CONV1-11 | 0 / 0 / 7 | 仅数据 |

### 3.4 B04-1 布线规划状态（2026-11-30）

| 项 | 值 |
|---|---|
| 状态 | **PLANNING ONLY**，`routedLines=0`，未写铜 |
| 网络 | 150：电源 3、J1 30（pin40 不布）、IC 内部 69、LED/驱动本地 48 |
| AI 应布信号 | 146 网；131 网 0 via、16 网 1 via，预计 16 个过孔 |
| 层分配 | L1 19、L2 48、L15 16、L16 21、L17 21、L18 21、电源 3、NO-ROUTE 1 |
| 可布性 | `pcb routability` 112/112 SMD，0 trapped |
| 文档 | `docs/B04R_B1_ROUTE_PLAN.md`、`B04R_B1_ROUTE_MAP.png`、`B04R_B1_ROUTE_NETS.csv`、`B04R_B1_ROUTE_PLAN.json` |

---

## 4. 标准作业流程（B04R 已验证）

### 4.1 准备与定位

```powershell
cd D:\Document\tempPrj\74Series-CNN
easyeda health
easyeda project open --project-uuid f915e75a7ef6476a9362d994bfcd2727 --allow-discard-unsaved --skip-version-check
easyeda board list --project f915e75a7ef6476a9362d994bfcd2727
```

- 先确认 `easyeda health` 的 live window 是 `74CNN-BRD-1129`，不是 `BM1746N1`。
- `doc ls` 可列 PCB + 原理图页；`--doc <uuid>` 报 `no document named or with uuid` 时，先 `project open`（K32）。
- 写操作显式 `--doc` / `--project`；不要依赖“当前前台”。

> 🚨 **禁止重跑 `reconcile/plan_b04_r.py` 来“重新规划”已验收的 11 板**：它的 `best_bisect` 分组不稳定，2026-11-30 实测重跑会把 Board1 变成 37 LED、Board2 16 LED、Board3 外部网 57，整体 `可行=False`，与已验收状态完全不同。当前唯一事实源是 `.work/auth/B04R_build.json` + `B04R_connmap.json` 的定稿；小范围改板用定向脚本 + 手动重渲染，不重跑总规划器。

### 4.2 原理图（已完成，11/11 PASS）

```powershell
python -I reconcile/render_group.py --group B04R_CONV1 --board N
python -I reconcile/accept_group.py --group B04R_CONV1 --board N
```

验收口径：器件集合一致；`missC=0 extraC=0 missP=0 split=0 merge=0 jbad=0 junk=0`；网表 net 数与 build 一致。B04R 11 板编号见 `B04R_build.json`。

### 4.3 PCB 落地（单板完整流程）

```powershell
easyeda doc open <pcbUuid> --project f915e75a7ef6476a9362d994bfcd2727
python -I reconcile/land_b04r_fast.py --board N
```

该脚本内部固定顺序：

1. 打开 PCB；
2. `pcb outline-set` → `[[0,0],[3937.008,0],[3937.008,3228.346],[0,3228.346]]`；
3. `pcb stackup set --layers 6 --signal 15..18`；
4. `pcb import-changes`；
5. **删除无网 J1**，再 `import-changes` 一次，让 J1 带网重建；
6. `pcb list --include-bbox` 落盘；
7. 批量摆件；
8. `pcb save` → `doc reload` → `pcb list` / `pcb dump` 复核。

关键注意：

- 首次 `import-changes` 的 J1 焊盘网络为空；必须删 J1 再导入一次。`B04R_CONV1-4` 实测 `componentsAfter=29→删J1→28→再导入29`。
- 板框没画时 `pcb dump` 的 `partial` 字段会出现；六层看 `copperLayers==6`。
- `pcb dump` 顶层就是 `components`，没有 `result` 包裹；`pcb stackup get` 不是有效子命令。
- 连接器/器件放置用 `pcb modify --center` 语义是 **bbox 中心**；但 `pcb list` 会读陈旧 bbox，必须每件只下一次，全部下完 → `doc reload` → 统一复核。不要在同一循环里边读边改。

### 4.4 批量摆件

```powershell
python -I reconcile/place_b04r_bulk.py --board 1
python -I reconcile/place_b04r_bulk.py --board 2 --only R126,R135,R140,R146,J1
```

- 原理：一次官方桥调用里按 `primitiveId` 逐件设 rotation/layer，再用 `pcb_Primitive.getPrimitivesBBox([id])` 取真实 bbox 中心，算 anchor 偏移，最后把 anchor 设到“目标中心 − 偏移”。
- 优点：绕开 `pcb list` 陈旧 bbox 与 CLI 逐件挂死；147 件约 2 分钟。
- 应用后必须 `save` → `reload` → `list --include-bbox`，逐件 bbox 中心与计划差 ≤ 2 mil。

### 4.5 验收

```powershell
python -I reconcile/drc_b04r.py <pcbUuid>
python -I reconcile/drc_b04r_all.py
```

- 必须用 `drc_b04r.py` / `drc_b04r_all.py`，它们走 `br.ex` 锁项目窗口；不要用 `tools/eda_drc.py` / 裸 `bridge_run.py`，否则会跑到 `BM1746N1`。
- 判据：`Clearance Error = 0`；`Connection Error` 只作为未布线计数记录。
- 还要独立核：板框尺寸、`copperLayers=6`、J1 64 焊盘/网络、器件数、bbox 偏差、同层/跨层焊盘间距、LED 三组与驱动件同 y。

### 4.6 删旧板

```powershell
easyeda board delete --name B04-1_CONV1 --no-tree-refresh
```

- 删除会连带绑定原理图 + PCB；只在全部验收通过后做。
- 旧 B04 六板已于 2026-11-29 删除；当前 `board list` 总数 53。
- `deleteBoard` / `modifyBoardName` 传 **板名**，不是 uuid（K7）。

---

## 5. 无锚点电阻 / “意义不明”器件处理

### 5.1 Board1 右上角 7 个电阻（2026-11-30 已按用户裁决处理）

原 `plan_b04r_all.py` 的 `extra` 规则把 `anchor_led=None` 的背面件统一堆到单列板右上角。Board1 的 7 个都属于 Board1 原理图/网表，**不能只挪 PCB**；本次已改成“原理图/网表成员关系 + PCB 器件”一起迁移/删除：

| 位号 | 原 ref | 网络语义 | 最终处置 |
|---|---|---|---|
| R126 | B04-1 RP1 | `+5V → LEDPWR_A` 1k 上拉 | **移到 Board2**，背面 `(3200,180)`，贴近 `LED23` |
| R135 | B04-4 RP1 | `+5V → LEDPWR_A` 1k 上拉 | **移到 Board2**，背面 `(3200,312)`，贴近 `LED46` |
| R140 | B04-5 RP1 | `+5V → LEDPWR_A` 1k 上拉 | **移到 Board2**，背面 `(3200,444)`，贴近 `LED48` |
| R146 | B04-6 RP1 | `+5V → LEDPWR_A` 1k 上拉 | **移到 Board2**，背面 `(3260,444)`，贴近 `LED51` |
| R127 | B04-2 RP1 | `GND ↔ +5V` 1k 假负载 | **删除**（原理图/网表/PCB 均移除） |
| R134 | B04-3 RP1 | `GND ↔ +5V` 1k 假负载 | **删除**（原理图/网表/PCB 均移除） |
| R141 | B04-6 R1 | 无引脚空件/备用 | **删除**（原理图/网表/PCB 均移除） |

- 4 个上拉与 Board2 的 4 颗电源指示 LED（`LED23/LED46/LED48/LED51`，阳极 `LEDPWR_A`）同网络；放到对应 LED 右侧背面走廊，`x=3200/3260`、`rot90`、`layer2`，焊盘到正面 LED/其他铜皮实测 DRC 无 Clearance。
- Board1 保留 `J1 pin40 = LEDPWR_A` 作为跨板总线标签；移走 4 个后 Board1 本地无该网成员，但网表仍有 J1 pin40，`check_b04r_protel` 通过，B1 DRC 无 Netlist Error。
- 删除 3 个后 Board1 从 89 → **82 件**；Board2 从 147 → **151 件**；全组 666 → **663 件**。
- 最终 B1 `Clearance=0 / Connection=433`、B2 `Clearance=0 / Connection=624`；B1/B2 均无 Netlist Error，J1 64/64 焊盘坐标一致。
- 同类未处理件：Board2 `R82/R77/R79`（左侧 x244 备用列；R77/R79 与 R81/R83 并联、R82 与 R78 并联）、Board6 `Q62`（与 Q65 并联，原在右上）。它们不是 Board1 那一簇，**未确认是否无功能，暂未动**；若用户确认“全部清掉”，按同样原则逐个处理，不能跨板。

### 5.2 处理原则

1. 先判断器件属于哪块板的原理图/网表；**不能跨板移动 PCB 器件**。
2. 有 LED 锚点的驱动件必须跟 LED 同 y；无锚点的偏置/备用件可放在连接器附近的专用竖列，并保持 ≥6 mil。
3. 删除任何器件前必须确认它是否在网表中承担功能；空脚/假负载可 DNP，但需用户确认。
4. 只移动 PCB 不改变网表；如果必须改原理图，重新走 gate → 渲染 → 网表验收。

---

## 6. 关键文件与脚本

| 路径 | 用途 |
|---|---|
| `.work/auth/split_projects.json` | 11 板 uuid、状态、命名、落地标记 |
| `.work/auth/B04R_build.json` | 11 板 front/back/nets/power/external |
| `.work/auth/B04R_connmap.json` | J1 pin→net |
| `.work/auth/B04R_CONV1_pcb_b1.json` … `b11.json` | 各板最终摆放计划 |
| `.work/auth/B04R_FINAL_VERIFY.json` | 11 板最终复核汇总 |
| `.work/auth/B04R_DRC.json` | 11 板真实 DRC 分类计数 |
| `.work/auth/bN_pcb_list_after.json` / `bN_dump.json` | 逐板原始坐标与几何 |
| `reconcile/plan_b04r_all.py` | 11 板总规划器（extra 逻辑是 Board1 电阻簇根因） |
| `reconcile/render_group.py` | 原理图渲染（官方桥） |
| `reconcile/accept_group.py` | 原理图/网表验收 |
| `reconcile/land_b04r_fast.py` | 单板 PCB 完整落地 |
| `reconcile/place_b04r_bulk.py` | 批量摆件（推荐） |
| `reconcile/drc_b04r.py` / `drc_b04r_all.py` | 项目窗口内真实 DRC |
| `docs/B04R_WORK_RULES.md` | 本文件 |
| `docs/B04R_PCB_LAYOUT_ALL.md` | 11 板摆放验收记录 |

---

## 7. 已踩坑 / 禁止重试

1. **不要用裸 `bridge_run.py` / `/execute`**：会落到 `BM1746N1`；必须 `br.ex()`。
2. **`dmt_SelectControl.openDocument` / `getCurrentDocumentUuid` 不存在**（V4.1.105）；用 CLI `doc open/switch`。
3. **`pcb list` 不加 `--include-bbox`**：bbox 全 0，复核脚本会跳过所有件，假 PASS。
4. **`pcb modify --center` 是 bbox 中心**，不是 anchor；每件只下一次，全部下完 reload 再复核。
5. **连接器对齐不能只判 bbox 中心**；B04R 单连接器虽无正反成对，但电源端朝下、64 脚网络必须逐脚核。
6. **`sch_PrimitiveWire.create` 只接受水平/垂直**；45° 斜线必失败，且该脚会从网表消失。任何导线 `dx==0 || dy==0`。
7. **批量 `createNetLabel` 会 HTTP 500 静默回滚**；一次一个。
8. **`clear` 单轮会漏删**；必须多轮直到 `left==0`，`get()` 返回 null 的 id 也要删。
9. **不要用 `getState_Points()` 批量删线**；只能按自己返回的 primitiveId 精确删；误删就整板 clear + 重渲染，不要修补。
10. **`easyeda board new` 在 V4.1.105 常失败**；建板走官方桥 `DMT_Board.createBoard()`。
11. **`project create` 必须带 `--open`**，否则静默失败。
12. **`doc open <schematicUuid>` 失败** 时：`s` 是 schematic 文档 uuid，`pg` 是页 uuid；`doc open` 要页 uuid（`pg`），CLI 列表里 schematic 页名可能是 `P1`。
13. **`board rename` 只改 Board 名，不改 PCB/SCH 文档名**；文档名用官方 API `dmt_Pcb.modifyPcbName` / `dmt_Schematic.modifySchematicName`，且 PCB 最好先打开；改名后 `get...Info` 可能短暂返回旧名，等 1–2 秒或再读一次。
14. **`import-changes` 首次 J1 无网**：删 J1 再导入一次。
15. **`--center` 不能同时改 rotation**：先 patch，再 center；B04R 批量器已处理。
16. **连接器/器件 anchor 与 bbox 中心有偏移**；背面件有镜像偏移；坐标复核必须用 bbox 中心。
17. **跨层 SMD ↔ TH 焊盘短路**：只查同层不够；离线逐焊盘 ≥6 mil，真实 DRC 为准。
18. **坏库器件会让 EDA 宿主僵死**：批量 create 前逐件 `lib_Device.get()` 预检；坏 uuid 排除。
19. **批量 create 必须 `await toAsync().done()`**，否则位号被覆盖、同坐标双份。
20. **`modifyBoardName` 在部分工程会 `ok=false`**；本工程 `board rename` 已实测可用。失败时不要死磕，改用官方 API 或保留默认名并在 `split_projects.json` 记录。
21. **`pcb snapshot` 当前可能 exit 1**（快照未落盘）；以 `pcb list --include-bbox` / `pcb dump` 为准确认，不要因截图失败否定布局。
22. **🚨 `pcb import-changes` 不是“只补新增/删除器件”的纯同步**：B1 实测导入后大量已有器件被搬到原理图对应位置（J1 从 `(107.5,1614.17)` 跑到 `(1908,-434)`、旋转从 90 变 0，27 件以上偏移），并留下 60 个 `SMD Pad to TH Pad` Clearance。导入后必须：
    - 立即 `pcb list --include-bbox` 与导入前快照逐件比对（容差 2 mil）；
    - 一旦有偏移，用 `place_b04r_bulk.py --board N` 按计划坐标**整板回位**，不能只回个别件；
    - 连接器要单独复核 rotation/layer/bbox 中心，`import-changes` 会把 J1 当普通件重放；
    - 全部回位后再 `doc reload` + DRC，直到 `Clearance=0` 且无 Netlist Error。
23. **🚨 `pcb add-component` 在本工程会失败**：即使 device/library uuid 从 `sch list --include-device-identity` 取到，仍报 `Failed to place the component footprint on the PCB`（`[object Object]`）。当前可行路径是 `pcb import-changes` 补件 → 立即按 7.22 复核/回位；不要反复重试 `add-component`。

---

## 8. 子代理与并发纪律

- **任何时刻只允许一个代理占用 EDA**；两个代理同时操作会串焦点、串网表、静默丢改动。
- **一块板 = 一个全新子代理**；干完即结束。严禁用 SendMessage 给同一代理不断追加新板。
- 离线规划 / 仿真可并发（不碰 EDA）。
- 主控必须 **现场独立复核**，绝不采信子代理自报的 Clearance / DRC 数字。
- 子代理落地前确认 `pcb_bN.json` 的 mtime 不晚于本次作业开始时间；若装箱已变更，停手重派。
- 每个子代理产物必须可独立复核：原始 DRC 输出留档，不只看结论。

---

## 9. 恢复检查清单（新会话第一步）

1. 读本文件。
2. `easyeda health` → 取 live window，确认项目是 `74CNN-BRD-1129`。
3. `project open --project-uuid f915e75a7ef6476a9362d994bfcd2727`。
4. `board list` → 应看到 `B04R_CONV1-1`～`B04R_CONV1-11`；PCB/SCH 名带 `-PCB` / `-SCH`。
5. 读 `.work/auth/split_projects.json` 核对 11 板 uuid、`pcb_landed`。
6. 任选目标板 `doc open <p>` → `pcb list --include-bbox`，确认器件数与计划一致。
7. 改任何东西前先备份 `pcb_bN.json` / `split_projects.json`。
8. 改完必须 `save` → `reload` → `list --include-bbox` → `drc_b04r.py`，缺一不可。
9. 不操作 `BM1746N1`；不使用 `autoroute`。

---

## 10. 当前未完成 / 待用户确认

- 全部 11 板仅摆放，**未布线**；等用户检查布局后再进入 layout。
- Board1 的 7 个电阻已按用户裁决处理完毕：4 个上拉移到 Board2、3 个无用件删除；Board1 保留 `J1 pin40 = LEDPWR_A` 作为跨板标签，当前 B1 本地无该网成员（网表/DRC 已验证通过）。
- Board2 `R82/R77/R79`、Board6 `Q62` 是同类无锚点件，当前在备用位/原右上，未移动；是否要按 Board1 方式整理待确认。
- 板名当前用 `B04R_CONV1-N`；若用户要功能名，需 Board + PCB + SCH 一起改。

---

## 11. 变更记录

| 日期 | 变更 |
|---|---|
| 2026-11-29 | 11 板 PCB 摆放完成；旧 B04 六板删除 |
| 2026-11-30 | 11 板统一命名（Board/PCB/SCH）；Board1 右上 7 个电阻移至 J1 左侧竖列，DRC 复核 Clearance=0；本手册建立 |
| 2026-11-30 | 按用户裁决：R126/R135/R140/R146 迁到 Board2（贴近 LED23/46/48/51），R127/R134/R141 删除；B1 82 件、B2 151 件、全组 663 件；B1/B2 DRC Clearance=0 且无 Netlist Error；J1 64/64 对齐。补充 `import-changes` 打乱坐标的坑 |

---

## 12. B05~B13 独立工程重建状态（2026-11-30）

### 12.1 工程与板数

| 组 | 新工程 | project uuid | 板数 | 原理图 | PCB 摆放 | DRC |
|---|---|---|---:|---|---|---|
| B05 | B05R_POOL1 | 2a6c04d9a5634c1a9af943051daac1b3 | 4 | 4/4 PASS | 115/50/13/136 件 | 0 Clearance |
| B06 | B06R_CONV2 | e454e80a3103434389e53635d4a89db0 | 10 | 10/10 PASS | 50/98/38/69/67/46/45/62/95/95 件 | 0 Clearance |
| B07 | B07R_POOL2 | 78a055e2e4a14292a593ca57aec5a066 | 4 | 4/4 PASS | 115/50/13/136 件 | 0 Clearance |
| B08 | B08R_FC1 | 197637d5cdfa4d5cbfd230d61ead03b7 | 12 | 12/12 PASS | 102/14/38/76/45/78/49/59/37/76/2/98 件 | 0 Clearance |
| B09 | B09R_FC2 | dd45b3642e5d47e3ac763f4cfff3b711 | 12 | 12/12 PASS | 14/102/84/30/62/60/40/71/72/38/10/101 件 | 0 Clearance |
| B10 | B10R_ARGMAX | 5e8116b7091c4a7cbbeb685238d0ff3b | 4 | 4/4 PASS | 123/55/90/82 件 | 0 Clearance |
| B11 | B11R_BUSFAB | 1280b578b1764ed987a11a369caad9d0 | 2 | 2/2 PASS | 97/94 件 | 0 Clearance |
| B12 | B12R_HOSTIO | c8fb07f236fb4247a91d681f1a78a82b | 3 | 3/3 PASS | 128/96/104 件 | 0 Clearance |
| B13 | B13R_LUT | 1f41cbba8b964c2b97d2969fc425e874 | 1 | 1/1 PASS | 108 件（含 4 连接器） | 0 Clearance |

合计 **52 块板**；每板板框 3937.008 × 3228.346 mil，`copperLayers=6`，信号层 15/16/17/18；每板 4 个 30p×2 连接器，上下两对、正反成对。

### 12.2 板名与文档定位（2026-11-30 已全部命名）

**52/52 已按装配顺序命名，三件套同名：**

| 对象 | 命名 | 示例 |
|---|---|---|
| Board | `BxxA-N_模块` | `B06A-3_CONV2` |
| 原理图文档 | `BxxA-N_模块_SCH` | `B06A-3_CONV2_SCH` |
| PCB 文档 | `BxxA-N_模块_PCB` | `B06A-3_CONV2_PCB` |

- 装配顺序与逐板对照表：`docs/BOARD_ASSEMBLY_ORDER.md`。
- 原理图**图页**仍是 `P1`：V4.1.105 的 `modifySchematicPageName` 和 CLI `sch page-rename` 都被宿主拒绝；原理图**文档名**可改。
- **改名必须在目标工程有活动文档**：没有活动文档时 `dmt_Board.modifyBoardName` / `dmt_Pcb.modifyPcbName` 返回 false，`mutationContextAvailable=false`。正确顺序：`project open --window` → `doc open <pcbUuid>` → 改名。B05 当初能改成功就是因为有活动页。
- **不要在要改名的原理图自身处于前台时改该原理图文档名**，会返回 false；先开一张 PCB 或别的文档再改。
- `split_projects.json` 的 `s` 字段部分组是 `?`；原理图文档 uuid 要用 `sch pages` 的 `pages[].parentSchematicUuid` 反查（脚本已处理）。
- 定位仍以 `split_projects.json` 的 `pg`（原理图 pageUuid）/ `p`（pcbUuid）为唯一事实，板名/文档名用于人眼装配。
- 重命名脚本：`reconcile/fix_board_names.py`（Board+PCB）、`reconcile/rename_schematic_docs.py`（原理图文档）、`reconcile/audit_board_names.py`（只读复核，`--update` 回写）。
- 新建工程默认自带 `PCB1/P1`，直接登记为该组第 1 块板，再从第 2 块开始 `board new`；`project create --open` 后第一次 `board new` 常报 `createPcb host returned nothing`，等 12~15 秒重试。

### 12.3 本轮落地后手工纠偏（重要，布局 JSON 仍是原计划坐标）

离线 `pad_templates` 对个别 DIP 通孔焊盘覆盖不全，落地后真实 DRC 出现 SMD↔TH 0mil；以下器件在 EDA 内手工移位，**实际坐标以 EDA 为准**，`pcb_bN.json` 未回写这些例外：

| 板 | 器件 | 处理 |
|---|---|---|
| B06-8 | R512 | 移到 (1251.5, 2200)，避开 U8019/U8020/U8018 通孔 |
| B06-10 | R639 | 移到 (600, 2200)，避开 U8006 通孔 |
| B08-1 | R306 | 移到 (900, 2200) |
| B08-6 | R221 | 移到 (900, 2200) |
| B08-7 | Q603 / R603 / R625 | 移到 (900/1050/1200, 2300)，避开 U9099 |
| B11-2 | R303 | 移到 (900, 2200)，避开 U12010 |
| B12-1 | Q202/Q203/R10003/R10005/R10007/R10009/R10011/R10013/R10015/R10021 | 保持原 x，y 统一移到 2200，避开 U10001/U10002 焊盘 |

这些件不是 LED 驱动件，移位不影响 C2；但若后续重新执行 `land_group_fast.py`，会把它们按旧 JSON 放回冲突位，**重跑后必须重做本表纠偏并重新 DRC**。

### 12.4 已知结构性例外

- B05-1 驱动件远置 4/72 = 5.6%（V9 阈值 5%，仅此板超）；原因是 25 颗 LED 单列 + 底部连接器带 + Q 高 125 > LED 节距 122，属几何结构性冲突。
- 其余单列板 V9 均为 0 或 ≤5%；双列板第 2 列 LED 在 x=185，驱动件天然远置，按 K36 不适用 V9。
- B10-2 装箱日志曾打印「IC 右界 3094 / 装不下」，但最终布局与 `verify_layout` V1~V9 PASS，已按 PASS 处理；若用户目视发现右侧拥挤，优先检查该板。

### 12.5 下一步

1. 52 块板全部仅摆放，**未布线**；等用户逐板目视检查。
2. 布线一律第三方 `easyeda` CLI 手工/脚本，不调用官方 autoroute。
3. GND/+5V 由用户铺铜；AI 不铺铜、不做电源平面。
4. 任何布局重跑后，必须重做 12.3 纠偏 + 12 板 DRC，缺一不可。
