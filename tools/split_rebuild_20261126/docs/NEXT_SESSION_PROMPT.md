# 新对话开工提示词（B05～B10 连接器纠正 → 布线 → 铺铜）

> 直接把本文件全文作为新对话的第一条消息发出。
> 上一个对话已完成 B05 全流程验证通过（原理图 + PCB 双侧焊盘级），本文件把可复用的
> 机制、路径、判据全部写死，避免重走弯路。

---

## 任务（按顺序，不许跳步）

### 任务 1：纠正 B05～B10 全部 60p 连接器（原理图 + PCB 双侧）

- 范围：`B05A_POOL1`(4) `B06A_CONV2`(10) `B07A_POOL2`(4) `B08A_FC1`(12) `B09A_FC2`(12)
  `B10A_ARGMAX`(4)，共 **46 块板**，每板 2～4 个 60p 连接器。
- **B06 此前被跳过，先只读确认它的真实状态**（原理图连接器网、PCB 焊盘网、板在不在），
  不要假设它是好的；确认后按同一流程整改。
- 判据不是"看起来改了"，而是：
  1. **原理图**：`easyeda sch netlist` 导出后逐脚比 `pinInfoMap[脚].net`，不一致必须 **0**（含"应为空"的脚）。
  2. **PCB**：第 N 块**反面**焊盘坐标集合 == 第 N+1 块**正面**焊盘坐标集合，且同坐标网名相同。
- B05 已达标，**不要重做 B05**，只把它当参照/回归基线。

### 任务 2：离线高并发 layout（规划）+ 仿真规划，整组完成后统一落板

- CPU 现在没有别的任务，**离线规划/布线可占满所有核心**；只有 EDA 写入必须串行（单写锁）。
- 顺序：`pcb dump`（每板，串行读）→ 离线布线（并发）→ `verify_plan` 0 clearance → 整组计划齐了
  → **统一串行写板** → 每板 `pcb drc`。
- 落板后再做仿真规划（按组，与写入解耦）。

### 任务 3：全部组完成后处理难网（>95% 成功率）

- 允许**微调除 60p/64p 排针和 LED 以外**的所有器件位置（IC、Q、R）。
- 排针（60p/64p）与 LED **位置锁死**，不许动——它们是板间咬合与 C2 约束的基准。
- 目标是每板布通率 **≥95%**；达不到的网按 F2 单网 10～15 分钟预算留档交用户，不许硬压出间距违规。

### 任务 4：铺铜

- 信号线全部验收（Clearance=0）之后才铺。
- 层分配固定：**L1 GND / L2 +5V / L15 GND / L16 +5V / L17 GND / L18 +VLED**（GND 三层、+5V 两层、VLED 一层）。
- 孤岛用过孔连通。

---

## 开工前必读（唯一规则源）

1. `AGENTS.md` —— 特别是 **B8/B9（连接器判据）** 和 **K76/K77（本轮踩的坑）**。
2. `tools/split_rebuild_20261126/docs/CONN_FACE_ACCEPTANCE.md` —— 验收规范 A1～A7、B1～B3。
3. `tools/split_rebuild_20261126/docs/B04R_WORK_RULES.md` —— 工作手册。

**连接器判据只有一条**：装配时上板反面（L2）贴下板正面（L1），四边对齐、俯视重合
⇒ 同坐标两个焊盘必须同一个网。不镜像、不旋转、不偏移。
每道接缝只占一个面：板N 反面 = 与板N+1 的接缝；板N 正面 = 与板N-1 的接缝；首板只有反面、末板只有正面。

---

## 代码与数据在哪（照这个用，别重写）

| 用途 | 路径 |
|---|---|
| 连接器分配（唯一实现） | `tools/split_rebuild_20261126/reconcile/render_group.py`：`conn_faces / pin_order / assign_face / build_connmap` |
| 分配表导出 | `.../reconcile/conn_pinmap.py --group BxxA_XXX`（写 `.work/auth/<组>_connmap_bN.json`，旧文件自动改名 `.bak_edgegroup_*`） |
| 接缝表 / 器件表 | `.work/auth/<组>_build.json`（`seams`、`boards[].seam_up/seam_dn`）、`<组>_pcb_bN.json`（`conns`：连接器 bbox 中心 + 层） |
| 原理图改网 | `work/sync_sch_wire.py`（`--dry` 先看差多少；正式跑自动导网表复核） |
| PCB 改焊盘网 | `work/apply_padnets.py`（**需参数化**：现在写死 `work/B05_conn_target.json` 和 `work/B05A_pads.json`） |
| 焊盘坐标表（改 PCB 用） | `work/B05A_pads.json` 是样例；每组要自己从 `pcb list --include-pads` 生成 `{board:[{designator,layer,pads:[{padNumber,x,y}]}]}` |
| 目标网表格式 | `work/B05_conn_target.json`：`{board: {by_face, f1:{Jx:{pin:net}}, f2:{...}, n1, n2}}` |
| 接缝验收 | `work/verify_seams.py <组前缀> <projectUuid>`（只读现场，不读 dump） |
| 连接器现状报告 | `work/conn_report.py`（生成逐脚表 + 接缝表） |
| 本轮日志与产出 | `.work_b05_fix_20261205/`（dumps、drive.py、CONN_REPORT.md、sync 日志） |

### 布线流水线（已验证可用）

| 用途 | 路径 |
|---|---|
| 单板离线布线 | `.work_b05r_route_20261202/route_board.py <dump> <outdir> --step 10 --time 7200 --rounds 3` |
| 并发调度 | 同目录 `sched.py N --time ...`，或自己起多进程（≤ 全部核心数，EDA 留 4~6 核） |
| 路由器 | `.work_b04r_route_20261202/scripts/router_neg18.py` |
| 计划校验 | `.work_b04r_route_20261202/scripts/verify_plan.py` |
| 计划规范化 | `.work_b04r_all_20261202/normalize_plan.py` |
| 串行写板 | `.work_b05r_route_20261202/apply_plan.py auto <proj> <pcbUuid> <plan> 15 <tag>` |
| 写板闸门 | `apply_project.py`（只写 `errors==0` 的板，`failed` 允许） |
| 铺铜 | `.work_b05r_route_20261202/pour_board.py` + `POUR_PLAN.md` |
| 单写锁 | `.work_b05r_route_20261202/edalock.py`：`python .../edalock.py run -- easyeda ...` |
| 窗口识别 | `work/mywin.py`（排除用户窗口）、`-` 或 `easyeda health` 里 `found.raw.windows[0].windowId` |
| 原始 JS 通道 | `work/eda_exec.py`（`easyeda debug exec`，官方桥没窗口时用它） |
| EDA 修复 | `tools/eda_recover.py --force-recover` |

工程 uuid（B05 已知，其余用 `easyeda project find` / `split_projects.json` 现查）：

```
B05A 2a6c04d9a5634c1a9af943051daac1b3   (B05R_POOL1)
B07A 78a055e2e4a14292a593ca57aec5a066
B08A 197637d5cdfa4d5cbfd230d61ead03b7
B09A dd45b3642e5d47e3ac763f4cfff3b711
B10A 5e8116b7091c4a7cbbeb685238d0ff3b
B06A 需现查
```

**原理图文档 uuid 与板号的对应关系不固定**，用「连接器集合 + 器件数」判定：
首板只有 J3/J4、末板只有 J1/J2、中间板 J1～J4；再与 `_build.json` 的 `n_devs + 连接器数` 对齐。
例：B05 是 板1→`7b9bcb4e…`、板2→`7acf8b25…`、板3→`e74c8b81…`、板4→`6b499198…`。

---

## 已经踩过的坑（照抄，别重犯）

1. **改原理图连接器网络，走"导线 net"，不要走 disconnect/connect。**
   脚的网在 `sch_PrimitiveWire.net` 上；`wire.toAsync().setState_Net(新网); await done()`，
   一块板几秒。`sch disconnect`+`sch connect` 单脚 20～30 s，588 脚 4 小时，且连续写十几次
   就把宿主写路径写死（`document.source.get` 超 2 MiB，之后全部 18 s 超时，只能重启）。
2. **空网不能 `setState_Net('')`，也不能删导线**（都报 `modify failed!`）：
   必须 `easyeda sch prim-delete --ids a,b,c…`。不清干净，导出网表会出现 `$1Nxxxx` 自动名。
3. **电源脚（GND/+5V/+VLED）是靠电源符号（netflag 组件）绑定的，不是导线**：
   扫描"导线网"时必须跳过电源脚，否则会误报"要改"。
4. **`primitiveId` 每次 reload/重启都会变**，扫描必须现读，不能复用。
5. **PCB 焊盘直接改 net（`pad.toAsync().setState_Net()`）**，改完 `pcb save` + `doc reload` + 回读。
   **绝不要跑 `pcb import-changes`**：它会把器件搬回原理图位置（K62/K31），把已验收的布局打乱。
6. **L2 的奇偶行与 L1 相反**（K73）：把同一批网按引脚号抄到反面会整体错开 220.5 mil。
   必须按物理槽位（先 x 再 y 排序）分配，`pin_order(layer)` 已实现。
7. **连接器焊盘同坐标但层不同会有两套 pad 记录**（L1/L2 各一套），坐标表必须带 layer 做键，
   否则 J1 与 J2 的焊盘会互相覆盖（B05 就这么踩过，命中数翻倍）。
8. **dump 必须只取 stdout**：`easyeda pcb dump` 的 stderr 会带 `⚠ staleRisk` 警告，
   混进文件后路由器 `json.load` 直接崩（char 0）。
9. **rip-up 之后要 `doc reload` 再 dump**，否则读到的是旧引擎状态。
10. **写入与离线布线必须解耦**：布线吃满 CPU 时 EDA 会失联（K55），写入前把并发降到 4～5。
11. **批量 `createNetLabel` / 批量 `createNetFlag` 会 HTTP 500 并静默回滚**（K6），一次一个。
12. **`getState_Points()` 不存在**，导线几何读 `getState_Line()` → `[x1,y1,x2,y2]`。

---

## 每组的标准流程（复制执行）

```
1) conn_pinmap.py --group <组>                      # 重算分配表（几何模型）
2) sync_sch_wire.py --dry                           # 看每块板差多少（应能一次跑完 4 板）
3) sync_sch_wire.py                                 # 改原理图导线 net + 存盘 + 导网表复核（必须 0）
4) 生成该组 <组>_pads.json（现场 pcb list --include-pads）
5) apply_padnets.py（参数化后）                     # 改 PCB 焊盘 net + save + reload
6) verify_seams.py <组> <projUuid>                  # 每道接缝 120/120、网差异 0
7) pcb rip-up（全板，因焊盘换网后旧铜落点全错）→ save → doc reload → pcb dump
8) 并发离线布线 route_board.py（每板一个 outdir，--time 7200）
9) verify_plan 必须 0 clearance 才允许写；failed 允许（难网留任务 3）
10) apply_plan.py 串行写板 → pcb save → pcb drc
11) 记录每板 DRC：Clearance 必须 0；Connection Error 只允许 GND/+5V/+VLED
```

验收口径（`CONN_FACE_ACCEPTANCE.md`）：

- **A1～A7**（结构 / 坐标集合 / 同网 / 功能网条数 / 电源脚 / 空脚 / 原理图网表）
- **B1** 板框 3937.008×3228.346、6 层；**B2** Clearance=0；**B3** Connection Error 只含电源网

---

## 交付要求

- 每组一份原始输出落盘（不写结论代替证据）：`netlist 复核 0 不一致`、`verify_seams` 每道接缝一行、
  每板 `drc` 的 errorType 计数。
- 难网清单单独一份：板号 + 网名 + 失败原因 + 已尝试的预算/参数。
- 不许自报"通过"；主控必须自己重跑 `verify_seams.py` 和 `pcb drc`（E5）。

---

## 一句话记住

**连接器只有一个判据**：上板反面焊盘和下板正面焊盘，同坐标同网。
**改网只有一条正路**：原理图改导线 `net`，PCB 改焊盘 `net`，两边都改完各自导表复核 0 差异。
**布线只有一条纪律**：EDA 单写、离线吃满核、`errors=0` 才准写板。
