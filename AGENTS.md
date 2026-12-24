# 74CNN-BRD 拆板重建 —— 铁律（唯一规则源）

> 本文件是**唯一**规则源，优先级高于任何历史文档、历史 report、历史备份结论。
> **执行要求：开工前必读；每完成一块板重读一次；上下文压缩后立即重读。**
> 用户已明确说过：模型在上下文压缩后极易丢失细节，所以规则必须落盘并反复读。

---

## A. 总体目标与硬约束

| # | 规则 |
|---|---|
| A1 | 每块 PCB 板框 **100mm × 82mm**（3937 × 3228 mil），六层板。板框尺寸不许改。 |
| A2 | **六层全部走信号**；GND/+5V 用铜箔铺岛 + 过孔连通。**电源铺铜由用户做，AI 不碰**（见 F1）。 |
| A3 | 每块板必须**布线全部布通**、**零芯片重叠**、**仿真通过**（16 向量逐层位精确）。 |
| A4 | 拆分不改变逻辑功能：**不丢器件、不改网络连接、不删 LED**，拆完必须能拼回原网表。 |
| A5 | 板间连接用**网表 / 网络标签**法，不在板级画实体连线。 |
| A6 | 相关器件尽量放同一块板，减少跨板走线。 |

---

## B. 连接器架构（用户亲自定义，照做，不许自行"优化"）

| # | 规则 |
|---|---|
| B1 | 每板 **4 个 30p×2 连接器**：两个**向上**、两个**向下**。向上组与向下组**毫无关系**，服务两道不同接缝。 |
| B2 | **正面两个、背面两个**；正反同一物理位置成对，叠板时面对面 / 背对背都能咬合。 |
| B3 | 连接器位于**上下两侧**，**正面 2 个、背面 2 个**，正反同侧成对且**位置完全重合**：`J1(x,y)==J2(x,y)`（顶边，一层正面一层背面）、`J3(x,y)==J4(x,y)`（底边，一层正面一层背面）。且 `y_top + y_bot == BOARD_H`（相对板心镜像对称），否则叠板咬不上。 |
| B4 | 每个连接器 60 脚 − 10 电源 = **50 个信号网**；每道接缝 = 2 连接器 = **100 个信号网**。 |
| B5 | 每块板自己取电，所以**每个连接器恒有 10 个电源脚**（4 GND + 4 +5V + 2 +VLED）。 |
| B6 | **一个模块对外只允许 1 个 32p×2 排针**（放在末板，用于模块间连接）。 |
| B7 | **CLK 跨全部 9 块板是结构上正常的**，用户明确要求不要改。 |
| B8 | **连接器判据只有一条（2026-12-05 用户定稿，取代此前一切口径）**：装配时**上板的反面(L2)贴着下板的正面(L1)**，四边对齐、俯视重合 ⇒ 同坐标的两个焊盘必须是**同一个网**；不做镜像、不做旋转、不做偏移。每道接缝只占**一个面**：板N 反面 = 与板N+1 的接缝，板N 正面 = 与板N-1 的接缝；首板只有反面、末板只有正面。**旧版按「上边/下边两组」分网的实现已彻底删除**（旧实现导致全批接缝网落在碰不到的位置，见 K76）。 |
| B9 | 一个面上的两个连接器：**靠胶装端在前、靠外侧端在后**，接缝网按物理槽位顺序填，前 50 个进靠胶装端。分配必须按**焊盘坐标**、不按引脚号（L2 的奇偶行与 L1 相反，K73）。 |

---

## C. 布局规则

| # | 规则 |
|---|---|
| C1 | **仅允许正面放芯片和 LED。背面只放 LED 附属电阻和三极管。**（正面 = IC + LED；背面 = Rled / Rbase / Q） |
| C2 | **所有 LED 放在每张 PCB 板的最右侧**：纵向单列、`rot=0` 横放、竖向节距约 122 mil。背面驱动件（Rled / Q / Rbase）与该 LED **同 y 对齐**，过孔最短。一列放不下再向左侧起第二列，仍靠右优先。 |
| C3 | 芯片横放优先（横放省高度），必要时竖放。 |
| C4 | 芯片全部正面，**零重叠**（含 DIP 塑料本体、焊盘铜箔）。 |
| C5 | 板框与排针位置：早期由用户手工定；后用户明确授权「你画得很好，完全可以你来做」。尺寸仍严格 100×82mm。 |
| C6 | 丝印重叠不用管。要管的是：本体重叠、焊盘间隙、排针对齐、走线。 |

---

## D. 工具与分工（严禁混用）

| # | 规则 |
|---|---|
| D1 | **严禁自动布线**（`autoroute` 一律不许调用）。所有信号线按网逐条手工/脚本走线，每板留可独立复核的原始 DRC。 |
| D2 | **原理图**相关工作 → **官方插件 + 官方 skill**（`easyeda-api`，桥 `localhost:49620`，`POST /execute`）。 |
| D3 | **PCB layout / 布线**相关工作 → **第三方插件 / 第三方 connector**（`easyeda` CLI，端口 `60832`）。 |
| D4 | 每条 `easyeda` CLI 命令**必须带 `MSYS_NO_PATHCONV=1`**（Git Bash 会把网名里的 `/` 当路径改写）。 |
| D5 | 用户在另一个 EDA 窗口工作（`BM1746N1`）。**不许抢占、不许打扰**：所有命令显式指定 `--window <uuid>` / `--doc <uuid>`。 |
| D6 | 不要在用户那张干净的板页面上留测试件（历史事故：R901/R902/LED901/Q901/R903 污染）。 |

---

## E. 并发与子代理纪律

| # | 规则 |
|---|---|
| E1 | **任何时刻只允许一个代理占用 EDA。** 严禁两个代理同时操作 EDA（会串焦点、串网表、静默丢改动）。 |
| E2 | **layout 离线规划/仿真可并发**（不碰 EDA），用来省时间。 |
| E3 | **能用子代理干的就用子代理。** 用户已多次强调"你已经不止一次忘掉了"。 |
| E4 | **一块板 = 一个全新子代理**，该代理干完这块板就结束。**严禁用 SendMessage 给同一个代理不断追加新板**（会重复压缩上下文、降智、断连）。 |
| E5 | **主控必须现场独立复核**，绝不采信子代理自报的 Clearance / DRC 数字。 |
| E6 | **EDA 同一时刻只允许一个进程操作（2026-12-02 用户强调）**：多个进程/多个对话同时布线或写板会让 EDA 卡死。所有碰 EDA 的命令（含 `doc open`、`pcb save`、`pcb drc`、`plan-apply`）必须走 **单写锁**：`python .work_b05r_route_20261202/edalock.py run -- easyeda ...`，脚本里用 `from edalock import eda_lock; with eda_lock(): ...`。离线规划/仿真/布线不碰 EDA，可以继续并发（≤6，留核给 EDA）。 |
| E7 | **EDA 写入与离线布线解耦**：`sched.py` 只做离线布线（并发 ≤6），`drive.sh` + `apply_project.py` 只做串行写入（持锁）。两者互不等待，但写入必须串行。 |

---

## F. 布线分工与走线规范

| # | 规则 |
|---|---|
| F1 | **AI 只布信号线**。~~GND / +5V / +VLED 由用户手动处理~~ **2026-12-01 用户授权变更（自 B04R_CONV1-1 起）**：AI 仍只负责信号线；**信号线全部布完并验收（Clearance=0）之后**，由 AI 执行 **GND / +5V 交替铺铜**，并用**过孔连接孤岛铺铜**。未到该阶段前，AI 不铺铜、不做 power-plane、不 via-stitch。<br>**2026-12-02 用户再次变更：+VLED 也归 AI 处理**，允许「单独拿出一层铺铜做 +VLED」，也可用其它方法。层分配定为：**L1 GND / L2 +5V / L15 GND / L16 +5V / L17 GND / L18 +VLED**（GND 三层、+5V 两层、VLED 一层，仍满足层间交替）。 |
| F2 | 难布网单网预算 **10–15 分钟**，超时即标记「留待用户处理」并跳过；不许死磕、不许制造混乱走线或引入 Clearance 违规。 |
| F3 | 走线**优先水平 / 竖直 / 45°**。**不是硬禁止**其他角度——在不得已（通道狭窄）或有巨大优点（显著缩短线长/减少过孔）时允许，但必须在报告里说明理由。 |
| F4 | DRC 里电源网的 Connection Error 属用户负责范围，不判 AI 布线 FAIL。 |

---

## G. 数据纪律（防"假 100%"）

| # | 规则 |
|---|---|
| G1 | **改了任何上游文件，下游必须全部重跑。** 固定闸门：`reconcile/gate.py`（7 项离线）→ 渲染 → `reconcile/accept.py`（引脚级电气验收）。 |
| G2 | 一切以 **EDA 重新导出的实测数据**为唯一事实来源；历史布局/备份/旧规范结论一律不作参考。 |
| G3 | 每次改动前先备份；任何应用后必须重新导出 + 全器件重合仿真 + DRC，缺一不可。 |
| G4 | 换坐标必须**同时设 X+Y**，只设 Y 会造成严重重叠。`pcb list` 返回的 `x/y` 是**封装 anchor 不是 bbox 中心**，比对位置必须用 `bbox` 中心（尤其背面件 anchor 有镜像偏移）。 |
| G5 | `getNetlistFile()` 导出的是**当前前台文档**。并发任务抢焦点会串网表（历史事故：板3/板5 网表 md5 相同）。必须做器件归属校验。 |
| G6 | `createNetLabel` **一次只发一个**。批量 16 个会 HTTP 500 + 静默回滚（历史事故：板6 的 156 个标签全丢）。 |
| G7 | `uid` 只在**单块板内**唯一，跨板会重复。`deleteBoard` / `modifyBoardName` 传的是**板名**不是 uuid。`project create` **必须带 `--open`**，否则静默失败。 |

---

## H. 顺序与验收

| # | 规则 |
|---|---|
| H1 | 顺序：**B04 全部验收 → B05~B13**。B04 是试点，不通过不许往下推。 |
| H2 | 每组的流水线固定：规划（离线，可并发）→ 原理图（官方 skill，串行）→ PCB 布局（离线装箱，可并发）→ 应用（串行，独占 EDA）→ 布线（一板一代理，串行）→ 主控复核 DRC。 |
| H3 | 全部验收通过后才删旧板（`B04-1~6_CONV1` 原件已备份 13.86 MB）。 |
| H4 | 每个子代理的产物必须**可独立复核**：原始 DRC 输出留档，不只看它自己写的结论。 |

---

## I. 环境备忘

- EDA：嘉立创EDA专业版 V4.1.105，主进程 `lceda-pro.exe`。连接器是独立的 `easyeda.exe`（**勿误杀**）。
- 官方桥 `run-api-gateway.eext`：`localhost:49620`。
- 第三方 connector `easyeda-agent-connector-v1.21.0.eext`：`localhost:60832`。
- 端口 `60832` 的 windowId 每次重连都会变；`--window` 必须实时从 `easyeda windows list` 取。
- EDA 卡死可自行关进程重开（用户已授权）：`python tools/eda_recover.py --recover`。
- **B04R 当前工作手册（2026-11-30）**：`tools/split_rebuild_20261126/docs/B04R_WORK_RULES.md`；开工前先读，上下文压缩后重读。
- PCB 坐标单位 **mil**；原理图坐标 **0.01 inch（10 mil）**，相差 10 倍。
- 板框：`3937 × 3228` mil（100 × 82 mm）。
- 真实封装尺寸见 `.work/auth/geom_real.json`，**逐片实测，不许套表**。

---

## J. 各复合组拆分结果（已完成部分）

| 工程 | 源板数 | 拆成板数 | 原理图 | PCB 离线装箱 |
|---|---:|---:|---|---|
| B04A_CONV1 | 6 | 9 | 9/9 PASS | 6/9 PASS（板1 由 `pcb_layout4.py`，板5/8/9 待裁决） |
| B05A_POOL1 | 2 | 4 | 4/4 PASS | 4/4 PASS |
| B06A_CONV2 | 6 | 10 | 10/10 PASS | 10/10 PASS |
| B07A_POOL2 | 2 | 4 | 4/4 PASS | 4/4 PASS |
| B08A_FC1 | 6 | 12 | 12/12 PASS（板3→4 接缝 100/100 零余量） | 12/12 PASS |
| B09A_FC2 | 6 | 12 | 12/12 PASS（板3→4 接缝 98/100） | 12/12 PASS |
| B10A_ARGMAX | 2 | 4 | 4/4 PASS | 4/4 PASS |
| B11A_BUSFAB | 2 | 2 | 2/2 PASS | 2/2 PASS |
| B12A_HOSTIO | 3 | 3 | 3/3 PASS | 3/3 PASS |
| B13A_LUT | 1 | 1 | 1/1 PASS | 1/1 PASS |

合计 52 块新板 + B04 九板 = 61 块，器件 3460 个，库映射零缺失。
单板可能（本体面积就能装下）：B11、B12、B13。其余必须拆。

**PCB 装箱口径**（2026-11-29 最终）：装箱器自检与主控 `verify_layout.py`（V1~V8）
独立复核结论完全一致 —— **B05~B13 共 52/52 PASS**。判定含同层本体零重叠、
同层焊盘 ≥6mil、不压连接器、**跨层焊盘 ≥6mil**（K11）、驱动件与 LED 同 y（C2）、
LED 靠右。全批跨层最小实测 **6.21 mil**。
明细见 `tools/split_rebuild_20261126/docs/PCB_LAYOUT_STATUS.md`。

**C2 驱动件贴近度实测**（口径：dx>1000mil 或 dy≠0 记为远置）：
单列板 19/1767 = **1.1%**（全为跨带 Q，几何必然）；
双列板 129/261 = 49.4%（第 2 列 LED 在 x=185，结构性冲突，见 K36）。
修复前全批 345/2116 = 16.3%，其中 79% 落在连接器带外，属纯排序错误。

> ✅ **落地链路已跑通，焊盘级验收通过 5 块板**：
> B13 板1、B05 板1/2/3/4。
> 判据：A1 器件集合 + A2 bbox 中心 + A3 板框/六层 + **A4 焊盘重合 60/60**
> + A5 驱动件贴近度，全部由主控 `accept_landed.py` 独立重跑；
> 真实 `eda_drc.py` 5 块全部 **Clearance=0**。
>
> 🚨 **曾经报过"4 块通过"是假的**：当时 A4 用 bbox 中心判连接器，
> 实测焊盘重合 0/60、整体错开 59.7 mil。详 K45。**判据已永久改为焊盘级。**
>
> ⚠️ 其余 47 块（B06 10 + B07 4 + B08 12 + B09 12 + B10 4 + B11 2 + B12 3）已于
> 2026-11-30 全部落地。**52/52 板 `accept_landed.py` A1~A5 全 PASS**：
> A2 最大偏差 0.0005 mil，A4 连接器焊盘重合 60/60、偏差 0.0000 mil，
> A3 板框/六层全通过（B06-6 原缺板框已补）。
> 真实 `eda_drc.py` 逐板 Clearance 尚未跑完，是下一步唯一待办。
> 进度登记见 `tools/split_rebuild_20261126/.work/accept/LANDED.md`。

---

## K. 已知踩过的坑（不是规则，但别再踩）

1. **改上游不重跑下游** → 接缝表整张过期，285 个跨板网里 234 个没接上，验证脚本还报 100%。这就是 `gate.py` C4 存在的原因。
2. **`len(mem) >= 2` 过滤** → 跨板网在本板只有 1 个成员，被过滤后引脚全变孤立脚。
3. **批量 `createNetLabel`** → HTTP 500 + 静默回滚。
4. **天际线装箱**在 85% 填充率下碎片化到 14 段，卡死。改用行装箱 + 行内最佳适配（`pcb_layout3.py`）。
5. **用原理图坐标 ×10 当 PCB 坐标** → 12000×16400 mil，比板框大 3~7 倍。必须用真实封装尺寸离线装箱。
6. **`pcb import-changes` 会把器件堆在板外**，`arrange` 会推得更远。必须自己算坐标再用 `--center` 定。
7. **`--center` 不能同时改 rotation**（CLI 会拒绝），必须分两步：先 patch，再 center。
8. **连接器并排摆** → 需要 6010 mil，板只有 3937。必须上下摆。
9. **`deleteBoard(uuid)`** 返回 false。传板名才对。
10. **`easyeda project create` 不带 `--open`** → 静默失败，`matches: []`。
11. **🚨 跨层焊盘短路（B04 板1 实战，最贵的坑）**：只做「同层不重叠」是**严重不足**的。
    背面 SMD 焊盘压到正面 DIP 的**通孔焊盘**会真短路。实测 DRC 规则：
    `SMD Pad ↔ TH Pad = 5.98 mil`、`SMD Pad ↔ Hole = 6.93 mil`。
    - 板1 原始状态就有 **35 处异层 + 23 处同层**冲突、**185 个 DRC Clearance 错误**（从 `import-changes` 后就没合规布局过）
    - 修正手段：正面 IC 限右界（`IC_RIGHT=3020`）留出右侧连续无 TH 焊盘的走廊，背面驱动件集中进去
    - 判定顺序：离线逐焊盘算 ≥6.0mil → 应用 → **真实 `eda_drc.py` 为准**
    - 板1 结果：185 → **0 Clearance**，仅剩 484 Connection Error（未布线，正常）
12. **`w/h` 与 `rot` 的语义约定**：`pcb_bN.json` 的 `w/h` 是**旋转后实际占位**（已按 rot 交换）。
    直接 `x±w/2, y±h/2` 就是 bbox，**不要再按 rot 交换一次**。
    验证依据：`geom_real.json` 的 `w90/h90`；`pcb_apply.py` 把 `rot` 写进 EDA `rotation`，
    EDA 自己旋转封装，与 json 的 `w/h` 无关。我曾在这一点上误判过子代理（重复旋转产生假阳性）。
13. **`check_all_overlap.py` 对连接器误报**：它把 J1↔J2、J3↔J4 报成"异层焊盘重合"，
    但那是**用户规则要求的正反重合**，且连接器是 **SMD 焊盘**（layer 1/2，无 TH），
    异层不导通，电气安全。**判据以真实 DRC 为准**，不以该脚本的异层启发式为准。
14. **`pcb list` 的 `x/y` 是 anchor 不是 bbox 中心**，背面件有镜像偏移。比对位置必须用 `bbox`。
15. **🚨 坏库器件会让 EDA 宿主彻底僵死（B05 板4 实战，第二贵的坑）**：`SN74HC85N(LX)`
    的 uuid `ddb4a649a39447fda21d96173ea1ede7` 在库里是坏的 ——
    `eda.lib_Device.get()` 抛 `[object Object]`，而 `sch_PrimitiveComponent.create()`
    **直接挂死宿主**（bridge `pendingRequests` 卡住，之后任何调用都不返回，只能重启 EDA）。
    - **对策**：批量 create 前必须逐个 `lib_Device.get()` 预检，坏件排除并报出
      （`render_group.py` 已内置「库预检」）
    - 替换件：`CD74HC85E` uuid `c5d8f25a3b8c4daa8a6cd913581da97d`，
      封装 `DIP-16_L20.0-W6.4-P2.54-LS7.6-BL` 完全匹配，16 脚实测可用
    - 判据：**单件 create 成功但整批卡死** → 先怀疑某个 lib uuid 坏，不要再怀疑数量
16. **`toAsync().done()` 必须 `await`**：批量放件若写
    `var a=c.toAsync(); a.setState_Designator(r); a.done();` 而不 await，后续 create 会先提交，
    位号被覆盖 → EDA 自动编号 `U1..U7`，**等于每件放了两个拷贝**（正确位号件 + 自动编号件），
    网表多出器件，`accept_group.py` T4 直接 FAIL。
    判据：同一坐标出现两个 part。清理：确认重复后删掉自动编号那份，再重导出网表。
17. **`modifyBoardName` 在某些工程里彻底失效（B05A_POOL1 实测）**：返回 `ok=false`，
    连 `Board4 → T1` 这种简单改名都不行（官方桥和第三方 connector 两种调用都失败）。
    **对策**：不依赖板名 —— `board new` 建出来叫 `Board4` 就让它叫 `Board4`，
    `split_projects.json` 记 `board_name_in_eda`，渲染一律用 `--page <pageUuid>` 指定图纸。
18. **单件循环 + 只读探查并发 = 桥僵死假象**：一个进程逐件发写请求时，另一个进程探测
    `getAllPrimitiveId()` 会互相排队（`pendingRequests` 累加），看起来像"卡死"。
    **诊断必须串行**：先停掉所有后台渲染，再单发探针。
19. **`getCurrentDocumentUuid` 不存在**（V4.1.105）：调用抛
    `TypeError: ... is not a function`，`openDocument` 也被包在这条链里一起 500。
    渲染器日志里的「前台文档复核: None」就是它 —— 不影响功能，但**不能拿它做前置断言**。
20. **🚨 `clear` 单轮清空会漏删，导致整板器件放两份（B06 板2 实战）**：
    `sch_PrimitiveComponent.getAllPrimitiveId()` 里有些 id 在 `get(id)` 时返回 null，
    单轮清理里 `if(!o) continue;` 把这些 id **永久跳过**，于是报「清空 器件 0」
    而页面上还留着 124 个旧位号的件。接着 `parts` 阶段又放一遍 → 78 对同坐标重复、
    网表多 120 个器件、`accept_group.py` T4 报「多器件 80」。
    - **对策**：`clear` 必须**多轮直到 `left==0`**（`render_group.py` 已改，最多 6 轮），
      并且 `get()` 返回 null 的 id **也照样删**
    - **哨兵**：`parts` 阶段末尾比对「页面 part 数 == 本板器件数」，并统计同坐标重复，
      非 0 直接抛异常，不许带病往下走
    - 判据：同一坐标出现两个 part（一个是新位号，一个是旧位号/库器件名）
21. **🚨🚨 EDA 的 `sch_PrimitiveWire.create` 只接受水平/垂直导线 —— 45° 斜线一律失败（B08 板7 + B12 板1 的真正根因）**：
    实测证据：45° 斜线在**任何坐标**都返回 `create failed!`，连空白区
    `(100,100)→(112,88)` 也失败；而同一位置的横线 `(570,1690)→(590,1690)`、
    竖线 `(570,1690)→(570,1670)` **全部成功**。
    失败后果是**该脚在网表里完全消失**，直到整板渲染完 `accept` 才报
    「孤立脚 `[('Q603','2'), ('Q603','3')]`」——看起来像器件问题，其实是画线问题。
    - **根因位置**：`render_group.py` 的 generic 附属件引出线原来写
      `[px,py, px+ex, py+ey]`，当 `ex` 与 `ey` 同时非 0 时就是 45° 斜线
    - **修法**：引出线改成「先水平、再垂直」两段折线（第二段网名传 `""`）
    - **通用规则**：任何写进 EDA 的导线都必须 `dx==0 || dy==0`
    - 顺带纠正一个误解：`create failed!` **不是**「页面忙」——
      重试 5 次 + saveDocument 都无效，只有把斜线改正交才成功。
      但 label / netflag 的偶发失败确实可以靠 save+重试恢复（两回事）
23. **🚨 千万别靠 `getState_Points()` 批量删导线（我闯的祸）**：想清理自己造的探测线时，
    用 `getState_Points()` 判断"长度 5 的横线"来筛，结果该方法对该页导线返回的
    结构不符预期，**把 84 根线全删了**（含 58 根正常的）。教训：
    - 清理探测件**只能用自己刚返回的 primitiveId 精确删**，不许按几何特征反查
    - 一旦误删，唯一正确处置是**整板重新 clear + 渲染**，不要试图修补
22. **桥的 `/eda-windows` 会返回过期的 windowId**：EDA 重连后桥不刷新，
    拿它去调 CLI 会报 `STALE_WINDOW`。真实 id 要从 `easyeda health` 输出里解析
    （`Connected now: <uuid>`），不要只信桥。`run_remaining_groups.py:cur_window()` 已实现。
24. **🚨 `pcb_layout3.py` 曾完全没有跨层焊盘检查**：K11 那条规则只在
    `pcb_layout4.py`（B04 板1 专用）里实现过，通用装箱器从头到尾只查同层。
    后果：B05 板1 背面 Q/R 正压正面 DIP 通孔焊盘，实测间距 **0.00 mil**。
    - **对策**：从 `74CNN-BRD.epru` 逐 FOOTPRINT 文档提取真实焊盘表，
      落盘 `.work/auth/pad_templates.json`（58 种封装，含 layerId 12=通孔）
    - 装箱时就要把跨层约束做进候选筛选，不能事后补
    - 主控 `verify_layout.py` 的 **V8** 独立重算这条（不复用装箱代码）
    - 实测全批最小 6.03 mil（阈值 6.0），同层焊盘 6.0，SMD↔TH 5.98/6.93
25. **`geom_real.json` 缺的封装，从 epru 的 FOOTPRINT 文档实测，不要按名字外推**：
    实测对比 —— `DIP-16_L20.0-W6.4` 外推得 805.3×378.3，真实焊盘包络 **762.99×362.99**，
    差 42 mil。解析方法：epru 里 `{"type":"DOCHEAD"}` 切文档，
    按 `|\n` 切记录，取 `docType=FOOTPRINT` 且 title 匹配的那个，
    读 `defaultPad` 的 `centerX/centerY/width/height` 求包络。
    **注意不要按 `||` 切**（`||` 只分隔 type/id 与 data，数据体内部不含 `||`）。
26. **🚨 驱动件「找不到车道」时绝不能 y 平移**：C2 要求驱动件 y 严格等于 LED y
    （`verify_layout.py` V7 判据 `abs(dy) > 1e-6` 即 FAIL）。
    若让失败的驱动件 `continue` 掉进孤立件区，它会被 bbox 装箱挪 y，
    看起来「装下了」其实违反 C2（B04 板5/8/9 就是这么产生的假 PASS）。
    - 正确处置：驱动件必须放成功；放不下就记**硬失败**并报出来
27. **连接器带占位会把「看起来放得下」的件判死**：`CONN_RECTS` 用实测 bbox
    `(465.05, 39.77, 3470.95, 430.23)` / `(465.05, 2797.77, 3470.95, 3188.23)`。
    装箱区下界 `REG_Y0=444` 只留 13.8 mil 余量，而 R0402 半高 23 mil
    ⇒ bbox 底到 421，压进带内 9 mil。B06 板5 / B08 板1/3/6 的 R439/R306/R441/R221
    全是同一个位置 (478.5, 453) 压 0.23 mil。
    - 修法：装箱下界取 `max(REG_Y0, CONN_Y_LO + 最大半高 + GAP)`
28. **LED 起点必须按数量自适应，不能写死 120**：连接器只占
    x∈[465,3471] 的上下两条 y 带，带内 x 只剩左走廊 425 + 右走廊 136 = 561 mil。
    `SOT-23` rot90 实测高 **124.412 > LED 节距 122** ⇒ 每个跨带 y 都要独立 Q 车道
    （宽 126.17）。走廊最多容 3Q+2R ⇒ **跨带 LED 超过 3 颗就撞墙**。
    - 修法：`pcb_layout3.pick_led_y0(n_led)` 从 500 往下试，取第一个跨带件 ≤3 的起点
    - 效果：≤17 颗用 500（完全避开底带），21 颗用 250，25 颗用 130
    - **`verify_layout.py` V6 必须据此改**：以文件内各列的实际最小 y 为基准验节距，
      写死 120 会把正确布局判 FAIL
29. **C2 的「一列放不下」不只是看高度，还要看驱动件走廊**：25 颗 LED × 122 = 2928，
    加驱动件余量超过可用 3148，单列在数学上就装不下——
    必须按 C2 起第二列（`pcb_layout3` 的 `LED_CAP` 与双列分支）。
    双列时第 2 列只能落 x[40,330]（连接器带把右侧 x>3471 的 136 mil 残缝堵死，
    装不下 290 宽的 LED），且**必须相对第 1 列错开半节距 61**，
    否则两列同 y 的驱动件会撞进同一条车道。
30. **留给用户的板（当前 3 块）**：B04 板5/8/9，IC 面积密度 85~89%，
    IC 在 `IC_RIGHT=3020` 下装不下（需 2645~2761 > 2338），
    全宽铺开后右走廊被 DIP 的 TH 焊盘占满（右缘 >3400 的 TH 焊盘 6~16 个），
    驱动件无处可放。**这是容量冲突，不是调参能解决的**，
    需用户裁决（放宽 C2 同 y / 换板尺寸 / 手工摆放）。详见
    `tools/split_rebuild_20261126/docs/PCB_LAYOUT_STATUS.md`。

31. **🚨 原理图流水线到「导出 netlist」就结束了，从来没把器件推进 PCB**：
    实测 `B05A-1_POOL1` / `B13A-1_LUT` 的 PCB 页器件数都是 **0**。
    这不是技术无解，是流程缺两步：`pcb import-changes` + 逐件 `modify --center`。
    - **判据**：`pcb list --doc <pcbUuid>` 返回的 components 为空 ⇒ 缺同步，不是布局问题
    - 通用落地器：`reconcile/pcb_land_group.py`（已支持 `--group/--board/--all/--dry-run`）
    - 试点验证：B13 板1 → componentsAfter=108、108/108 定位成功、
      bbox 复核 ≤2mil、真实 DRC **Clearance=0** / Connection=570（未布线，正常）
32. **🚨 `--doc <pageUuid>` 报 `no document named or with uuid` 的根因是没切工程**：
    该文档属于另一个工程，前台停在别的工程时 CLI 找不到它。
    必须 `project open --project-uuid <组uuid> --allow-discard-unsaved --skip-version-check`。
    - 先行判据：`project info` 的 `context.projectUuid` 是否等于 `split_projects.json` 的组 uuid
33. **`easyeda health` 的 windowId 要从 `found.raw.windows[0].windowId` 取**：
    顶层散落的几十个 `windowId` 是 `writeHealth` 的历史统计（48 个），
    按它们挑会拿到早已断开的 id。取不到就停，不许猜。
34. **`import-changes` 后 PCB 器件数 = build 的 front+back + 4 个连接器**：
    连接器 J1~J4 是建板阶段放的，不在 `build.json` 的 front/back 里，
    集合比对必须把它们算进去，否则会误报「多 4 件」。
    `pcb_bN.json` 的 `conns` 给出 J1~J4 的 `[x, y, layer]`。
35. **PCB 摆放必须一板一代理，且主控必须自己重跑 `pcb list` + `eda_drc.py`**：
    子代理报 PASS 不算数（E5）。作业与验收清单见
    `tools/split_rebuild_20261126/docs/PCB_SUBAGENT_SPEC.md`。

36. **🚨🚨 驱动件被扔到板子最左边（用户第三次指出的「LED 附属电阻三极管放那么远」）**：
    实测全批 2116 个背面驱动件里 **345 个（16%）落在 x<700**，而它们驱动的 LED 在
    x=3752 ⇒ 水平距离 3000~3500 mil，过孔要横穿整块板。用户原话「虽然大部分是正常的」。
    - **根因是排序，不是几何**：345 个里 **271 个（79%）根本在连接器带外**，右侧放得下。
      `pcb_layout3.py` 的候选表把左走廊 `103/235/367/380` 排在右侧 `3534` **之前**，
      而 `rled` 的候选表**一个右侧走廊候选都没有**（只有 `[主带, 380, 380]`）。
    - **右侧走廊真实几何**（C2「过孔最短」的正解位）：
      连接器 bbox 右缘 **3470.95** → LED 左焊盘左缘 `3752−50−55.118/2=3674.44` − 6
      = **3668.44**，宽 **197.49 mil**。
    - **`DRV_Q_RIGHT = 3534.09` 不能用**：Q rot90 宽 126.174，左缘 3471.003 vs
      连接器带右界 3471，差 **0.003 mil** 就被 `overlaps_conn` 判压带 ⇒ Q 逃到左走廊。
      必须 **3535.0**（左缘 3471.91）。
    - **R 必须优先 rot90**：右走廊 197.5 容不下 `Q(126.17)+R rot0(80.35)=212.5`，
      但容得下 `Q+R rot90(45.26)=177.4`。R 的 rot90 位置 **3626.7 / 3747.0**
      （后者在 LED 两焊盘 3674..3729 / 3774..3829 之间，跨层 gap 6.21 实测安全）。
    - **修复效果**：单列板 LED-驱动件远置率 **21.9% → 1.1%**（19/1767），
      剩下的 19 个全是跨带 Q（几何必然：25 颗 LED 跨带 6 颗，走廊只有 4 条 Q 车道）。
    - **双列板无法改善**（B05b4/B07b4 31 颗、B10b1 28 颗）：第 2 列 LED 只能落 x=185，
      其驱动件必须走右侧 x>3000，dx 天然 3552。**这是 C2 两条要求的结构性冲突**，
      实测远置率 49.4%，不是代码问题。
    - **反例（别再试）**：把 `LED_SINGLE_MAX` 降到 19 强迫 25 颗板起双列，
      实测远置率从 2.6% **恶化到 39.5%**。C2 的「一列放不下再起第二列」在
      本板尺寸下**始终劣于单列**，因为第 2 列被迫落在最左侧。

37. **🚨 `pick_lane` 的全板兜底会污染「这条车道通不通」的判断**：
    实测对 y=486 的左走廊候选 103/235/367（三条全被 `U10001` 的 DIP-14 通孔焊盘
    封死，pad y=477 高 63 覆盖 445..508），`pick_lane` 却返回 **3535.087** ——
    因为它在 `preferred_xs` 全部失败后会全板步长 2mil 扫描。
    - 后果：拿 `pick_lane(...) is not None` 当「该车道可用」的判据，
      `left_blocked()` 永远返回 False，按稀缺度排序完全失效，
      本该拿右走廊的 Q12004 被排在后面，最终掉进孤立件区被 **y 平移**
      （y=567.5 vs LED 486），V7 报 FAIL。
    - **对策**：判断固定 x 是否合法必须用**专用函数**（`lane_ok_at`），
      只查这个 x，绝不兜底扫描。

38. **🚨 走廊 Q 车道必须「一条 y 配一条车道」，不能让 `ordi % 2` 循环抢**：
    Q rot90 高 **124.412 > LED 节距 122** ⇒ 同一条车道上相邻 y 的两颗 Q 本体
    必定重叠 2.4 mil（C6 本体零重叠）。
    走廊总共只有 4 条 Q 车道（右 1 + 左 3，左走廊 426 宽容 3×126.174+2×6=390.5）。
    - **对策**：按 `left_blocked(y)` 排序（左侧被封死的 y 优先），
      再把 4 条车道按 y 升序**一一配给**（`low_lane_of`），
      而不是 `ordi % 2` 循环复用。
    - 走廊 Q 车道能力上限 = **4 颗跨带 LED**；25 颗单列 LED 跨带 6 颗 ⇒ 会剩 2 颗
      无处可放（当前落到左走廊远端，即那 1.1% 的残余）。

39. **🚨 落地器 `pcb_land2.py` 的三个必修点（用户指出的排针/板框问题）**：
    - **板框从来没画**：`pcb dump` 直接报
      `partial: "no board outline drawn yet"`、`copperLayers: 2`。
      必须 `pcb outline-set --points "[[0,0],[3937.008,0],[3937.008,3228.346],[0,3228.346]]"`
      并 `pcb stackup set --layers 6 --signal 15..18`。
    - **连接器对齐不能只靠 `--center`**：封装 anchor 与 bbox 中心差 **29.88 mil**，
      且 layer1 / layer2 **符号相反**（J1 anchor 比中心高 29.88、J2 低 29.88）。
      只用 `--center` 一次到底会把 J3 放偏 **(2, −59.9)**，B3 的「正反重合」直接破。
      **必须增量纠偏**：读实际 bbox 中心 → 算差值 → 再修，迭代到 <0.5 mil。
    - **坐标复核假 PASS**：`pcb list` 不加 `--include-bbox` 时 bbox 全 0，
      `if ctr is None: continue` 会跳过**所有**件 ⇒ 永远 PASS。
      必须 `--include-bbox` 并强制每件都核到，拿不到 bbox 就判 FAIL。

40. **🚨🚨 `--center` 没有偏移，但 `pcb list` 会读到陈旧 bbox（B13 板1 卡了 6 轮的真因）**：
    实测铁证：`pcb modify --center --x 1968 --y 2950` 后，bbox 中心实测**正好**
    `(1968.00, 2950.00)`，anchor 自动变成 2979.88（= 中心 + 29.88）。**零偏移、一步到位。**
    - **假象**：在「读 → 改 → 读」的循环里，第二次 `pcb list` 读到的是**上一轮之前**的
      bbox，于是算出的差值恒定 3.15（SOT-23）或 29.88（连接器），怎么迭代都不收敛，
      加 `doc reload` 也没用（这一轮读到的本来就是上一轮的结果）。
      ⇒ 误判成「`--center` 是按 anchor 定位」「封装有固有偏移」，还写了 offset 补偿，
      全是错的。**教训：先用一次最小实验（先读、再改、再读）确认 CLI 语义，
      不要在循环里靠残差推断。**
    - **正确写法**：每件**只下发一次** `--center`；全部下发完 → `doc reload` →
      统一复核一次。确有超差才按实测差值补第二次。
    - B13 板1 结果：`104/104 定位 + 4/4 连接器 + 108 件 bbox 复核 ≤2mil +
      J1-J2=0.00 / J3-J4=0.00 / y_top+y_bot=3228.00 + saved:true`，
      真实 DRC **Clearance=0** / Connection=570。

41. **板框/层数/连接器对齐的独立复核判据（不许只看 CLI 返回 ok）**：
    | 项 | 判据 |
    |---|---|
    | 板框已画 | `pcb dump` 输出里 **`partial` 字段消失**（没画时是 `["no board outline drawn yet..."]`） |
    | 六层 | `pcb dump` 的 **`copperLayers` == 6**（没设时是 2） |
    | 板框尺寸 | `pcb dump` 的 `outline` 顶层字段 |
    | 连接器成对 | 自己算 `hypot(J1-J2)<=1`、`hypot(J3-J4)<=1`、`J1.y+J3.y≈3228.346` |
    | 坐标 | `pcb list --include-bbox` 的 **bbox 中心** vs 目标，容差 2mil |
    注意 `pcb dump` 的顶层就是 `components`，**没有 `result` 包裹**；
    `pcb stackup get` 不是有效子命令（rc=1）。

42. **🚨 子代理落地的必须是对应板的「装箱定稿」坐标，不许和装箱重跑交错**：
    B05 板1 实战：子代理 14:06~14:09 落地用的是旧坐标，主控随后为修 K36/V9
    重跑了 `pcb_layout3.py`（坐标变了），EDA 里就成了**过期布局**。
    - **纪律**：凡是改了 `pcb_layout3.py`，必须先把**全批**装箱 + `verify_layout.py`
      全部重跑到 PASS（G1），**然后才**开始派发落地子代理。
    - 落地前子代理必须核对 `pcb_bN.json` 的 mtime 不晚于自己这次作业的开始时间，
      否则停手报「装箱已变更，需重新派发」。
    - 主控验收时必须**自己重新落地一遍**再核（因为无法保证子代理用的就是定稿），
      或至少比对 `pcb list` 的 bbox 与当前 `pcb_bN.json` 逐件一致（容差 2mil）。

43. **🚨 右侧走廊窄于 258 mil 时，Q 必然逃到 3300 mil 外的左走廊**：
    Q rot90 宽 126.174 ⇒ 一条 Q 车道 126.17，两条 258.35。
    旧代码只按 `corridor = 497`（2Q+2R）试一次，失败就退**全宽 3591**，
    结果 IC 右缘到 3531，走廊只剩 137 mil ⇒ 只放 1 条 Q 车道 ⇒ 其余 Q 全去左边。
    - 实例：B10 板2（IC 面积密度 74.8%），V9 报 8.3% 驱动件远置
    - **修法**：`cand_x1` 改成三档 `[REG_X1-497, REG_X1-258, REG_X1]`，
      中间档「2 条 Q 车道」是关键；B10 板2 用 258 档后 IC 右缘 3531→**3212**，
      Q10037/Q10033 都进了走廊，V9 归零。
    - 判据（`verify_layout.py` **V9**，已落地）：单列板 LED-驱动件
      `dx>1000mil` 的比例 **>5% 即 FAIL**（当前全批实测 1.1%）。
      双列板不适用（第 2 列 LED 在 x=185，结构性冲突）。

44. **🚨 连接器 `y_top + y_bot` 必须是 3228.3465，不是整数 3228**（B3 的实质）：
    `pcb_layout3.py` / `pcb_layout4.py` 原来写死 `J_TOP_Y=2993 / J_BOT_Y=235`，
    和为 **3228.0**，而真实板高 = 82mm = **3228.3465 mil**，差 **0.3465 mil**。
    - 前 3 块板落地后实测 `y_top+y_bot=3228.000/3228.346`，当时按「1 mil 容差内」
      放过了 —— 但 B3 的要求是「位置**完全重合**」，叠板咬合差 0.35 mil 就是没对上。
    - **修法**：`J_TOP_Y` 保持 2993（连接器 bbox 3188.117..3188.976 仍在板框内），
      `J_BOT_Y = 3228.3465 − 2993 = 235.3465`（bbox 底 40.229 > 边距 40，也在框内）。
      两个 layout 脚本都已改，`pcb_bN.json` 的 `conns` 会随之变成 235.3465。
    - **验收判据收紧**：`accept_landed.py` 的 A4 阈值从 1.0 mil 收到 **0.01 mil**，
      因为这是可以做到精确的常量，不该留公差。

45. **🚨🚨🚨 连接器对齐必须判「焊盘物理重合」，判 bbox 中心是假 PASS（最贵的一次谎报）**：
    用户指着 B05A-3 问「你他妈的连接器对齐了吗」，实测焊盘级结果：
    ```
    J1 vs J2: 物理焊盘位置相同的 0/60      J3 vs J4: 0/60
    J1 焊盘 y=2912.6 / 3133.1   J2 焊盘 y=2852.9 / 3073.4   → 整体错开 59.7 mil
    ```
    而我此前用「bbox 中心 == 目标」判 PASS，看到 `J1-J2=0.000` 就报了合格，**4 块板全是假的**。
    - **根因（封装几何）**：连接器双排封装，`anchor → bbox中心` 偏移 **±29.881 mil，
      符号随层翻转**（L1 +29.881 / L2 −29.881），而**焊盘质心 ≈ anchor**（差 ±0.03）。
      ⇒ bbox 中心重合 ⇔ 焊盘必然错开 **2×29.881 = 59.762 mil**。两者不可兼得。
    - **正确做法**（`pcb_land2.py` 已实现）：`pcb modify --center` 设的是 bbox 中心（K40），
      所以连接器的目标 bbox 中心要加层间修正：
      ```
      layer1: 目标 = 基准 y
      layer2: 目标 = 基准 y + 59.762        # 让焊盘与同侧 layer1 重合
      底部一对(J3/J4): 再整体 −59.762        # 让「J1焊盘质心 + J3焊盘质心 == 3228.3465」
      ```
      实测验证：J2 bbox中心放 3052.762（= 2993+59.762）⇒ 焊盘重合 **60/60、偏差 0.0000**；
      放 2993 ⇒ **0/60、偏 59.70**。
    - **验收判据（`accept_landed.py` A4 已改）**：
      比 `sorted(焊盘坐标集合)` 的交集数必须 `== 60`，且最大最近邻偏差 `<= 0.05 mil`。
      **绝不允许再用 bbox 中心判连接器**。
    - **已知几何副作用（不是违规）**：为让焊盘重合，layer2 连接器的**外壳轮廓**
      必然超出板框 19.65 mil（实测 J2 bbox 顶 3248.00 > 3228.346；J3 bbox 底 −19.65）。
      焊盘本身全在框内，**真实 DRC 实测 Clearance=0**，因此不判 FAIL，但要在日志里注明。

46. **`eda_drc.py` 跑之前必须让目标 PCB 页在前台，而官方桥没有 `openDocument`**：
    - 实测 `eda.dmt_SelectControl.openDocument is not a function`（K19 的同一批缺失 API）。
    - 正确做法：用第三方 CLI 切页 `easyeda doc switch <pcbUuid>`，且**目标 PCB 所属工程
      必须已在前台**，否则报 `no document named or with uuid`（K32）。
      跨工程要先 `project open --project-uuid <组uuid>`。
    - `eda_drc.py` 已内置：先 `easyeda doc switch`，再走桥跑 DRC。

47. **🚨 `pcb_layout3.py` 的全局 `CONNS` 与端板/中间板规则分叉（B10-3 假 PASS）**：
    `conns_for_board()` 只改了首/末板分支，中间板仍 `return CONNS`，而 `CONNS`
    还是旧的 `J2=J_TOP_Y / J3=J_BOT_Y`（同 y 四件）。
    - 后果：重排中间板时把正确的 `J2=3052.762 / J3=175.5845` 覆盖成同 y；
      A2 bbox 仍 PASS，但 A4 焊盘 0/60、`y_top+y_bot=3288.1`。
    - **正确常量**：`J1=[1968,2993,1]`、`J2=[1968,3052.762,2]`、
      `J3=[1968,175.5845,1]`、`J4=[1968,235.3464534,2]`。
    - 端板单面：首板 `J3=[...,235.346,2] + J4=[...,3052.762,2]`；
      末板 `J1=[...,2993,1] + J2=[...,175.5845,1]`。

48. **`accept_landed.py` A2 曾重复套层间修正**：`conns` 已是最终 bbox 中心
    （K45 的 ±59.762 已烘焙），旧 A2 仍对 J2 加 59.762、J3 减 59.762，
    把正确连接器判成 59.76 超差。已改为**直接比 `conns`**。
    判据仍以 A4 焊盘 60/60 为准。

49. **`pcb move --dx/--dy` 的符号**：脚本算出的 `delta = 当前 bbox - 目标`，
    要纠正必须传 `-delta`。传给 `pcb move` 的是“要移动的量”，不是“当前偏差”。
    批量移动后再 `save → reload → list` 复核；`move` 只适合**同 delta 且 rot/layer 已正确**的件，
    否则逐件 patch（rot/layer）再 `--center`。

50. **快速落地器 `reconcile/fast_land.py`**：按相同 bbox delta 分组，
    `pcb move --ids a,b,... --dx -delta_x --dy -delta_y` 一次搬一组；
    已对齐的件跳过；rot/layer 不符的件逐件 patch+center。
    52 板落地耗时从每件 12~20 s 降到整批约 40 min。
    验收仍必须 `accept_landed.py`（A1~A5）+ 后续 `eda_drc.py`。

51. **🚨 校验器 `verify_plan.py` 曾把 via↔track 判据写成 4.02 mil，真实规则是 5.98**：
    实测 DRC 规则里 track↔track=4.02，但 **via↔track / via↔via / 焊盘↔track 全是 5.98**。
    后果：B04 板4 有 2 处、板5 有 1 处 via-track 间距 **4.99 mil**，离线校验全报 0 error，
    EDA 实测 2 处 Clearance Error。已加 `VIA_TRACK_CLR = 5.98`。
    **凡改路由/校验器，必须用真实 `pcb drc` 复核，不许只看离线 verify。**

52. **`pcb rip-up` 之后必须 `save` + `doc reload` 再 `plan-apply`，否则假失败**：
    实测板4 rip-up 后立刻 plan-apply，报 `board does not match the plan … net C1_A2_D0
    length 8179.5 vs 5789.5`，重试 3 次都一样；而单独把这一个网 apply 又完全成功。
    根因是 CLI 自己的 `staleRisk`：rip-up 后引擎状态是旧的，长度核对拿旧铜算。
    **修法**：`chunk_apply3.py` 在应用前统一 `save → doc reload`。

53. **🚨 25 网一块的 `plan-apply` 仍可能把连接器写死（板5 实战 806s 超时 + 引擎卡死）**：
    板5 chunk(25 网) 跑了 806s 后 `pcb.line.create: DISPATCH_FAILED: connector did not
    respond`，随后所有调用报 `a write/document transition is being verified`，
    `doc reload` 也失败 ⇒ 只能 `tools/eda_recover.py --force-recover` 重启。
    **对策**：密集板用 **15 网/块**，每块 `plan-apply` 后立刻 `pcb save`（脚本已如此），
    崩了也只丢一块。重启后 windowId 会变，脚本里的 `WIN` 常量要重新patch。

54. **🚨 EDA 里的 SMD 焊盘比 dump 多边形「宽」约 0.5 mil，离线校验要留余量**：
    B09A-12 实测：离线 `verify_plan.py` 算 track-pad 5.415 mil（判 FAIL），EDA `pcb drc`
    报同两点 **0.544（10mil 单位）= 5.44 mil**，一致；但**布线器**当时用 `PAD_INFLATE=10`
    仍生成贴着焊盘的走线 —— 说明**布线器的焊盘模型**比真实焊盘小。
    - 对策：定点重布时 `ROUTE_PAD_INFLATE=14`（已做成环境变量），
      实测把这两处从 5.4 提到 6.26 mil，DRC 归零。
    - **写入验收闸门**：`apply_project.py` 现在**只写 `route_summary.errors==0` 的板**，
      `failed` 允许（难网按 F2 留给用户），但 clearance 错误必须为 0 才许进 EDA。
    - DRC JSON 单位注意：`minDistance / clearance / position` 都是 **10 mil 单位**
      （`0.59843` = 5.98 mil，坐标 `1770` 写作 `177`）。

55. **EDA 连接器在 CPU 打满时会整体失联（本机实测）**：46 块板并行布线（40+ 进程）
    时，`easyeda health` 的 `windows` 变空、`document.current` 超时；
    压到 **4~5 个布线进程**后恢复。**布线并发 ≤5，留 15 核给 EDA**，否则写入必然失败。
    写入器与布线器必须解耦（`sched.py` 只管布线，`drive.sh`+`apply_project.py` 只管写入）。

56. **🚨🚨 `plan-apply` 不删「计划里已不存在」的网的旧铜 → 残留铜造成 DRC Clearance Error（B05A-3 实战 20 处）**：
    一次写入只重写计划里列出的网；此前半成品计划写进去的网，若在新计划里变成
    `failed`/`lines: []`，其旧走线**留在板上**，和新走线重叠。
    - 实测：板上有 713 条走线，计划只有 698 条，多出的 15 条属 `SPARE_22/23/24/25/27/37`；
      DRC 20 个 `Clearance Error` 全部是 `Track to Track`、`minDistance=0`（重叠）、
      都在 Bottom Layer，并且其中一条线属于这些 SPARE 网。
    - **修法（`apply_plan.py` 已改）**：每次写入前先 `pcb rip-up`（无 `--net` = 全板清空，
      板框/锁定件安全）→ `pcb save` → `doc reload` → 再按 chunk 写整份计划。
    - 效果：B05A-3 重写后 **Clearance Error 20 → 0**（只剩未布线的 Connection Error）。
    - **判据**：写入后 `pcb track-list` 的 count 应与计划线段数一致（±几根），
      多出来的一定是旧铜。

57. **🚨🚨 A* 吞吐：这批板每块 116 个长连接器网，单边 30–50 s，pass0 跑不完预算（B05R~B10R 的"假失败"根因）**：
    实测：3514 mil 的边在空板上，`ASTAR_W=1.35` 要 **22–41 s**；
    `ASTAR_W=2.0` 只要 **4–6 s**（6.6 倍），`2.5` 再快一点但路径更绕。
    223~260 条边 ⇒ 旧配置 pass0 就要 1 小时以上，`--time 1800` 一到就把
    **没轮到**的网全标成 `failed` 输出，看起来像"25 个网布不通"，其实从没尝试过。
    - **对策（已落地，全部走环境变量）**：
      `ROUTE_W=2.0`（加权 A*）；`ROUTE_PASS0_EXPAND=250000`（pass0 廉价上限，
      失败只花几秒）；`ROUTE_ITER_EXPAND=1000000,3000000,8000000`（迭代逐级放开，
      只有真正待修的网才付 8M 的代价）；`ROUTE_ORDER=short`（短逃逸网优先，
      这类 171 mil 两焊盘网在空板上 0.2 s，排在长干线后面必被封死）。
    - 实测短网 `AUTO_5N2707` 等单网探针 0.2 s 布通 ⇒ **失败是排序/预算问题，不是几何无解**。
    - **进度必须可见**：`route_board.py` 现在 stream 路由器的 stdout（每条边/每 20 条边一行），
      不再 `capture_output` 静默 30 分钟。判据：日志里应持续出现 `pass0 n/N`。

58. **🚨 判「信号布线完成」的正确口径：DRC 的 Connection Error 必须只剩下电源网**：
    B06A-10 全布通（`failed=0`）后实测 DRC：`Clearance Error = 0`，
    `Connection Error = 153`，按网统计恰好是 **GND 102 + +5V 27 + +VLED 24**。
    - 电源网被布线器跳过（F1 交给铺铜），所以它们的焊盘必然报未连接。
    - **判据**：`Connection Error` 涉及的网络集合 ⊆ {GND, +5V, +VLED} ⇒ 信号布线完成；
      只要出现任何信号网名，就是真的没布通，不许当"正常"放行。

59. **🚨 `bad_nets()` 曾把 track-pad 错误整类丢掉（修复轮从不处理焊盘间距错误）**：
    `verify_plan.py` 的错误串形如 `AUTO_5N7995: track-pad clearance 5.768 < 5.98 vs Q601.3`，
    旧 `bad_nets()` 只在名字里含 `/` 时才收，于是这类网永远不会进重新布线队列
    ⇒ `route_summary.rounds` 恒为空、errors 恒为 3、`apply_project` 永远 SKIP。
    - B09A-12 当年是手工修的，B06A-10 又复现一次。**两个脚本（`route_board.py` /
      `repair_worker.py`）都已改成：冒号前那段就是网名，一律收。**
    - 修后 `repair_worker.py` 用 `ROUTE_PAD_INFLATE=14` 只重布 3 个网，
      B06A-10 **3 → 0**，一轮即清零。
    - **路由日志**：`route_edge` 的 per-edge 日志被 `lambda s: None` 丢掉了，
      所以「no path / seal」永远不出现在日志里。排查单网问题时必须临时把
      `log` 传进去，不要以为路由器没报错就是没失败。

60. **pass0 的扩展上限要按边长分档（实测）**：
    `ASTAR_W=2.0` 下，250k 只够短逃逸网，1800 mil 以上要 8M 才能一次成功；
    统一用小上限会迫使长边在 3 轮迭代里被**重复搜 4 次**（2.5+10+20+60 s）。
    现在按 `d<600 → 250k`、`600..1800 → 1M`、`>1800 → 8M` 一次给足，
    迭代上限仍按 `1.5M,4M,8M` 逐级放开。

61. **🚨 路由器 `stuck` 标记跨迭代残留 → 整批“假布不通”（B10A-2 实战）**：
    `router_neg18.py` 在低预算迭代里，若某网 `blockers_near` 找不到可 rip 的网，
    就把它加进 `stuck` 并 `continue`；但 `stuck` 是**在所有迭代之前初始化的**，
    下一轮（更高 expand cap）仍按 `n in stuck` 过滤掉它 ⇒ iter≥1 再也不试这个网，
    `cands` 空就 `break`，8M 预算根本没跑。
    - 实测：`ARGMAX_BUSY_N` 在空板 3M 就能布通（27.8s/15.5s），却被判 “no rip-able blockers -> stuck”，
      整网 0 线输出。修后 iter2（8M）**15 线布通**。
    - **修法（已落地）**：`for it in range(iters)` 循环体开头 `stuck=set()` 清零。
    - 判据：日志里出现 `[iter N] pending=X retried_fixed=0` 之后直接结束、且还有 pending，
      先怀疑这条，不要相信 “failed”。

62. **🚨 `pcb import-changes` 会把单个封装搬到板外（B10A-3 J20901 实战）**：
    导入把 64 脚模块排针 J20901 从 `rot=90 bbox(5..210, 0.9..3227)` 变成
    `rot=0 bbox(-5..3221, -421..-216)` —— **整个掉到板框下面**，其余 90 个器件零位移。
    - 后果：该连接器上的 9 个网全部 **1 秒内 failed**（目标焊盘在板外，A* 无解），
      看起来像“布线器不行”，其实是布局被导入打乱。
    - **纪律**：`import-changes` 后必须拿 **pre_import dump** 逐器件比 bbox 中心 + rotation
      （`designator` 对齐），不能只看 `verified:true`。
    - **修复**：`pcb modify --id <pid> --patch {"rotation":90}` 再 `--center` 回原 bbox 中心，
      save+reload 后按**焊盘集合**核 64/64（本次 0.000 mil）。

63. **🚨🚨 布线器/校验器共用的 inflation 常量**比真实规则小 → 离线 0 error 但 EDA 报 Clearance**：
    | 常量 | 现值 | 真实需要（10 mil 线） | 后果 |
    |---|---|---|---|
    | `TRACK_INFLATE` | 10.5 | 10 + 4.02 = **14.02** | 两线可贴到 11.31 → 1.31 mil 间距 |
    | `PAD_INFLATE` | 10 | 5 + 5.98 = **10.98** | 线-焊盘 5.37 mil |
    | `VIA_TRK_INFLATE` | 22.0 | 12+5+5.98 = **22.98** | via-线 5.617 mil |
    | `VIA_PAD_INFLATE` | 30 | 12+5.98 = 17.98（偏保守） | 连接器排间孔位被过度封死 |
    - `verify_plan.py` 用真实规则查，但**布线器按更松的模型生成**，所以“verify 0 error”
      只能说明“布线器看不见自己的错”。**EDA `pcb drc` 才是判据。**
    - 补布/返修时必须显式收紧：`--track-inflate 14.5 --pad-inflate 12 --via-trk-inflate 23`
      （`work/repair_serial.py` 已支持这三个参数；正常整板布线用默认值即可，事后逐网修）。
    - 反向注意：`TRACK_INFLATE=14.5` 会把 100 mil 节距连接器焊盘之间 50 mil 的缝封死，
      **整板重布不能用 14.5**，只能在单网补布时用。

64. **单焊盘网（seam net）不能算“布不通”**：B10A-1 的 52 个“受影响网”里 **13 个只有 1 个焊盘**
    （`/B10_S06_ARGMAX/BYTE0`、`GT`、`MAX31`…，只在 J3 出现，另一端在别的板）。
    它们本就不需要布线。统计目标完成度时必须先按 `len(pins)<2` 剔除，
    否则会把 13 个“无需布线”误报成失败，反过来逼着自己去硬压。

65. **本轮实测：底部 IC 行贴着连接器，逃逸缝只有 13 mil**：
    全部板的**第一排 IC `minY=444`**，而 J3/J4 本体上缘到 431 ⇒ 只有 13 mil。
    51~99 个连接器网要从这条缝里挤出去，**每板必然有 1~17 个网挤不过**（B09A-12 遗留的
    `FC_NW11`/`FC_WA_C2`/`FC_INDEX399_HI_N` 是同一原因）。
    想彻底解决只能动布局（IC 块整体上移 ~300 mil，顶部有 364 mil 余量），
    这属于**用户裁决项**，不要自行改已验收的布局。

66. **🚨 两个 connector window 注册时，`project info` 不带 `--window` 直接报 `AMBIGUOUS_WINDOW`**：
    实测 `easyeda health` 的 `found.raw.windows` 里同时存在 `27fdb896…` 和 `777f78fb…`，
    两个都指向同一个工程/文档，读写都 `ok:true`；但**不带 `--window` 的 `project info` 返回
    `ok:false, code=AMBIGUOUS_WINDOW`**。
    - 后果：`apply_safe.py` 的 `ensure_ctx` 拿不到匹配 context，就每轮跑
      `project open`(900 s) + `doc open`(900 s) ×5，**静默卡死 30 分钟**，日志只有第一行。
    - **对策**：`work/mywin.py` 新增 `EDA_WINDOW` 环境变量，**优先级最高**，直接返回该 id；
      所有长跑写入都用 `EDA_WINDOW=<从 health 取的 id>` 启动。`ensure_ctx` 现在**每轮打印**
      `ctx[i]: ok/proj/error`，且超时收到 180/600 s。
    - 判据：写入器日志若只有 `N nets …` 一行、没有 `ctx[0]`，就是在窗口识别里打转。

67. **🚨 `first_once.py` 的"间距必须为 0"判据会把最好的计划丢掉（B08A-6 实测）**：
    新计划 **215/215 网全布通、只剩 1 处 via-track 5.9 mil**，旧判据 `errors_after==0`
    不满足 ⇒ `kept-old`，**保留了只有 202/215 的旧计划**。
    - **改法**：`errors_after` 在 **1~4** 且 `failed_after < failed_before` 时，
      先对**出错的那几个网**用真实规则 inflation 返修（`fix_clearance.attempt` tight/loose），
      修到 0 才采纳（`accepted-after-repair`），修不到 0 才 `kept-old`。
    - 已有候选计划可直接用 `work/promote_plan.py <board> <candidate.json>` 提升（同样先返修、后安装）。
    - **通用原则**：判据要衡量"这幅图整体是否更好"，不能因为 1 个可修的小间距就把 13 个网的成果扔掉。

68. **🚨 P3 移动 J2 后，4 块末板的计划里还留着画向旧 J2 焊盘的填充铜**：
    实测 B05A-4 / B07A-4 / B08A-12 / B10A-4 分别有 **213 / 164 / 178 / 149 段**走线终止在
    "已经不存在的旧 J2 底边焊盘"位置，全是 `SPARE_xx` 填充网（无功能）。
    - **处置**：`work/drop_j2_nets.py "<boards>"` 把这些网的铜整网摘除（有备份 `.bak_p3_*`），
      之后重写才不会写进假铜。
    - **纪律**：任何"移动连接器/移动器件"的施工之后，必须检查**依赖旧焊盘坐标的计划铜**，
      不能只看 DRC（悬空铜本身不报错，但会占通道、并且该网另一端永远连不上）。

69. **🚨 空板重布的时间预算要按"边数 × 实测秒/边"给，2400 s 会假失败**：
    实测 B08A-6 首次 2400 s 只走完 pass0 100/305（8.9 s/边），B09A-9 2400 s 只到 40/241；
    预算一断，路由器把**没轮到的网全标 failed**输出，看起来像"布不通"。
    - 现在按 **7200 s** 派发；实测 B08A-6 280/305 只花 869 s（并行度合适时并不慢），
      **同一条板子两次耗时差 6 倍，取决于当时有几个路由进程在抢 CPU**。
    - 判据：日志 `pass0 N/M` 的 `pending` 不下降到个位数就结束 ⇒ 先怀疑预算，不要相信 failed 数。
    - 并发仍守 **≤5~6 个路由进程**（K55），并且留核给 EDA 写入。

70. **`B05A-2` 的 "pads not reached" 是模型/焊盘层面的系统性缺陷，不是路由失败**：
    新旧两版计划都有 **50 / 59 处 pads not reached**（涉及 67 / 75 个焊盘），
    而焊盘本身是正常的 63×63 mil DIP 通孔焊盘，不是坏数据。
    反复重布只会换一批"未到达的焊盘"，不会归零。
    - **处置**：保留间距为 0 的旧计划（功能 92.1%），按 F2 标记为硬网板，
      不再用整板重布去硬压；要彻底解决需要单独查 `verify_plan` 的 pad-reach 判据或用真实焊盘坐标重算。

71. **🚨🚨 `pcb dump` 把椭圆通孔焊盘的 width 写成 `1.6`（mm），离线校验就此失明（B05A-2 的 K70 真因）**：
    B05A-2 的 dump 里 262/567 个焊盘 `width=1.6 / height=63`（`shape:["ELLIPSE",1.6,63]`），
    即**宽度以 mm 记录、高度以 mil 记录**；真实焊盘是 1.6mm 圆盘 = **63×63 mil**。
    - 后果一：`verify_plan` / 路由器把它当成 1.6 mil 细条 ⇒ 走线直接压过焊盘，
      离线 **0 clearance error**，真实 `pcb drc` **866 个 Clearance Error**（全是 Track↔TH Pad，minDistance≈0）。
    - 后果二：K70 的 "pads not reached 50 处" 也是它 —— 1.6 mil 宽的焊盘永远"到不了"。
    - **判定**：`min(width,height) < 5` 且 `max >= 20` 的焊盘即中招，见 `work/dump_board.py` 的 slivers()。
      全批只有 B05A-2 一个板如此（其余 51 块 dump 的 sliver 数都是 0）。
    - **修法**：读入 dump 后 `width = height`（椭圆按圆盘还原）再布线/校验，
      现修正在 `work/b05a2_dump_fixed.json`；重布必须用修正后的 dump。
    - **纪律**：任何"离线 0 error 但 EDA 报几百个间距错误"的情况，先查 dump 里的焊盘尺寸分布，
      不要先怀疑布线器或布局。

72. **B05A-2 现状（2026-12-04）**：板上无走线（已 rip-up 回空板，Clearance=0），
    12-03 的旧计划是用坏 dump 布出来的（修正后离线 **142 个错误**：track-pad 128 / via-pad 5 / pads-not-reached 8），
    **不可写入**。必须用 `work/b05a2_dump_fixed.json` 整板重布后再写入。

73. **🚨 端板连接器翻面会**镜像焊盘行序**，不是只换层（B09A-1 实战）**：
    `pcb modify --patch {"layer":2}` 把 J3 从 L1 翻到 L2 时，封装被镜像：
    `pad30` 从 y=315.7 跳到 y=95.2，`pad29` 反之。焊盘整体位置范围不变，但**每个网络的焊盘换了行**。
    - 后果：翻面前布的铜全部落在"对调后属于别的网"的焊盘上，必须重布该连接器的功能网（B09A-1 是 49/50 个）。
    - **判定**：翻面后逐网比 `pad.net` 与 `plan` 的终点坐标，不能只看"DIC 变了层、位置没动"。
    - **正面证据（这才是整改对的根据）**：翻面后 `B09A-1.J3 ↔ B09A-2.J1` 由 **0/53** 变成
      **y 镜像 53/53**（`y1 + y2 = 3228.3465`），与已知正确的 `B05A-1.J3 ↔ B05A-2.J1` 完全同型。
    - **纪律**：端板连接器整改后，必须用"同网焊盘坐标是否满足 相同/镜像"复核接缝，
      不能只数网络交集（交集 50/50 只能证明网络集合一致，证明不了引脚对位）。

74. **连接器"全新验证"的正确判据（2026-12-05 实测，36/36 PASS）**：
    必须从 **EDA 现场读**（`pcb list --include-pads`），**不能拿磁盘 dump 判** ——
    B07A-1/B08A-1/B10A-1/B07A-4/B08A-12/B09A-12/B10A-4 的 dump 都显示"已修好"，
    实测 EDA 里仍是"正反面各一个、都在下侧（或都在上侧）"，全部不合格。
    - **结构**：首板 J3+J4 均在 L2（一下侧一上侧）；中间 J1/J2 上侧 + J3/J4 下侧，正反各二；
      末板 J1+J2 均在 L1（一上侧一下侧）。
    - **接缝**：恒为 **板N 的 J3 ↔ 板N+1 的 J1，50 网全对应**；位置关系只有两种：
      首板→中间 = 关于板心镜像（`y1+y2 = 3228.3465`）；
      中间→中间/末板 = 连接器行距平移（`|y1-y2| = 2817.4`）。
      **不要**用"层必须相反"去筛配对（首板→中间正是 L2↔L1，中间→中间实测是 L1↔L1 平移）。
    - 工具：`work/conn_audit_all.py --groups ...`（只读，逐板 `pcb list --include-pads`）。
    - **B04R_CONV1 当前在编辑器里打不开**（`project.open` 返回 false，manifest 里的
      uuid `f915e75a…` 现在指向 74CNN-BRD-1129）→ B04R 11 块板未纳入本轮验证，需先恢复工程。

75. **端板连接器整改后的必然后果**：翻面（`--patch {"layer":N}`）会镜像焊盘行序（K73），
    该连接器的功能网必须**重布**；只移动不动面的连接器（J4/J2，全是 SPARE）不影响布线。
    本轮已改：首板 B07A-1/B08A-1/B10A-1（J3 L1→L2，50 个功能网待重布）、
    末板 B07A-4/B08A-12/B09A-12/B10A-4（J2 L2→L1 下侧，仅 SPARE，无功能影响）。
    B09A-1 已整改并已重布（48/50，剩 FC_A2_6 布不通，F2 留用户）。

76. **🚨🚨🚨 连接器网表全批建错：接缝网被放在「碰不到的面/端」上（2026-12-05，第六次谎报的根因）**：
    用户当场指出「上板反面贴着下板正面」，实测 B05 四块：
    - **每道接缝的网全部挂在正面(L1)的连接器上**，反面(L2)的连接器上 49~50 个脚是 `SPARE_xx` 空名。
    - 板1.J3（反面、靠胶装端）的 50 个网，被抄到了 板2.J1（**正面**、靠**外侧**端）——
      面抄错（背面抄成正面）、端也对调（靠胶装抄成靠外侧），两者相距 2817.4 mil。
    - 板1.J4（反面靠外侧）的 49 个网，被抄到 板2.J2（**反面**靠外侧）——两张纸的反面贴不到一起。
    - 逐板统计：B05 四块 720 个连接器焊盘里 **588 个挂错网**。
    - 根因：`reconcile/conn_pinmap.py` 的 `assign_conn()` 把接缝网**按网名排序切成两半**，
      前 50 个塞「同一条边的第一个连接器」、其余塞第二个，**完全没有几何概念**；
      接缝大多 ≤50 网 ⇒ 第二个连接器恒空。验收时只比「两板网名集合是否相同」，
      所以 40 块板一路报 PASS（B8 之前的所有 PASS 全部作废）。
    - **已整改**：`render_group.assign_face/pin_order/conn_faces/build_connmap` 重写为几何模型，
      `conn_pinmap.py` 改为只调用这份唯一逻辑；B05 的 4 个 connmap 已覆盖。
      焊盘级自检（用 EDA 实测焊盘坐标）：3 道接缝各 120 个焊盘，**同坐标 120/120、网差异 0**。
    - **必守**：L2 的奇偶行与 L1 相反（K73），按引脚号把同一批网抄到反面会整体错开一行
      220.5 mil。必须先算物理槽位（按 x、y 排序）再映射到引脚号。
    - **未用到的脚现在留空网**，不再编 `SPARE_xx`：旧做法把同一块板两个面上的同名空脚
      当成一个网，布线器要跨整块板去连，K68 那 100 多段填充铜就是这么来的。

77. **🚨 原理图里连接器引脚的网络挂在「那条短导线」上，不在引脚、也不在标签上（2026-12-05 实测）**：
    - 连接器每个脚连出一条短导线，**网的真正载体是 `sch_PrimitiveWire` 的 `net`**；
      标签（`sch_PrimitiveAttribute`，key=`Name`）的 `parentPrimitiveId` 就是那条导线。
    - 所以改脚的网络 = `wire.toAsync().setState_Net(新网)` → `done()`，**不动几何、不动器件**。
      一次 `debug exec` / 桥 `/execute` 可以批量改几十个，整块板几秒钟。
      **不要**用 `sch disconnect` + `sch connect`：单脚 20~30 s，588 脚要 4 小时，
      而且连续写十几次就把宿主写路径卡死（`document.source.get` 超过 2 MiB 限制，
      之后所有写都 18 s 超时），只能重启 EDA。
    - **空网不能靠 setState_Net('') 或删导线**：两者都返回 `modify failed!`。
      删空网必须走 CLI：`easyeda sch prim-delete --ids <导线id列表>`（可逗号批量）。
      不清掉的后果：脚上挂着无网名的导线，导出网表会得到 `$1Nxxxx` 自动名，
      与目标（应为空）不一致。
    - **`primitiveId` 每次重新加载都会变**（EDA 重启/`doc reload` 之后旧 id 一律 `nf`），
      扫描必须每次现读，不能复用上次的 id。
    - 验据：改完 `easyeda sch netlist --doc <页>` 导出，逐脚比 `pinInfoMap[p].net`，
      四块板必须 **0 不一致**（含"应为空"的脚）。
    - 本轮 B05：原理图 4 块、连接器 720 脚，改后网表**全部与目标一致**；
      PCB 焊盘侧同口径复验 3 道接缝 120/120、网差异 0。

78. **🚨🚨 磁盘 `pcb_bN.json` 的 `conns` 是建板时的计划值，端板整改后全组过期（2026-12-05）**：
    B06~B10 共 42 块板，`pcb_bN.json` 里还有「首板 J3 在 L1、末板 J2 在 L2」的旧值，
    而 EDA 现场实测**已经全组合规**（首板 J3/J4 都在 L2、末板 J1/J2 都在 L1）。
    按磁盘算 `conn_faces` 会把 L1/L2 分错面，`build_connmap` 直接 `KeyError: 'J3'`。
    - **对策**：`render_group.conn_faces` 改为**优先读现场审计表** `work/<组>_conn_live.json`
      （`work/conn_audit.py` 只读生成，含每连接器 layer + 焊盘质心 + 每焊盘坐标/脚号），
      只有缺表时才退回磁盘。
    - **判据**：凡是要按「哪个连接器在哪个面/哪一端」算东西，数据源必须是
      `pcb list --include-pads` 的现场值，不是 `pcb_bN.json`。
    - 现场表同时给 `apply_padnets` 提供坐标定位（layer,x,y）+ 脚号，改焊盘网不再靠猜。

79. **🚨 长跑批处理必须带看门狗：EDA 会在连续写几十次后 `DISPATCH_FAILED: connector did not respond`（2026-12-05）**：
    B06/B07 原理图批改（每板 apply+save+netlist 三趟）跑到第 3～4 块时宿主失去响应，
    之后**所有**调用 18 s 超时（与 K77 的写路径卡死同源）。
    - **对策（`work/groups.py`）**：所有 CLI 调用走 `call()`：
      先 `easyeda health` 取窗口 → 失败且含 `DISPATCH_FAILED / got no answer /
      no active document / STALE_WINDOW / AMBIGUOUS_WINDOW / connector did not` 或超时
      → `tools/eda_recover.py --force-recover` → `project open` → 重试，最多 3 轮；
      单次调用有硬超时，**绝不无限等**。
    - 实测一次恢复 ~87 s，之后同一块板重跑即通过（重扫现场 → 重新应用 → 存盘 → 导网表）。
    - 所有脚本共用 `G.lock(tag)`（`edalock.py` 单写锁，E6）。
    - 批处理末尾必须**再跑一遍 dry 回归**（应为「需改 0」），证明存盘落到了盘上。

80. **🚨🚨 `ACTION_BUSY: a write/document transition is being verified on this window`
    是 **daemon 侧**的死锁，`easyeda daemon restart` 就解开 —— 千万别杀 lceda-pro（2026-12-05）**：
    中断一次 `pcb plan-apply`（超时/看门狗杀进程）之后，同一窗口所有带 `--doc` 的调用
    （含 `pcb list`、`doc reload`、`debug exec`）全部返回这个错误，**持续 20 分钟不自行恢复**。
    - 实测 `Get-Process lceda-pro | MainWindowTitle` = **`BM1746N1 | 嘉立创EDA(专业版)`**，
      也就是说**用户的工程就在 lceda-pro 里**，`tools/eda_recover.py --force-recover`
      会 `taskkill /IM lceda-pro.exe` ⇒ 直接杀掉用户的工作，**任何时候都不许用**。
    - 正确处置：`easyeda daemon stop` → `nohup easyeda daemon start &` → 等 `health` 有窗口
      （实测 ~20 s，windowId 会变，必须重新从 health 取）→ 带 `--doc` 的调用立刻恢复正常，
      `seq`/`seqAbandoned` 不变，文档没有丢。
    - `work/groups.py` 的 `recover()` 已改成「先 daemon restart，实在不行才碰应用」。
    - 判据：报错串里出现 `ACTION_BUSY` / `being verified` / `write path` ⇒ 是 daemon 死锁，
      不是 EDA 卡死，不要重启应用、不要怀疑板子。

81. **DRC 只输出「非零类别」——`drc` 里没有 `Clearance Error` 这个 key 就是 0 处**：
    `pcb drc` 的 `result.violations` 只列有错误的类别，所以
    `d.get('Clearance Error', 0)` 的语义是对的；但 **`drc` 整个为空 == DRC 根本没跑成**。
    2026-12-05 就栽在这：写入器 `rc=1`、0 秒返回、`drc={}`，判据 `.get(...,0)==0` 直接报 PASS，
    41 块板「1 秒全 PASS」全是假的。**判据必须是 `rc==0 and tracks and drc and Clearance==0`。**
    另外 `result.binding` 里的 `Netlist Error`（Import Changes 差异）实测在
    原理图/PCB 逐脚网名 **626 脚全等、差异 0** 的板上也会出现 1 个，属陈旧标记，**只登记不判 FAIL**。

82. **🚨 布线器读焊盘的 `shape[1]/shape[2]`，不是 `width/height`（K71 的修正版）**：
    `router_v18.pad_box()` 是 `sh = pad['shape']; w,h = sh[1],sh[2]`，
    `verify_plan.pad_polygon()` 才优先用 `width/height`。
    ⇒ 修滑条焊盘（`["ELLIPSE",1.6,63]`）**必须同时改 shape 数组**，
    只改 w/h 会让路由器的焊盘模型还是 1.6 mil 宽，布出来的线压过焊盘：
    离线 verify 报 **135 处 track-pad（含 −3.0 负间距）**，怎么重布都不收敛。
    - 全批扫描判据：`len(shape)>=3 and min(shape[1],shape[2])<5 and max>=20`，
      46 块 dump 里只有 B05A_POOL1_b2 有（262 个焊盘），已就地修正。

83. **空板单网能布通 ⇒ 失败是拥塞/模型问题，不是几何无解（判据要照这个做）**：
    B06A_b2 有 70 个失败网，`--seed`（全空）+ `--only`（只这一条）实测
    **1.4 秒布通、2 段 0 过孔**。所以不要拿「failed 数」当几何结论，
    先做单网空板探针，再决定是重布还是动布局。
    - 拥塞主因（实测）：DIP 相邻焊盘净空 **37 mil**（真实规则下够过 10 mil 线），
      但路由器 `PAD_INFLATE=10` + `ROUTE_STEP=10` 把可用带宽压到 17 mil 且网格错位 ⇒ 封死；
      `VIA_PAD_INFLATE=30` 更狠，连"从 DIP 焊盘旁边打过孔换层"这条标准逃逸路都堵死
      （真实只需要 ~12，实测放宽到 13 后 pass0 的 pending 从 257 掉到 187）。
    - 结论：**长边用 step 10 提速，但真正决定成功率的 inflate 模型要按真实规则收紧**。

84. **布线看门狗要看 CPU，不能只看日志 mtime**：
    `iter` 阶段单网 8M 扩展可以几分钟不打印，日志 40 分钟不增长是正常的。
    2026-12-05 按 mtime 判卡死，把 B06A_b3 / B09A_b3 / b4 / b5 四块正在算的板全杀了
    （既丢时间又留半成品）。
    - 正确判据：`log mtime` 不涨 **且** 进程累计 CPU（`KernelModeTime+UserModeTime`）
      在 10 分钟内涨 < 200（100 ns 单位）才算死。
    - 另外：`apply_all` 杀子进程时只杀 python 父进程会留下 `easyeda.exe` 孤儿请求，
      进而制造 K80 的 daemon 死锁 ⇒ 必须 `taskkill /T` 或先杀 CLI 子进程。

85. **每块 `plan-apply` 之后只 `pcb save`，不要 `doc reload`（写板速度差一倍，
    而且 reload 正是 `save/reload failed at chunk N` 的失败点）**：
    `apply_plan.py` 原来每块都 save+reload（实测 40~80 s/次），14 块的板光重载就要 10~19 分钟。
    - 实测 `save/reload failed at chunk 6` → daemon 进 ACTION_BUSY（K80），整块作废。
    - 改成：rip-up 之后 reload 一次（K52 要求）→ 每块只 `save` →
      若下一块 plan-apply 报 `does not match the plan` / `staleRisk`，再 reload 重试 →
      全部块写完 reload 一次供 track/via/DRC 读数。
    - 判据：`apply_cNN_reload.txt` 不再逐块出现；写一块 14 块的板从 ~20 分钟降到 ~10 分钟。

86. **v2 模型实测收益（VIA_PAD_INFLATE 30 → 13）**：
    B09A_FC2_b2 从「137 布通 / 65 失败」变成「**192 布通 / 10 失败**」（95.0%），
    离线复算 errors=0。这是本轮成功率从 87.8% 往上走的主要手段，优先级高于动布局。
    - 重布必须写到 `out_v2/`，用 `work/promote_v2.py` 复算（verify_plan）后才安装，
      安装会删掉该板的 `apply_apply_summary.json`，让 `apply_all --skip-done` 重写。

87. **`ACTION_BUSY` 还有第二层：daemon 重启解不开时，把「我们自己的」窗口提到前台 + 等 6 分钟（2026-12-05 实测）**：
    16:10 中断一次分块写入后，同一窗口连续 6 分钟所有带 `--doc` 的调用都是
    `a write/document transition is being verified on this window`，**重启 daemon 无效**
    （重启后 windowId 变了还照样报）。逐条试过并记录：
    - 杀 daemon/重启 daemon：windowId 变了，仍报 → 说明标记不是 daemon 内存态。
    - `doc reload` / `debug exec` / `doc open`：全被同一守卫挡回。
    - 窗口在**后台被完全遮住**：连接器日志里 `liveness lost: 3 pings unanswered -> reconnect`
      循环刷，说明后台窗口的 handler 会 wedge（连接器自己的提示也这么说）。
    - **有效组合**：`SetForegroundWindow(我们那个窗口句柄)`（按标题前缀 `B06R_CONV2` 匹配，
      绝不能碰 `BM1746N1`）→ 等 ~6 分钟 → 自己恢复，`doc ready` 返回
      `pcb <uuid> is readable: 66 stable components`。
    - 已落地：`work/groups.py` 的 `focus_window(prefix)`，`recover()` 里 daemon 重启后调用；
      **只在恢复流程调用**，不要每块板都抢一次焦点（会打断用户）。
    - 用户 BM1746N1 与我们的窗口在**同一个 lceda-pro 进程**（实测两个窗口 tid 相同），
      所以「关掉我们那个窗口」也等于动用户的进程，别试。

88. **🚨🚨 `ROUTE_VIA_PAD_INFLATE` 从 2026-12 起一直是空操作，K86 的因果结论是错的（2026-12-05 自查）**：
    `router_v18.py` 里写的是硬编码 `VIA_PAD_INFLATE = 30.0`，全仓没有任何地方读这个环境变量。
    所以 route_v2 那批「13」根本没生效；B06A_b2 70→30、B06A_b5 38→9 的真实原因是
    **`ROUTE_W=2.0` + `ROUTE_ORDER=short` + `--time 7200` 给了足够预算**（K57/K60/K69）。
    - **合法下限必须按真实规则算**：`VIA_PAD_INFLATE ≥ VIA_R + PAD_CLR = 12.01 + 5.98 = 17.99`。
      **13 是违法行为**（过孔边缘离焊盘 0.99 mil），幸好从没生效过；`30` 则把 DIP 焊盘
      旁边的换层逃逸整片封死（K83）。
    - 已改：`VIA_PAD_INFLATE = max(env ROUTE_VIA_PAD_INFLATE or 30, VIA_D/2+PAD_CLR)`
      —— 环境变量真正可调，且**任何传入值都会被钳到 ≥17.99**，不会再有人配出违法模型。
    - 其余常量的真实下限（线宽实测 `TRACK_W=6.0`，不是 10）：`TRACK_INFLATE ≥ 3+3+4.02=10.02`
      （现值 10.5 合理）、`PAD_INFLATE ≥ 3+5.98=8.98`（现值 10）、
      `VIA_TRK_INFLATE ≥ 12.01+3+5.98=20.99`（现值 22）。**只有 VIA_PAD 一个在浪费 12 mil 通道。**
    - 教训：**改模型参数后必须证明它真的被读到**（打印生效值 / 在代码里断点），
      否则会把「预算变多」误记成「模型变好」，后面所有推理都建在假前提上。

89. **`apply_plan.py` 的 `UnboundLocalError: dt` 会让写板「1 秒假失败」（2026-12-05，害了 9 块板）**：
    「工程已在前台」分支里 `log(f'... ({dt:.0f}s)')` 用的是 `cur_ctx()` 内部的局部 `dt`，
    外层没有这个变量 ⇒ 每次都在 `project info` 之后立刻抛异常退出，summary 不写、
    `tracks=None`，从外面看就像「写板失败」。修法：`cur_ctx()` 把 `dt` 一起返回。
    - **纪律**：写板脚本**必须把子进程 stdout 落盘并在失败时打印末 12 行**
      （`work/apply_serial.py` 原来 `communicate()` 拿到输出就丢掉，
      导致 9 块板 0 秒失败却看不到任何原因，只能靠手工重跑复现）。

90. **🚨 三处「重复进程」事故（2026-12-05 18:00-18:10）：我先后启动了 2 个写板器、2 个 route_v2 队列**
    - 两个 `apply_all.py` 同时在同一个窗口 plan-apply ⇒ 连续 `doc open: connector did not
      respond — context deadline exceeded`，我为了收拾又去 `taskkill`，把 daemon 一起带走
      （端口 60832-60841 全拒），来回浪费 40 分钟。
    - 罪魁：`nohup ... &` 起后台任务后**没有检查上一次是否还活着**就再起一次。
    - **已落地 `work/writer.py`**：写板唯一入口，用 `.work_route_20261205/writer.pid`
      做互斥，发现活着的写板器就直接退出（并打印它写到哪儿），**不重启、不杀任何东西**。
      所有写板一律 `python work/writer.py --chunk 15 --skip-done`，不许再直接调 apply_all。
    - 判据：`Get-CimInstance Win32_Process` 里 `apply_all.py` / `route_v2.py` /
      `route_board.py` 各自**至多 1 个**（`work/procs2.py` 已能列出重复板）。
    - **杀进程纪律**：`taskkill /T /F /PID` 会连子进程一起杀；写板器的子进程正是
      `apply_plan.py`+`easyeda.exe`，把它们杀掉就会留下 daemon 死锁。
      所以**中断写板前先确认 pid 是 `apply_all` 而不是 `apply_plan`**。

91. **K90 补充：`eda.lock` 被死的 pid 占着时，10 秒后 edalock 会自动清；不要手动 `rm` 抢跑**
    实测手动 `rm eda.lock` 后再起写板器，会和「刚被 kill、还没退干净的 apply_plan」
    抢同一个窗口，直接回到 K80 的 ACTION_BUSY。正确做法：等 `edalock.py status` 自己变 free。

92. **🚨🚨 `route_board.py` 的选优口径把「全布通但几处间距」判输给「14 个网没布」（2026-12-05）**：
    旧评分 `score = 10*errors + failed`。B08A_FC1_b6 实测：
    - r3：`failed=14 / errors=0` → score 140
    - r4：`failed=0 / errors=6` → score 60  …… 其实 60 < 140，所以 r4 会被选中？
    实测最终 `plan_final.json` 是 r3 的（errors=0 failed=14）。核对代码：`best` 初值用的是
    `10*n + len(failed)`，而迭代里 `score` 也是同一个式子 —— 所以问题不在大小比较，而在
    **`plan_path = npath` 无条件前进**：下一轮的 seed 用的是「刚跑完那轮」而不是 best，
    一旦最后一轮退步，best 就永远停在中间某一轮；而 `final_plan` 是从 `best[1]` 拷的，
    只有 score 严格变小时才更新。真正要修的是**评分口径本身**：
    功能优先 —— 先比未布通网数，再比间距错误。
    - 已改：`score = (len(failed), n_errors)`，`best` 初值同步为 `(len(failed), n)`，
      停止条件改成 `best[0] == (0, 0)`。
    - 影响面：这条口径决定了「一块板到底交几个网给用户手补」。按旧口径，
      只要有一轮把间距压到 0，哪怕丢掉 14 个网也会被当成最好结果。

93. **写入正确性的强判据：`DRC 非电源未连网数 == 计划 failed 数`（2026-12-05 实测两块板精确吻合）**
    - B06A_CONV2_b2：计划 `failed=30` → 板上 `Connection Error` 里非电源网 **正好 30 个**，
      铜 2370 段 / 352 孔写入，仅 1 处间距错误。
    - B05A_POOL1_b2：计划 `failed=15` → 板上未连信号网 **正好 15 个**，铜 1007 段 / 129 孔。
    - 这条吻合说明「计划里标 failed 的网确实一个都没写、标好的网确实全写进去了」，
      比单看 tracks 数量更有说服力。凡出现「未连信号网数 > failed 数」，
      就是写入丢了网（回到 K56/K90 那类问题），必须重写。

94. **🚨🚨🚨 难网的主因就是「预算不够」，不是几何无解（2026-12-05 18:30 铁证）**
    `B08A_FC1_b4` 在 v1 是 **28 个失败**，v2 用同样几何、同样 dump、只改
    `ROUTE_W=2.0 + ROUTE_ORDER=short + --time 7200`，结果：
    - **r1 一轮就 failed=[]（187 网全布通），耗时 1757s，只剩 2 个间距错误**
    - r2 用 2 秒修掉那 2 个 → `errors=0 failed=0`，segs=1454 vias=274
    - 合计约 30 分钟/块，而 v1 的 2400s 预算只能跑到 pass0 的 100/227。
    - 结论：**过去 550 个「失败网」绝大多数是路由器被墙钟掐断后把没轮到的一次性
      标 failed**（K57/K69 早就写过，但没有这次这么干净的对照）。
    - **纪律**：任何整板重布一律 `--time 7200`，`--rounds 3`；
      判「布不通」之前必须先有一次跑满 7200s 的记录。
    - 并行度：3 块板同时布（每块 1 个 router_neg18 进程）在 20 核机器上实测
      单块约 30 分钟；4~5 块会把单块拖到 1 小时以上（K55/K69 的 6 倍波动）。

95. **🚨 网名含 `/` 让「按 `/` 拆两网」彻底失效（2026-12-05）**：
    `verify_plan` 的 track-track 错误串是 `网A/网B: ...`，而本工程的网名**自己就带 `/`**
    （`/B06_S08_CONV2/C2_B1_2`）。两网拼接后是 `A//B`（中间两个斜杠），
    `head.split('/')` 会得到一堆空串和碎片，一个真网都匹配不上
    ⇒ `repair_candidate.py` 第一次跑时「犯错网=[]」，三档返修全部
    `target nets not in plan`，看起来像「修不了」，其实是**网名解析错**。
    - **正确做法**：用「计划里的真实网名集合」做**前缀贪心匹配**（长的先试），
      一次吃掉一个完整网名，再跳过中间的分隔 `/`。
    - 判据：解析结果必须每个元素都 `in plan_nets`；有落空就打印「无法定位错误网」，
      **不许静默跳过**（静默跳过会让「返修没产出」被误读成「几何无解」）。

96. **⚠️ 纠正 K65/K96 之前的「接缝网结构性布不通」判断（2026-12-05 18:35）**：
    我曾在 18:00 左右写下「550 个失败网里 91% 是接缝网，底部逃生缝只 49 mil，
    这是布局通道问题，必须动布局」。**这个判断是错的**，同一批几何实测：
    - `B08A_FC1_b4`：28 失败 → **0 失败 / 0 间距错误**（只有 7200s 预算）
    - `B06A_CONV2_b4`：31 失败 → **0 失败 / 0 间距错误**
    两块都是接缝网占绝大多数，都在**没动任何布局**的情况下布通了。
    - 真因是「离线布线的墙钟预算不够，路由器把没轮到的一次性全标 failed」（K94）。
    - **纪律**：在拿到一次 `--time 7200 --rounds 3` 的完整结果之前，
      **不许**把失败归因为「几何/布局不可解」，更不许据此动布局。
      把「预算不足」误判成「结构冲突」会直接导致去挪 IC，那是不可逆的破坏。

97. **两类「布不通」必须分开处置（2026-12-05 18:40 实测对照）**
    | 现象 | 实例 | 真因 | 处置 |
    |---|---|---|---|
    | 给足 7200s 就布通 | B08A_b4 28→0、B06A_b4 31→0、B10A_b2 24→0 | 预算被墙钟掐断 | 直接重布，`--time 7200 --rounds 3` |
    | 给足预算仍不降 | B06A_b2 30→30、B06A_b5 9→9、B08A_b6 14→14、B09A_b2 10→10 | **局部拥塞**：一轮只能 rip 8 个邻居，29 个网同时抢同一条缝时换不出空间 | 提高 `rip_max`（8→16）+ 加轮次；仍不行才考虑动布局 |
    - 判据：看 `route_summary.rounds` 的 failed 是否随轮次下降。**三轮都是同一个数字**⇒ 局部拥塞，别再盲目加预算。
    - `B06A_b2` 的 30 个失败里 **29 个全来自 `B06_S08_CONV2` 一个功能块**，
      且都是「J3 接缝焊盘 ↔ 板中部 IC」的长网 —— 这就是局部拥塞的典型指纹。

98. **🚨 全批 10 颗背面件的跨层短路（3.85~0.00 mil），以及位移的正确解法（2026-12-05 19:00）**
    `work/sweep_xlayer.py` 扫描（**必须排除 J1~J4**，连接器正反重合焊盘是 B3 要求，
    不排除会全批 46 块误报）结果：**7 块板、10 颗背面件**与正面 DIP 通孔焊盘 <5.98 mil，
    其中 `B08A_FC1_b7` 有 **5 处 0.00 mil**（Q603/R603/R625 直接压在 U9099 焊盘上）、
    `B06A_CONV2_b8` 有 2 处 0.00 —— 写进 EDA 就是**真短路**。
    - **为什么装箱没拦住**：`pcb_layout3.py` 的跨层检查（K24/V8）只算「焊盘 bbox 到焊盘 bbox」，
      而这批件落在 `x 438..519`，正对**竖放 DIP-16 的右列通孔焊盘（x=538）**，
      SMD 焊盘边缘与 TH 焊盘圆边只差 3.85 mil，落在 6.0 阈值边缘。
    - **沿 y 平移是错的**：DIP 脚距 100 mil、装箱栅格 40 mil，`+40` 正好踩到**下一颗脚**，
      复核时仍是 0.00（我第一次就这么干，扫出 6 块板全部 0.00）。
    - **正解是横向 `dx -40`**：把件挪出通孔焊盘那一列（挪到 DIP 塑料本体投影区，本体不导电）。
      实测 8 块板最小跨层间距从 0.00~5.9 提升到 **11.3~31.6 mil**。
    - 已改 `pcb_bN.json`（备份 `.bak_xlayer`，只在 `parts` 列表里改 `x`/`y`，
      **同时写 X+Y**，G4）。
    - **`verify_layout.py` 吃的是 `[{des,x,y,...}]` 格式，不是 `pcb_bN.json` 的 `parts/ref`**；
      用转换器喂进去时 `kind` 会丢，导致「模块不就近的 LED」误报 ——
      该 FAIL 在**改动前就存在**（已用 `.bak_xlayer` 复跑确认），不是本次引入。
      本次验收用**逐焊盘跨层间距**独立复核。

99. **EDA 写入期间，路由并发必须 ≤1（2026-12-05 18:50 实测）**
    写 B06A_b7 时 `doc ready` 连续回 `ACTION_BUSY: a write/document transition is
    being verified on this window`，但**我并没有中断任何写入**——写板进程一直活着。
    当时 3 个 `router_neg18` 在跑、CPU 64%。杀掉 2 个、只留 1 个之后，
    写板在 1 分半内恢复（c02 正常下发）。
    - 真因：连接器的写入回读有超时预算，CPU 被抢满时回读超时 → 守卫标记不撤 → 后续全堵。
    - **纪律**：`writer.py` 在跑时，`route_v2`/`route_missing` 的并发**固定为 1**；
      K55 说的「≤5」只适用于「不写板、纯离线」的时段。
    - 判据：`ACTION_BUSY` 且写板进程还活着 ⇒ **先降路由并发**，不要重启 daemon
      （重启会把正在写的这一块板弄成 save 失败）。

100. **微移背面件后必须「写 EDA → 重导 dump → 重布」三步齐全（2026-12-05 19:05）**
     已改 `pcb_bN.json` 的 8 块板（B06A_b2/b5/b8、B08A_b3/b6/b7/b9、B09A_b2）中，
     有 5 块板上的微移件连着**已布好铜的信号网**：
     | 板 | 件 | 受影响信号网 |
     |---|---|---|
     | B06A_b5 | R439 | LEDPWR_A（9 段） |
     | B08A_b3 | R441 | LEDPWR_A（10 段） |
     | B08A_b7 | Q603 | AUTO_4N176_A51463（3 段）、AUTO_4N177（7 段） |
     | B08A_b7 | R603 | AUTO_4N176_A51463（3 段） |
     | B08A_b9 | R538 | LEDPWR_A（13 段） |
     微移只改了**磁盘坐标**，EDA 里还在原位；而计划里的铜是按**旧焊盘位置**算的。
     - **必须**：`work/apply_xlayer_eda.py`（写 EDA + 复核 bbox）→ 重导 dump →
       重布这 8 块 → 写板。少一步，写进去的铜就会悬在旧焊盘上（K68 同一类问题）。
     - 顺序不能反：先重布再写 EDA，会按新坐标连到旧位置焊盘，写入必错。

101. **`ACTION_BUSY` 在本轮的第 3 种成因：`plan-apply` 卡在重试循环里（2026-12-05 19:10）**
    写 B06A_b7 的 c04 时，`ACTION_BUSY` 持续 **8 分钟**不撤。排查：
    - 写板进程活着、CPU 0.47s（在等 CLI 返回），不是我在后台戳它；
    - 已把路由降到 1 个、又降到 0；已将我们的窗口提到前台 → 都无效；
    - `apply_plan` 的 `apply()` 里 plan-apply 有 **3 次重试 × 1500s**，
      每次失败都重新进守卫 ⇒ 只要第一次回读超时，后面就在自己制造的 BUSY 里打转。
    - **有效处置**：①`taskkill /T /F` 写板进程（不是只杀 apply_plan，会留孤儿）
      → ②`easyeda daemon stop` + `daemon start`（**绝不碰 lceda-pro**）
      → ③等 health 出新 windowId（会变）→ ④用 `EDA_WINDOW=<新 id>` 重启 `writer.py`。
      实测全程 40 秒恢复，`pcb ready` 正常，已写的板（c00~c03）仍在盘上。
    - **教训**：`plan-apply` 的重试次数对「守卫型失败」是**有害的**——它把 8 分钟
      变成无限循环。看到 `ACTION_BUSY` 且写板进程 CPU≈0，就直接重启而不是等。

102. **🚨 `ensure_project` 用「所有窗口的工程并集」判「是否已打开」→ 跨组写板必白跑（2026-12-05 19:21）**
    写 `B06A_CONV2_b4` 时日志出现 `project open 返回 false，但工程确实已打开，继续`，
    紧接着 `doc open` 报 `no document named or with uuid "1384c5a1cce37c0e"`。
    - 根因：`current_projects()` 返回的是**全部连接器窗口**的 projectUuid 并集。
      用户窗口 `BM1746N1` 一直在，加上 daemon 重连留下的退役注册项，
      这个并集里就会出现目标 uuid ⇒ 「已打开」判断成立、直接 return，
      而 `easyeda` 实际还停在上一个组（B05R_POOL1），自然找不到 B06A 的页。
    - 修法：新增 `groups._my_project_now()`，**只认我们那个窗口**
      （有 `EDA_WINDOW` 按 id 精确匹配，否则取非 BM1746N1 的第一个），
      `ensure_project` 的开头判断和 `returned false` 分支都改用它。
    - 判据：写板日志里不该再出现「返回 false，但工程确实已打开」紧接着 doc open 失败。
      跨组（B05→B06→B07…）连续写时，每换一组都必须真的 `project open` 一次。

103. **🚨🚨 `plan-apply` 的块大小必须 ≤6 网，15 网会周期性把 daemon 写死（2026-12-05 19:34 实测）**
    今天 `ACTION_BUSY` 反复出现的**真正共同点**：每次都是在 `apply()` 里跑一个
    **15 网**的 chunk。`B06A_CONV2_b4` 在 chunk=15 下卡 c00 超过 4 分钟且永不返回；
    同一块板、同一份计划、同一窗口，改成 **chunk=6** 后：
    **4 分钟写完 2 块并正常进入第 3 块**。
    - 机理：plan-apply 内部要等引擎回读确认，网数越多单次事务越久，
      超过连接器的回读预算就进 `being verified` 守卫，之后就再也回不来
      （K80/K87/K101 都是它的表现形式）。
    - **纪律**：`writer.py` 一律 `--chunk 6`；15 那个值只适合早期空板/低密度板。
    - 代价：块数变多（175 网 → 30 块），但每块 30~60 s，整体反而更快，
      而且崩了最多丢 6 个网的重写量。

104. **✅ 全链路首次闭环（2026-12-05 19:43）：`B06A_CONV2_b4` 31 失败 → 0 失败 → EDA 写入 PASS**
    ```
    plan: 175 网 / 1324 段 / 272 孔   (v1 failed=31 → v2 failed=0, errors=0)
    写板: 809s, tracks=1329 (计划 1324, +5 为 normalize 拆分) vias=272
    DRC : {'Connection Error': 111, 'No Connection': 111}
          —— **没有 Clearance Error 这个 key = 0 处**（K81）
          非电源未连信号网 = 0
    ```
    这条闭环证明了三件事可以同时成立：
    1. 给足 `--time 7200` 能把 31 个"失败网"全部布通（K94）；
    2. `(未布数, 间距错误)` 的选优口径能选对轮次（K92）；
    3. `--chunk 6` 能让 plan-apply 稳定写完 175 网不触发 ACTION_BUSY（K103）。
    **这就是后面所有板的标准作业路径。**

105. **`--doc guard` 需要「前台文档」，长跑写板必须能自愈窗口 id（2026-12-05 19:55）**
    现象链：`plan-apply` 本来是 6 网/块、稳的，但某一块开始报
    `pcb.line.list: --doc guard: document.current failed: window "<旧 id>" is not connected`
    或 `document.open failed: connector did not respond — context deadline exceeded;
    target UUID not confirmed by readback (read error: No active document.)`
    - 两个独立原因都会产生这个串：
      ① **窗口 id 过期**（daemon 每次重连都换，实测 19:30 的 `e059cf96` 到 19:49 就废了）；
      ② **`doc open` 本身偶发超时**，文档暂时失去前台焦点。
    - 已给 `apply_plan.run()` 加自愈：检测到 `is not connected` / `STALE_WINDOW` 就
      调 `win.live_window()` 重新解析，**把同一条命令用新 id 重跑一遍**；
      `_main()` 开头也无条件用活窗口覆盖调用方传入的 id。实测自愈后能继续写完。
    - 对 ② 的兜底是 `apply()` 的**逐网重试**：整块失败会把 6 个网拆开一个个 apply，
      实测能救回来（写出 12 段 + 2 孔，`otherNetsIntact: true`），之后各块自动恢复。
    - **判据**：看到 `apply_cNN_s_apply.json` 出现，说明该块走了逐网路径——
      慢但不丢功能；只要后续 `apply_cNN_apply.json` 里 `ok: true` 就正常。

106. **🚨🚨🚨 `apply_plan.py` 的 `base` 同时带 `--project-uuid` 和 `--project` → `plan-apply` 永不返回（2026-12-05 20:30，今天所有 ACTION_BUSY 的真正源头）**
    ```python
    common = ['--doc', pcb, '--project', proj, '--window', win]
    base   = ['--project-uuid', proj] + common + ['--layer-map', LAP]   # ← BUG
    ```
    `plan-apply` 只认 `--project-uuid`；`--project` 是给 save/doc/drc 用的。
    两者同时出现在一条命令里 ⇒ **命令直接不返回**（不是报错，是挂着）。
    - 后果链：卡住的 plan-apply 让引擎长期停在「转换中」→ `ACTION_BUSY` 守卫永不撤销
      → 之后所有带 `--doc` 的调用全废 → 我只能重启 daemon → 下一块板同样再卡一次。
      这就是**今天反复出现、被我误诊为 CPU/后台窗口/块大小问题的那个症状的总根源**。
    - **确诊证据**：同一份 `apply_c00_chunk.json`、同一 daemon、同一窗口，手工只带
      `--project-uuid` 单发 ⇒ **立刻成功**（`passes: 1`、`viasCreated: 5`、
      `otherNetsIntact: true`）。改掉 base 后就正常。
    - 修法：`base = ['--doc', pcb, '--project-uuid', proj, '--window', win, '--layer-map', LAP]`，
      不再拼 common。
    - **教训**：CLI 命令参数必须**逐条打印出来核对**，不能靠「拼起来看着像对」。
      「命令不返回」这种症状要先怀疑**参数冲突**，而不是怀疑 EDA 卡死。
      K103（chunk 6）虽然不是根因但仍然是好实践（单块事务更短，崩了丢得少），保留。

107. **K100 三步必须合成一次持锁执行（`work/xlayer_full.py`，2026-12-05 20:40）**
    微移背面件涉及三件互相依赖的事：①写 EDA（`pcb move`）②重导 dump ③重布。
    早期把它们拆成三个脚本，问题是**每个脚本各自取 edalock（跨进程不可重入）**，
    中间的空档一旦插进写板器，写板器就会按**旧 dump 的焊盘坐标**生成的计划去写，
    铜落在旧焊盘上 —— 这正是 K68/K100 那类"悬空铜"。
    - 现在 `work/xlayer_full.py` 一次持锁做完：move → save → reload →
      `pcb list --include-bbox` 逐件复核（>2 mil 记 FAIL，拿不到 bbox 也记 FAIL，
      不许跳过）→ `pcb dump` → sliver 自检 → 替换 dump（留 `.bak_<ts>`）。
    - 判据：日志最后 `DONE 异常 0 项`；有任何异常就不要往下重布。

108. **写板队列按「完整板优先」分两批（`work/queue_write.py`）**
    `failed=0` 的板是**功能完整**的，写完就能进铺铜阶段（F1）；
    `failed>0` 的板还留难网（F2），先写已有铜即可。
    - 每批之间**重新扫描磁盘状态**，所以中途崩了直接重跑本脚本就能续上
      （`apply_all --skip-done` 会跳过已写完的板）。
    - 自动排除两类：`skip_reason` 以 `xlayer_pending` 开头（须先跑 `xlayer_full.py`）、
      以 `layout_clearance` 开头（铜已写全，重写无益，K97/K98）。
      **排除逻辑必须写在队列里**，不能靠人工记 —— 否则又会把 8 块 xlayer 板排进队列白跑。

109. **🚨 `apply_all.py` 的 PASS 判据把「计划里明确 failed 的网」当写入失败 → 含难网的板一律重写一遍（2026-12-05 21:25，b9 白烧 30 分钟）**
    ```python
    sig = [n for n in nets if n and n not in G.POWER]
    ok  = (... and not sig)          # ← BUG
    ```
    `sig` 是 DRC 里"非电源未连信号网"。计划里 `failed=True` 的网**本来就没写铜**，
    DRC 必然报它们未连 —— 那是 F2 允许的「留给难网阶段」，不是写入失败。
    - 实测 `B06A_CONV2_b9` 第一轮完全正确：`tracks=795`（计划 793）、
      **无 `Clearance Error`**、未连 8 个 == 计划 failed 8 个（K93 精确吻合），
      却被 `not sig` 判 CHECK → `attempt` 循环整块重写 23 块，浪费 ~30 分钟。
    - 修法：`unexpected = [n for n in sig if n not in plan_failed]`，
      判据改成 `not unexpected`。**只有计划外**的未连网才算失败。
    - 副修：`copper_ok` 原来只用 `tracks>=segs*0.95`。若 `track-list` 读数失败
      （`tracks=None`）而 DRC 正常（间距 0），旧逻辑同样触发整块重写。
      现在「drc 非空且间距 0」即认定铜已落地，不重写。
    - **规律**：凡是「用 A 指标判 B 是否成功」的闸门，必须把 A 指标**读失败**
      与 A 指标**取值不合格**分开处理，否则一次读数抖动就烧掉半小时。

110. **写板队列的互斥返回值必须处理（`work/queue_write.py`）**
    `writer.py` 发现已有写板器在跑时返回 **5**（pid 互斥）。早期 `queue_write.run_batch`
    直接把这个 5 当批次结束，于是整批被**静默跳过**、队列一路跑空却报 `QUEUE_DONE`。
    - 现在：返回 5 ⇒ 等现有写板器退出（最多 12 h）后重试本批，并打印等待原因。
    - 判据：日志里应出现「writer 已被占用（pid 互斥），等现有写板器结束后重试本批」，
      而不是无声跳过。

111. **🚨 有铺铜的板不能直接 plan-apply：走线会画进 `Copper Region(Filled)` 里（2026-12-05 21:43）**
    `B08A_FC1_b11` 写完报 **349 处 `Clearance Error`**，而它只有 120 段走线 ——
    逐条解析 DRC 明细发现**每一条的 obj1 都是 `Copper Region(Filled) (GND)/(+5V)`**，
    obj2 才是 Track。也就是说走线被画进了**已存在的铺铜**里。
    - 离线 `verify_plan` 报 `errors=[]`（它只比走线 vs 焊盘/走线，看不见铺铜）。
    - 全批扫描：只有这一块板如此（其余 3 块 Clearance 是真实走线间距，量小）。
    - **判据**：写板后 `Clearance Error` 数量远超走线段数 ⇒ 先查 DRC 明细的
      `obj1Type/obj2Type` 是否含 `Copper Region(Filled)`。
    - **处置**：`easyeda pcb pour-clean`（清无网铜）/ 或按 `pour_all.py` 的顺序
      **重新 pour-rebuild**，再 plan-apply；否则铺铜会把新走线全判违规。
    - **纪律**：`plan-apply` 前若板上已有铺铜，必须先确认铺铜是「上一轮 pour 的产物」
      还是「用户手工铺的」。前者可 `pour-clean` 后重写；后者**不许擅自动**（F1）。

112. **🚨🚨 `B08A_FC1` 组带 6 个铺铜（poured 5~6），plan-apply 的走线全被判违规（2026-12-05 22:15）**
    实测 dump：`B08A_FC1_b4` = `pours:6, poured:5`；`b11` = `pours:6, poured:6`；
    而 `B06A_CONV2_b9` = `pours:0, poured:0`。
    - 后果：这两块写完后 DRC 报 **349 / 3199 处 `Clearance Error`**，
      逐条明细的 obj1/obj2 **全是 `Copper Region(Filled)` vs `Track`**（见 K111）。
    - **判据**：`dump` 的 `copper.pours > 0` ⇒ 该板不能直接 plan-apply。
    - **为什么离线看不出来**：`verify_plan` 只比走线 vs 焊盘/走线，**完全不看铺铜**。
    - **处置顺序**（F1 的严格版）：
      1) `pcb pour-clean`（或用 `--ids` 精确删 pours）清掉旧铺铜
      2) 再 `plan-apply` 写信号线（此时才是干净板）
      3) 信号验收 Clearance=0 后，才由 AI 按 F1 重铺 GND/+5V/+VLED
    - **纪律**：写板前先读 dump 的 `copper.pours`；>0 就必须先清，
      否则白写一轮（b4 烧了 939s + 第二轮重写）。

113. **🚨🚨 `apply_plan.py` 从来没有 `pour-rebuild` —— 有铺铜的板写完必然几百处假冲突（2026-12-05 22:20，K111/K112 的真解）**
    实测 `B08A_FC1_b4` 的 6 个铺铜**完全符合 F1 的层分配**
    （L1 GND / L2 +5V / L15 GND / L16 +5V / L17 GND / L18 +VLED），
    也就是说**铺铜定义是对的，不该删**。
    - 问题在于 `plan-apply` 只写走线，**不会重算铺铜**：
      `dump.copper.poured`（已材料化的多边形）还是旧快照，与新走线重叠，
      DRC 就报几百处 `Copper Region(Filled) vs Track`。
      b4 报 **3199** 处、b11 报 **349** 处，**100% 是这一类**。
    - **修法**：`apply_plan.py` 在全部分块写完后、`track-list` 之前，
      先 `pcb pour-list` 数铺铜个数；>0 就 `pcb pour-rebuild`（超时 2400s）
      → `save_reload` → 再读 track/via/DRC。
    - **判据**：`records` 里应有 `pours: N`、`pour_rebuild_rc: 0`；
      修后 DRC 的 `Copper Region(Filled) vs Track` 类应降到 0。
    - **不要删铺铜**：那 6 个正是 F1 要的成品，删了还得按层重铺一遍。
    - **写板前自检**（可选但推荐）：`dump.copper.pours > 0` ⇒ 该板写完必须 rebuild，
      否则 DRC 不可信。

114. **🚨 `save/reload failed at final` 被当成「铜没写进去」→ 整块重写（2026-12-05 22:56，B08A_b10 白烧 15 分钟）**
    `apply_plan.py` 每块之后都 `save`，**只有收尾那一次 `doc reload` 失败**，
    旧代码就设 `rec['error']='save/reload failed at final'`，
    `apply_all` 随即判「铜没落全」→ 重启 daemon → 整块重写 22 块。
    - 实测 B08A_FC1_b10：22 块分块全部写完、每块 save 成功，仅收尾 reload 失败。
    - 修法：①`apply_plan` 收尾 reload 失败只写 `reload_final_failed=True`，
      **不设 error**（track/via/DRC 各有 3 次重试，能自己恢复）；
      ②`apply_all` 把 `save/reload failed at final` / `reload_final_failed`
      视为「铜已落盘、不重写」。
    - **判据**：日志出现「收尾 reload 失败但每块已 save（铜已落盘），不重写」。

115. **🚨 `plan-apply` 在第 N 块突然不返回（参数正确、窗口活着），根因是 daemon 请求队列被塞满（2026-12-05 23:34）**
    `B08A_FC1_b12` 写到 **c17**（第 18/19 块）时 `plan-apply` 不返回 16 分钟。
    核对进程命令行：**参数完全正确**（只有 `--project-uuid`，没有 `--project`），
    所以不是 K107 复发。`easyeda project info --window <该窗口>` 能正常返回，
    但响应里 `pendingRequests` 已累积到 **2684** 条。
    - 机理：daemon 的重连会在请求队列里留下大量历史项；到某个阈值后
      新请求只会排队、永不执行（CPU≈0.08s，纯等待）。
    - **判据**：`plan-apply` 不返回 **且** 参数里没有 `--project` **且**
      `project info --window` 能返回但 `pendingRequests` 很大 ⇒ daemon 队列堵塞。
    - **处置**（K101 的流程，实测有效）：`taskkill /T /F` 写板器进程树 →
      `easyeda daemon stop` → `daemon start` → 等 health 出新 windowId
      → 用新 id 重启 `queue_write.py`（`--skip-done` 会跳过已完成板）。
    - **不要**因此怀疑参数或板子；也不要碰 lceda-pro（K80）。

116. **铺铜与写板的串行纪律（2026-12-06 用户明确定义）**
    用户要求：**布线全部完成后才处理难网；此时 EDA 空闲，同步开始铺铜；
    铺完一张落实一张，多张完成就依次落实——不要抢占 EDA。**
    - 落地实现：
      * `work/queue_write.py`（写板，占 EDA）与 `work/pour_all.py`（铺铜，占 EDA）
        **严格串行**；`pour_all.py` 开头 `wait_writer_idle()` 检测
        `.work_route_20261205/writer.pid`，存在就等它退出，绝不并发。
      * `pour_all.py` 本身就是「一板一份」，每块板调 `pour_board.py`
        （它自持 `edalock`）→ 写 `pour/pour_summary.json` → 下一块。
    - 可铺铜判据：该板 `apply_apply_summary.json` 里 `tracks` 非空
      **且 `Clearance Error == 0`**（K81 口径：key 不存在即 0 处）。
    - **写板队列仍在跑时不要启动 pour_all.py**（它会等，但会占一个进程位）；
      正确顺序是等队列 `QUEUE_DONE` 后再起。

117. **网表导出必须与旧网表物理隔离（2026-12-06 用户要求）**
    用户要求导出 B05~B10 最新网表并给路径，**不要和旧网表搞混**。
    - 旧网表的坑：`.easyeda/artifacts/` 里有 **163 个 `.enet` + 27 个 `.net`**，
      全部是「时间戳 + 8 位哈希」命名（如 `20261205-145501-schematic_netlist-3ae9628a.enet`），
      **文件名看不出是哪块板**。实测它们都是**单板页级**网表（114 组件、只有 J3/J4），
      按 `projectId` 才能归类（B05A 38 份、B06A 11 份、B07A 4 份、B08A 12 份、B09A 12 份、B10A 4 份）。
    - **导出器 `work/export_netlists_b05_b10.py`** 的防混淆设计：
      1) 输出到独立目录 `netlists/<时间戳>-B05-B10-latest/`（与 `.easyeda/artifacts/` 完全隔离）
      2) 文件名用**板名**（`B06A_CONV2_b4.enet`）
      3) 每份从内容抠 `projectId`，与 `split_projects.json` 组 uuid 比对，不一致判 FAIL（G5）
      4) `INDEX.json` + `INDEX.md`（板名→文件/大小/sha256/组件数/导出时间）
      5) **每导完一块立刻更新索引**，中途被打断也能看到进度、已导的不丢
      6) `SOURCE.txt` 明写「本目录是 2026-12-06 重新导出，旧网表在 artifacts，不可混用」
    - **EDA 纪律**：`sch netlist` 要切原理图页（占 EDA），所以全程持 `edalock`，
      且启动前等 `writer.pid` 消失（与写板串行，用户明确要求不抢占）。
      接力脚本 `.work_route_20261205/after_queue_netlist.sh` 建 `netlists/LATEST` 指针。

118. **🚨🚨🚨 `.enet` 格式的 `nets` 是空数组 —— 它根本不能用于任何网表级仿真（2026-12-06 用户当场指出）**
    用户驳回第一批导出：「怎么网表都导出失败，用官方插件试试」。实测根因两层：
    - **第一层（格式）**：`easyeda sch netlist`（第三方 CLI）产出的 `.enet` 是
      EasyEDA 的**工程交换格式**，顶层键只有
      `version / projectId / components / designRule / differentialPair / netClass / ...`，
      **`nets` 字段是 `[]`（空数组）**。也就是说它只带器件，不带连接。
      拿它喂 Multisim/SPICE 会得到「所有引脚悬空」的假结果，
      而且**不会报错** —— 最危险的那种失败。
    - **第二层（校验缺失）**：第一批导出器只校验了「组件数 == PCB 器件数」，
      完全没有检查**网段是否存在**，于是 46 块全部"成功"通过，实际全是废数据。
    - **正确通道（D2 本就这么规定）**：原理图工作走**官方桥** `localhost:49620`，
      调 `eda.sch_ManufactureData.getNetlistFile("nl", "Protel2")`。
      产出是 **Protel2**：`PROTEL NETLIST 2.0` + `[ 器件段 ]` + `( 网名 脚 封装 类型 )`，
      **带完整网段**，可直接进 Multisim / 任何网表级工具。
    - **硬校验（`work/export_netlists_official.py` 已内置）**：
      `text.startswith('PROTEL NETLIST 2.0')` 且 **`text.count('\n(') > 0`**，
      网段为 0 一律**拒收**，不许写盘。
      **任何网表导出脚本都必须有这一条**，只看器件数等于没校验。
    - 官方桥的必需 API（都不是 `Object.keys()` 能看到的原型方法，要 `getOwnPropertyNames` 挖）：
      | 用途 | API |
      |---|---|
      | 列当前工程 | `eda.dmt_Project.getCurrentProjectInfo()` |
      | 切工程 | `eda.dmt_Project.openProject(uuid)` → 返回 `"true"` 才算成功 |
      | 列板（含 schematic+pages） | `eda.dmt_Board.getAllBoardsInfo()` |
      | 开门档 | `eda.dmt_EditorControl.openDocument(pageUuid)` |
      | 关文档 | `eda.dmt_EditorControl.closeDocument(tabId)` |
      | 当前文档 | `eda.dmt_SelectControl.getCurrentDocumentInfo()`（`documentType==1` 才是原理图页） |
      | **导网表** | `eda.sch_ManufactureData.getNetlistFile("nl","Protel2")` → `.text()` |
    - **板→页映射不靠猜**：`getAllBoardsInfo()` 每块板自带
      `schematic.uuid` 与 `schematic.page[]`；`getNetlistFile` 会
      **把同一 schematic 下的多页自动合并**（主板页 + `B0x_Conn` 连接器页都要），
      所以只需打开第一页即可。

119. **🚨 第三方 connector 的 `document.current` 楔死只有重启 EDA 应用能解（第二次实测）**
    - 症状：`document.current failed: connector did not respond — context deadline exceeded`，
      `health` 里 `EFFECT failure rate` 一路涨到 78%，**所有**带 `--doc` 的调用全废；
      `daemon stop/start` 只能换来新 windowId，问题原样复发（K80/K87 的 daemon 手段无效）。
    - 同时 **官方桥 49620 仍然 `status: ok`、`pendingRequests: 0`** ——
      说明是 connector 自己的 handler 楔死，不是 EDA 内核死了。
    - 有效处置：`taskkill lceda-pro` → 重启 → 等 `bridge health` 的
      `edaWindowCount >= 1`（约 15 s）→ 桥的 `openProject` 立刻可用。
      **重启后 EDA 停在开始页，`getCurrentProjectInfo()` 返回 undefined、
      CLI 窗口列表为 0，这是正常现象**，直接用桥 `openProject(uuid)` 拉起来即可。
    - ⚠️ 重启前必须确认用户没有未保存的工作。用户 2026-12-06 明确说
      「我现在不工作了，所有 EDA 均可自由操作」，此后才可自行重启。
    - **不要试图用 GUI 点击去救**：EDA 窗口可能停在屏幕外（实测 rect `.y = -257`），
      `ImageGrab` 截出来全黑，坐标点不准会误开别的工程
      （我 2026-12-06 就误开成「集群穿越机」）。要么用 `PrintWindow` 截图 + 移窗口进屏，
      要么干脆走桥 API —— **走桥 API 永远比点 GUI 可靠**。

120. **全系统网表交付（2026-12-06，73 块板）**
    目录 `netlists/20261206-031426-B05-B10-latest/`（`netlists/LATEST.txt` 指向它）：
    | 组 | 板 | 器件 | 网 |
    |---|---:|---:|---:|
    | B01 Supervisor | 1 | 125 | 227 |
    | B02 Timing | 1 | 102 | 130 |
    | B03 Memory | 8 | 730 | 约 970 |
    | B04R Conv1 | 11 | 663 | 约 1447 |
    | B05 Pool1 | 4 | 311 | 543 |
    | B06 Conv2 | 10 | 711 | 1701 |
    | B07 Pool2 | 4 | 311 | 543 |
    | B08 FC1 | 12 | 695 | 约 1864 |
    | B09 FC2 | 12 | 697 | 约 1823 |
    | B10 Argmax | 4 | 347 | 622 |
    | B11 BusFab | 2 | 185 | 286 |
    | B12 HostIO | 3 | 319 | 321 |
    | B13 LUT | 1 | 104 | 144 |
    | **合计** | **73** | **5373** | **10354** |
    - 全部为 **Protel2**，逐份校验「首行 `PROTEL NETLIST 2.0` + 网段 > 0」，**73/73 无空网**。
    - `INDEX.json` / `INDEX.md` 给 sha256、器件数、网数、来源 schematic/page。
    - B04 是 **B04R 11 板重建版**（旧 B04 六板已于 2026-11-29 删除），文件名 `B04R_CONV1-n`。
    - 导出器：`work/export_netlists_official.py`（支持 `--into` / `--boards` / `--groups` / `--dry` / `--force`；
      `--groups` 用于 B05~B10 这些**各自独立工程**的组，逐个 `openProject`）。
      **已有文件若网段为 0 会自动重导**，所以补导可以反复跑。
    - 配套提示词：`Simulation3/PROMPT_MULTISIM_FULL_SYSTEM.md`
      （给全新对话，讲清 16 向量、分层建模、时序参数、7 个握手检查点、验收判据）。

121. **🚨 接缝验证只有一条正确判据：焊盘坐标（不是脚号）——我在这里又造了一次假阳性（2026-12-06）**
    导出全系统网表后，我想验证「改连接器后接缝还对不对」，
    第一版判据用**上板 J3 的第 N 脚 vs 下板 J1 的第 N 脚比网名**，
    结果 40 道接缝全部报 "MISMATCH"（每道只 10/11 同网，且那 10 个全是 `GND`）。
    **这是假阳性，判据错了。**
    - 真因：B8/B9 规定接缝网按**物理槽位**填，而 **L2 的奇偶行与 L1 相反**（K73/K76），
      `pin_order(1) = [1,2,3,4,...]`、`pin_order(2) = [2,1,4,3,...]`。
      同脚号本来就对应**不同的物理位置**，比出来必然错开。
    - **唯一正确判据（B8 原文）**：装配时上板反面(L2)贴着下板正面(L1)、四边对齐，
      ⇒ **同坐标 (x,y) 的两个焊盘必须是同一个网**。不做镜像、不旋转、不偏移。
    - 落地工具 `work/verify_seams_pad.py`：官方桥 `eda.pcb_PrimitivePad.getAll()`
      **现场读焊盘**（不是磁盘 dump，K74），按 `(round(x,1), round(y,1))` 建索引，
      逐坐标比网名。连接器带按 y<431 / y>2798 筛（K27 实测 bbox）。
    - **实测结果：40 道接缝、4800 个同坐标焊盘、4800 同网、异网 0。全 PASS。**
      | 组 | 接缝 | 焊盘 | 同网 |
      |---|---:|---:|---:|
      | B05 / B07 / B10 | 3+3+3 | 1080 | 1080 |
      | B06 | 9 | 1080 | 1080 |
      | B08 / B09 | 11+11 | 2640 | 2640 |
    - **教训**：凡是判「两个连接器是否对上」，先问「我比的是物理位置还是引脚编号」。
      比编号一定错。这条和 K45（用 bbox 中心判连接器 → 假 PASS）是同一类错误的两个方向：
      K45 是**比了错的对象**，这条是**比了错的维度**。

122. **单脚网的正确分类法（别一看到"引脚<2"就报警）**
    全系统 10354 个网段里，引脚数 < 2 的有 695 个，实测分类：
    | 类别 | 数量 | 判据 | 性质 |
    |---|---:|---|---|
    | `UNCONNECTED-(器件-脚)` | 455 | 名字前缀 | **正常**：封装未用脚，EDA 自动命名 |
    | 跨板网在本板单脚 | 167 | 该网名出现在 >1 块板 | **正常**：另一端在别的板（K2） |
    | `_NC` 后缀 | 4 | 名字以 `_NC` 结尾 | **正常**：设计时明确不接 |
    | 板内局部派生信号 | 4 | 单板单脚但名字是真实信号 | **正常**：板内组合逻辑产生、只驱动一个负载（`ARGMAX_RESULT_VALID`、`FC1_SAT_FLAG`、`POOL_MEM_NCE_OUT`） |
    | 内部调试/中间网 | 39 | 带 `/板名_模块/` 前缀 | 需关注（画了但只挂一脚） |
    | **B13 锁存器悬空** | **26** | 裸名网 `A6/A7/B0-B7/PROD0-15` | **真实缺陷** |
    - **判据**：先看「该网名是否跨板」（跨板则另一脚在别处），再看「是否 `_NC`/`UNCONNECTED-`」，
      最后才怀疑真悬空。只按「本板引脚<2」统计会把 626 个正常网误报成缺陷。

123. **🔴 B13_LUT_REF 是死板（2026-12-06 实测）**
    B13 的 U11003/U11004 是 **74HC574 八路锁存器**：
    - 输入 `A0-A7`（U11003 脚2-9）、`B0-B7`（U11004 脚2-9）：**全部单脚，无驱动源**
    - 输出 `PROD0-PROD15`（U11005/U11006 脚12-19）：**全部单脚，无负载**
    - 板上唯一对外的是 `LUT_PROD_LATCH`（U11005-11/U11006-11/R8），它只驱动 LED
    - **结论**：B13 不参与主数据通路，是孤立的 ROM→乘法器演示板。
      **不影响 16 向量仿真**（主通路 B01→B12 自洽），但不能算"功能完整"。
      **需用户裁决**：设计本意（备板）还是漏接。
    - 注意这些是**裸名网**（不带 `/板名_模块/` 前缀）⇒ 原理图里就是局部标签、没跨页连接，
      **不是导出丢失**。

124. **🚨 `repair_serial.py` 的输出会丢网 + `route_summary.errors` 不更新会让修好的板永远写不进去**
    2026-12-06 修 B10A_b2 / B07A_b2 / B08A_b2 的残差间距时连踩两个坑：
    - **坑一（丢网）**：`repair_serial.py` 末尾 `json.dump(list(pmap.values()))`，
      而 `pmap` 只收「**有 lines** 的网」。原计划里 `failed=True` 或空线的网**整批消失**。
      实测 B07A_b2：原 126 网 → repair 产出 110 网，**丢了 16 个 failed 网**。
      我第一次直接把它复制成 `plan_final.json`，等于把 16 个网从计划里抹掉。
      **正确做法**：把 repair 结果**合并回原计划**（只有重布过的网用新结果，其余原样保留），
      并断言 `len(merged) == len(原计划)` 才允许安装。`work/fix_plan_clearance.py` 已如此实现。
    - **坑二（闸门）**：`apply_all.py` 的写板闸门是
      `err = route_summary.errors; if err != 0: skip`（K54）。
      而 `route_summary.json` 是**选优阶段**写的，修好计划后它**不会自动更新**。
      实测 B07A_b2 计划已 `errors=0`、离线复算也 0，但 `route_summary` 还写着 `errors=1`
      ⇒ 写板器一直跳过，看起来像「没有待写的板」。
      **修法**：`fix_plan_clearance.py` 安装成功后同步写回
      `route_summary.errors=0` / `error_list=[]` / `failed=<合并后的 failed 数>`，
      并删除 `apply_apply_summary.json` 让写板器重写。
    - **另一条**：`repair_serial.py` 会**跳过已有铜的网**（`if n in pmap: continue`），
      所以它只能补「完全没线」的网。要修「有线但间距不足」必须先**把该网的
      lines/vias 清空、failed=True**，它才会接手。
    - 结果：B10A_b2 1101→1107 段/205 孔 写入 PASS（Clearance 0）；
      B07A_b2、B08A_b2 修到 `errors=0` 且网数不丢，已排队写入。

125. **统计「哪些板已写完」只能用「`drc` 里没有 `Clearance Error` 这个键」判，不能用 `.get(...,0)==0`**
    我 2026-12-06 写统计脚本时用了
    `if drc.get('Clearance Error') == 0 and isinstance(tracks,int): ok`
    —— 这在 `drc` **缺这个键**时返回 `None`，`None == 0` 为 False，
    于是把 **31 块已经 PASS 的板全判成"有问题"**，白跑了一轮写板队列
    （writer 一看 summary 都在，全部 `已写过，跳过`，才暴露出来）。
    - **K81 的原文是**：drc 只输出**非零类别**，没有 `Clearance Error` 键就是 0 处。
      所以正确写法是 `drc.get('Clearance Error', 0) == 0`（**带默认值 0**），
      而且必须先 `if drc:` 确认 DRC 真的跑出了结果（空 dict == DRC 没跑成，K81）。
    - **凡是用 `.get(key) == 0` 做判断的地方，都要问一句「key 不存在时返回什么」**：
      `.get(k) == 0` 和 `.get(k, 0) == 0` 在缺键时结论相反。

126. **`--chunk 6` 仍会周期性卡死，真正稳的是 `--chunk 3`（2026-12-06 实测）**
    K103 把 chunk 从 15 降到 6 后确实能写完 175 网，但**跑长板时仍会卡**：
    `B08A_FC1_b2`（131 网）用 chunk=6 写到 **c08 / c05 两处**都挂住
    （chunk json 已写、`_apply.json` 迟迟不产；apply 进程 CPU 0.4~0.6s 纯等待），
    两次都要 taskkill + daemon 重启才能继续。
    - **降到 chunk=3 后稳定**：每块约 35 s，不再卡。
    - 规律：**卡死点与「这一块包含多少个网」强相关**。131 网 / chunk 6 时
      单块事务要 1~2 分钟，一旦超过连接器的回读预算就进 `being verified` 守卫。
    - **纪律**：`writer.py` 对**网数 > 100 的板一律 `--chunk 3`**；
      小网数板（<60 网）可以用 6。**不要再回到 15**。
    - **代价可接受**：44 块 × 35 s ≈ 26 分钟，比卡两次各花 10 分钟重启更划算。
    - **判据**：`apply_cNN_chunk.json` 存在但 `apply_cNN_apply.json` 超过 3 分钟不出 ⇒
      已卡死，直接走「taskkill 进程树 → daemon stop/start → 新窗口续写」，
      **不要等它的 3×1500s 重试**（K101）。
    - **注意区分新旧文件**：同一目录里 `apply_cNN_apply.json` 可能是**上一轮**留下的。
      判断进度要看 **mtime 晚于本次 writer 启动时间**，不能只看文件存在
      （我 2026-12-06 就因此误判 c06「已完成」）。

127. **🚨 难网的真正解法：把「硬网先布」而不是「短网优先」——实测 21 → 11（2026-12-06，tinsel-alpha 实验）**
    `B08A_FC1_b5`（149 网）在原路由器的 `ROUTE_ORDER=short`（短网优先）下
    **三轮都是 21 failed**（K97 的局部拥塞指纹）。派子代理用 `stealth/tinsel-alpha`
    做了四组对照实验，结果如下：
    | 实验 | 策略 | failed | 说明 |
    |---|---:|---:|---|
    | 基线 | 短网优先（`ROUTE_ORDER=short`） | **21** | 三轮都是 21，不降 |
    | A1 | **只布 21 个硬网**（空板） | 卡在 iter0 pending 21 | `cap 1.5M` 跑不动 |
    | A2 | **先布 21 个硬网，再布其余 128 个绕开它们** | **11** | ✅ `errors=0`，149 网全保留 |
    | B | 硬网优先 + 正常 pass0 顺序 | pass0 80/212 时 pending 155 | 比基线更差 |
    - **A2 的机理**：`iter0 retried_fixed=13` —— 空板上 21 个硬网**一次布通 13 个**。
      这 13 个网在原方法里**永远排最后**，等 130 条铜铺完就再也挤不过去。
    - **失败网的结构（实测）**：剩下 11 个里 **8 个是 3000+ mil 的单边网**
      （`DATA0/2/4/5/6` 各 3149、`FC_SUM8` 3369、`FC_RQ_QVAL2` 3059），
      板宽才 3937 mil ⇒ **横穿整板**。另 3 个是 591/591/591/491 mil。
      ⇒ 难点不在搜索能力，在**通道容量**。
    - **结论（可作为后续所有难网的默认策略）**：
      1) 先识别「长边网」（`mst_edges` 的最短边 > 1500 mil 或接近板宽）；
      2) 在**空板**上先布这些长边网（它们只在空板上有通道）；
      3) 再布其余网，让它们绕开长线；
      4) 若第 3 步有网布不通，**换长线的路径**而不是牺牲长线。
    - **不要再用 A1 那种「只布硬网」**：硬网之间也互相抢，单独布反而布不全。
    - **判定口径仍不变**：`verify_plan.py` 的 `errors==0` 才算通过；`failed` 数量是功能完整度。
    - 实验数据落盘：`.work_route_20261205/out_v_tinsel/B08A_FC1_b5/`
      （`run_A/`、`run_A2/`、`run_B/`、`probe/`、各 `*.log`）。
    - **对子代理的启示**：这个模型（stealth/tinsel-alpha）在**策略创新**上明显强于
      单纯调参——它自己想到了「先布硬网 + 空板验证」并跑出 21→11。
      但它在长跑时会因网络中断丢失上下文，所以**任务书必须把中间产物要求落盘**，
      这样接手者能直接从最好的结果继续，不用重跑。

128. **✅ 铺铜「一板一落实」流程已跑通（2026-12-06，9/9 PASS）**
    用户 K116 要求：「处理完一张就落实一张，如果有多个完成了就依次完成落实，不要抢占 EDA。」
    落地工具 **`work/pour_one.py`**（`--list` / `<board>` / `--dry`）：
    ```
    pour-list（看已有几个）→ 只补缺的 6 层 pour-fit
    → pour-rebuild → save → doc reload → pour-list 复核 → DRC
    ```
    - **层/网（F1）**：`L1 GND / L2 +5V / L15 GND / L16 +5V / L17 GND / L18 +VLED`，
      `--inset 20`。
    - **幂等**：已有同层同网的铺铜**跳过不重建**，所以可以对同一块板反复跑，
      不会叠出重复铺铜（实测 B10A_b2 重跑：6 层全跳过、复核 OK、DRC PASS）。
    - **切工程必须走官方桥**：`pour_board.py` 用 CLI 的 `project open`，
      实测在窗口抖动时 `rc=1` 且后续全 0 秒失败；
      `pour_one.py` 改用桥 `eda.dmt_Project.openProject()`（返回 `"true"` 才算），
      然后轮询 `easyeda health` 等 `context.projectUuid == 目标` 再开始写。
    - **验收判据（K81 口径）**：
      ① `pour-list` 恰好 6 个且 `{层: 网}` **完全等于** F1 的期望表；
      ② `drc` **非空**（没跑成不算）；
      ③ **`Clearance Error` 键不存在**（= 0 处）；
      ④ 非电源未连网 = 0。
    - **实测结果（9/9 PASS）**：
      | 板 | Connection | Clearance | 非电源未连 |
      |---|---:|---:|---:|
      | B05A_b3 | 43 | 0 | 0 |
      | B06A_b10 | 59 | 0 | 0 |
      | B06A_b4 | 70 | 0 | 0 |
      | B07A_b1 | 75(+Netlist Error 1) | 0 | 0 |
      | B07A_b3 | 43 | 0 | 0 |
      | B08A_b11 | 40 | 0 | 0 |
      | B08A_b4 | 76 | 0 | 0 |
      | B10A_b2 | 59 | 0 | 0 |
      | B10A_b4 | 57 | 0 | 0 |
    - **注意**：铺铜后 `Connection Error` 只剩电源网（GND/+5V/+VLED），
      这是**正常**的 —— 铺铜是整片铜不是走线，DRC 不会把它算成「已连接的 track」。
      判据是「非电源未连 = 0」，不是「Connection Error = 0」。
    - `B07A_b1` 的 `Netlist Error: 1` 按 K81 属陈旧标记（原理图/PCB 逐脚已比对过），**不判 FAIL**。

129. **🚨🚨🚨 官方桥导出的 B06 网表少了 61 个器件（B06R-8/9/10），C2 整条加法链缺失（2026-12-06 实测）**
    仿真跑到 C2 时 `C2OUT` 全零，逐层比对（`Simulation/rtl` 的 11-21 通过版做金标准）
    定位到断点只在 C2，进一步查到 **B06 三块板的逻辑件被整批丢掉**：
    | 板 | 权威模型 `B06R_CONV2_model.json` | 12-06 导出 | 缺失 |
    |---|---:|---:|---:|
    | B06R-1..7 | 12/103/42/73/71/50/98 | 完全相同 | 0 |
    | **B06R-8** | 113 | 66 | **47** |
    | **B06R-9** | 104 | 99 | **5** |
    | **B06R-10** | 106 | 97 | **9** |
    - 缺失清单：`U8001`(74HC161 C2 输出计数器)、`U8002`(74HC688 比较器)、
      **16 个 `CD74HC283E` 加法器**（U8026/8029/8031-8034/8038/8039/8041-8044/8046-8051）、
      **4 个 `SN74HC157N`**（U8125/8126/8129/8130）、U8048/U8051（无型号记录），
      以及 B06R-8 的 10 个 LED + 26 个驱动件。
    - **后果链（实测）**：`C2 per-point MAC=72 LD=18`（累加器在动）→
      `C2OUT nonzero = 0` → `WE-rise DATA bus all-zero=10650`。
      即 16 位加法/进位链不存在，缓冲器只能输出 0/z，Pool2/FC 全部拿不到输入。
    - **判据**：`merged.compcs` 的每板器件数必须与 `tools/split_rebuild_20261126/.work/auth/*_model.json`
      **逐板相等**。只比"总线数/接缝"发现不了这类整板级丢件。
    - 补件工具：`Simulation4/work/patch_b06_gap.py`（备份 `.bak_b06gap_*`，471 个引脚按同一合并规则接入）。
      补后 **10/10 块 B06 板与权威模型完全一致**。
    - **教训**：以后再导出网表，必须加一条「逐板器件数 == 权威模型」的断言，
      和 K118 的「网段数 > 0」并列成为硬闸门。

130. **🚨 仿真必须以「金标准逐层比对」为主判据，不能只看最终 logits（2026-12-06）**
    本次 16 向量还没跑，仅凭「logits 全 x / 全 0」无法定位问题，
    是**逐层字节比对**把范围从"整个系统"缩到"C2 一层"：
    ```
    INPUT   784  bytes  diff 0    PASS
    C1OUT  4608  bytes  diff 0    PASS   <- B01/B02/B03/B04/B05 全对
    P1OUT  1152  bytes  diff 0    PASS
    C2OUT  1600  bytes  diff 982  FAIL   <- 唯一断点
    ```
    - 金标准 = `Simulation/rtl/dump_*.hex`（2026-11-21 产生 16/16 逐层位精确的那批）。
    - 工具：`Simulation4/work/cmp_layers.py <sim_dir> +vfirst=N +nvec=N`
      （逐层 PASS/FAIL + 前 6 个差异字节 + 非零字节数对照）。
    - **纪律**：任何"仿真不过"，第一步先跑逐层比对，不要从 logits 往上倒推。
      logits 错只能说明"下游错"，不能说明错在哪一层。

131. **并行启动仿真会互相污染日志 —— 一次只能有一个 vsim 进程（2026-12-06 实测）**
    我用「后台轮询 + sleep 循环」等待仿真时，反复出现 2~3 个 `vsimk.exe`
    同时跑同一个 `work.tb_numeric`，日志被截断、结果不可信。
    - 根因：每写一个 `until grep ...; do sleep` 的等待脚本，都可能带上一条新的
      `vsim` 启动命令；多个后台任务叠加就成了多实例。
    - **正确做法**：启动仿真**只发一次**（`(vsim ... > log 2>&1 &)` 单条），
      等待**只用一条**后台命令（`for i in $(seq 1 N); do grep -q ...; sleep 30; done`），
      **不要在等待循环里带任何启动语句**。
    - 判据：`Get-CimInstance Win32_Process -Filter "Name='vsimk.exe'"` 必须恰好 1 个；
      多于 1 个 ⇒ 立即 `stop-process` 多出来的那些（保留 CPU 时间最长/起点最早的），
      否则两个仿真的写文件会互相覆盖（`dump_*_0.hex`、`transcript`、`sim_smoke.log`）。

129. **🚨 `repair_serial.py` 对「3000+ mil 超长网」完全无效，而且它的 `failed=0` 是假象**
    2026-12-06 实测：把 tinsel A2 剩下的 11 个失败网（8 个是 3000+ mil 单边横穿网）
    交给 `repair_serial.py`（收紧 inflation: pad 12 / track 14.5 / via-trk 23 / via 18.5），
    跑了 900s 后输出 `plan_A2_fix.json`：
    ```
    plan_A2_fix: 网=138 failed=0 errors=0
    ```
    看起来"全部布通、零间距"——**但 A2 基线是 149 网**。
    ⇒ 那 11 个网**根本没被布通**，只是被 `repair_serial` 从输出里丢掉了
    （它只 dump `pmap`，即"有 lines 的网"，K124）。
    - **合并验证**：把 `plan_A2_fix` 按网名合并回 A2 后
      `新布通: 0 个 / 仍失败: 11 个`，11 个网名与之前**完全相同**。
    - **结论**：当板上已经铺了 1450 段铜时，3000+ mil 的长网**没有任何连续通道**，
      事后返修（无论是 `repair_serial` 还是 `fix_plan_clearance`）都不可能成功。
      必须**从布网顺序上解决**（K127 的 `--first`），或者动布局。
    - **判据（今后必查）**：任何 repair/promote 产物的**网数必须等于原计划网数**；
      少了就是丢网，`failed=0` 不可信。`work/bnf` 与 `work/fix_plan_clearance.py`
      都已内置这条断言。

130. **`bad_net_first.py` 的硬网阈值要按板型调，不能死用 1500**
    实测两块板：
    | 板 | 总可布网 | `--min-edge 1500` 识别出 | 占比 | 适用性 |
    |---|---:|---:|---:|---|
    | `B08A_FC1_b5` | 152 | 47 | 31% | ✅ 可用（失败网只有 21 个，优先集合小） |
    | `B09A_FC2_b4` | 143 | **92** | **64%** | ⚠ 退化 —— 把 64% 的网都提最高优先级等于没提 |
    - **判据**：`len(硬网) / len(总可布网) <= 40%` 时本策略有效；
      超过 40% 就退化成正常顺序，应该改用**按功能块分批**（先布一个 `FC_*` 家族的全部网）。
    - **更精准的做法**：优先用 **上一轮实际失败的网** 作为 `--first` 集合
      （`bad_net_first.py` 已实现：有 `plan_final.json` 就取 `failed=True` 的网名）。
      tinsel 的 A2 之所以成功，正是因为它的优先集合是「21 个失败网」而不是「47 个长网」。

131. **🚨🚨🚨 `verify_plan.py` 的 TH 焊盘层集合写成 `range(1,7)` —— 内层走线从来没被查过（2026-12-06）**
    ```python
    if p['layer'] == 12:
        layers = set(range(1, 7))     # ← 错！真实层 id 是 1,2,15,16,17,18
    ```
    六层板的铜层 id 是 **1 / 2 / 15 / 16 / 17 / 18**（`LAYER_IDS = {0:1,1:2,2:15,3:16,4:17,5:18}`），
    而 `range(1,7)` 得到 `{1,2,3,4,5,6}` —— 内层 `15/16/17/18` **不在集合里**，
    于是 `if L not in layers: continue` 把**所有内层走线 × TH 焊盘**的间距检查**全部跳过**。
    - 后果：离线 `errors=0` 而 EDA 报 `TH Pad to Track` —— 而该板大部分走线在内层。
      B05A_b2 的 3 处全是 L15/L16，离线一个都没报。
    - 修法（已落地，备份 `.bak_thfix`，**2 处**：track-pad 与 via-pad）：
      `layers = set(LAYER_IDS.values())`
    - **教训**：凡是「按层 id 集合判断是否参与检查」的地方，层 id 必须从 `LAYER_IDS` 取值，
      **不许手写数字区间**。手写区间时 `range()` 的语义（连续）和层 id（离散跳跃）天然冲突。

132. **🚨🚨 dump 会把 OVAL 胶囊焊盘的短轴抬成正方形（K71 的同类，2026-12-06）**
    `B05A_POOL1_b2` 的 `CD74HC74E` / `SN74HC32AN` 里：
    ```
    pad1  shape=["RECT",78.7,59.1]  w=59.10 h=78.70   ← 正确
    pad2  shape=["OVAL",78.7,78.7]  w=78.70 h=78.70   ← 胶囊塌成圆（短轴被抬到长轴）
    ```
    真实封装是 `OVAL 59.055 × 78.74`（`pad_templates.json` 的 `PDIP-14_L19.3-W6.4-P2.54-LS7.6-BL`）。
    - **判据**：同一 dump 里出现 `shape[0]=="OVAL"` 且 `|width-height| < 0.01`
      且该封装另一个焊盘是明显非方的 RECT ⇒ 中招。
      全批 47 块 dump **只有 B05A_b2 一块**（65 个焊盘、5 个封装）。
    - **修法（`work/fix_oval_squash.py`）**：同封装内**所有 TH 焊盘铜尺寸相同**，
      拿 RECT 焊盘（pad1）的 `(w,h)` 作真值，**同时改 `width/height` 和 `shape[1]/shape[2]`**（K82）。
    - **验证**：修后离线复算得到 `DATA4 0.483 / KC4 3.300`，
      EDA 实测 `0.468 / 3.293` —— **误差 0.015 mil，校验器现在能真实预报 EDA**。
      修前离线是 0，完全瞎。
    - **纪律**：任何「离线 0 error 但 EDA 报间距」，先查这三样（按顺序）：
      ① `verify_plan` 的层集合（K131）；② dump 的 OVAL/ELLIPSE 是否塌成正方形（K132）；
      ③ dump 是否有 `width<5 且 height>=20` 的 sliver（K71/K82）。
      **不要**先怀疑路由器或布局。

133. **B05A_b2 的收尾（2026-12-06）**
    按 K131+K132 修完 dump 与校验器后，`fix_plan_clearance.py` 只重布 2 个网
    （`DATA4`、`/B05_S05_POOL1/KC4`）就把 3 处间距清零：
    ```
    修复前: errors=3 (DATA4 0.483×2, KC4 3.300)  failed=15
    修复后: errors=0  failed=15  126 网（网数与原计划一致，没丢）
    → route_summary errors=0，apply summary 已清除，待重写
    ```
    注意 `repair_serial` 产出只有 111 网（丢了 15 个 failed 网），
    **必须合并回原 126 网**才安装 —— K124 那条断言救了这块板。

134. **🚨🚨 修复难网必须用**默认** inflation，收紧值反而封死通道（2026-12-06，tinsel 实测）**
    K63 写的「补布/返修时显式收紧到 `--pad-inflate 12 --track-inflate 14.5
    --via-trk-inflate 23`」**只适用于「已经有铜、只想微调一处间距」的场景**。
    用在「把失败的网重布进已有铜里」时是**反向的**：
    - tinsel 在 `B08A_FC1_b5` 上实测：用收紧值重布，剩下的网一个都布不通；
      改回**默认值**（`TRACK=10.5 / PAD=10 / VIA_TRK=22 / VIA_PAD=30` 钳后）后
      **6 个网零 rip-up 直接布通**。
    - 机理：收紧的 inflation 让每个焊盘/走线的禁区变大，本来刚好够的缝被彻底封死。
      而「布不通」的网恰恰是最缺缝的那些。
    - **判据**：返修目的是「消除间距」→ 用收紧值（`fix_plan_clearance.py` 默认，正确）；
      返修目的是「让这个网布通」→ **必须用默认值**。
    - 顺带：plan 里的 `width` 必须是 **6.0**（路由器 `TRACK_W` 实测值）。
      写成 10 会让实际线宽翻倍，离线立刻报几十个 `track-pad` 误差。

135. **✅ 单调 net-gain rip-up：比 `bad_net_first` 更强的单板攻坚法（2026-12-06，B08A_b5 21→5）**
    tinsel 的 `out_v_tinsel/B08A_FC1_b5/run_C/repair_ripup.py` 做法：
    - 以「已布好的计划」为初始状态，**逐网尝试**重布失败的网；
    - 布不通就用 `DEBUG_SEAL` 诊断出**封堵它的那些网**，rip 掉再重布；
    - **只接受「布通网数净增」的结果，否则回滚** —— 单调不回退。
    - 结果：`B08A_FC1_b5` 149 网 / 144 布通 / failed=5 / errors=0（基线 21，改善 76%）。
    主控已独立复算确认（`v_indep.json`：errors=0 failed=5），并已安装。
    - **它比 `bad_net_first` 强的地方**：`bad_net_first` 是「整板重布 + 换顺序」，
      而这个是**在成功结果上增量推进**，不会把已经布好的 1371 段推倒重来。
    - **剩下 5 个失败网的共性**（tinsel 诊断）：全部是**连接器焊盘级封死** ——
      rip 掉封堵网后，封堵网自己布不回去，说明是连接器出线扇出的**局部容量墙**。
      ⇒ 对这类板，应当给「**连接器焊盘 55 mil 内的网**」更高优先级先布。
    - **可复用的部分**：默认 inflation + 单调 net-gain rip-up 这个策略（`ORDER`/`RIP_HINT`
      是板内常量，换板要替换）。

136. **B08A_FC1_b5 的最终状态（2026-12-06）**
    ```
    plan: 149 网 / 1538 段 / 284 孔 / failed=5 / errors=0 (width=6.0)
    主控独立复算: errors=0 failed=5  ✅
    已安装，route_summary errors=0 failed=5，apply summary 已清除待重写
    剩余 5 个失败网: DATA0, FC_BM9, FC_BM7, FC_BM5, FC_SHIFT_EN
    —— 全部是连接器焊盘级局部容量墙（K135），非长距离拥塞
    ```

137. **🚨🚨 难网攻坚的「顺序即算法」：换个顺序就是换了个问题（2026-12-06 实测）**
    把 tinsel 的 `repair_ripup.py` 产品化成 `work/repair_grind.py` 后，
    **逻辑完全一致，但在同一块板上复现不出它的效果**，原因查清了：

    | 事实 | 数据 |
    |---|---|
    | tinsel 的成功顺序 | 先布 `DATA2/DATA6/DATA4/DATA5/FC_SUM8/FC_RQ_QVAL2`（各 20~40 s），再攻硬网 |
    | 我按 `net_span` 升序 | 先攻 `FC_SHIFT_EN`（span 457）、`FC_BM5/7/9`（546）—— 全是最难的 |
    | 我按 `net_span` 降序 | 先攻 `FC_SUM8`（span 3244），**180 s 失败**；而 tinsel 布它只用 26 s |
    | **真因** | `FC_SUM8` 面对的**铜状态不同**（tinsel 先布了 4 个 DATA 网占了通道）|

    - **结论**：这些网的可布性**强依赖于之前的布线顺序**，不存在
      「按某个几何指标排序」的通用最优顺序。tinsel 的 `ORDER` 是**在那一局铜上试出来的**，
      不是可以从几何推出来的。
    - **代价**：tinsel 在 `B08A_FC1_b5` 上跑了 **4055 s（68 分钟）**才 21→11，
      再约 1 小时到 5。按此速率，26 块 `failed>=10` 的板需 **40+ 小时**。
    - **纪律**：整板难网攻坚**只能挑 3~5 块最有价值的板**做完整 grind；
      其余按 **F2** 留给用户手补（单网 10~15 分钟预算）。
      不要试图「全批跑一遍」——那不是算力问题，是**收益/时间比**问题。
    - `work/grind_free.py`（只做 free 不 rip）也没找到捷径：
      「能不能 free 布通」本身也取决于顺序，free-only 扫描在 b5 上 11 个全失败，
      而 tinsel 在同一局的特定顺序下有 6 个能通。
    - **可复用的部分只有**：默认 inflation（K134）+ 单调 net-gain + 单次回滚的**框架**，
      但**每块板的 ORDER 必须现场试**，不能套用。

138. **B08A_FC1_b5 是唯一用 tinsel 策略跑完的板（2026-12-06 收尾）**
    149 网 / failed=5 / errors=0（基线 21，改善 76%），已安装并经主控独立复算。
    剩余 5 个：`DATA0`、`FC_BM9`、`FC_BM7`、`FC_BM5`、`FC_SHIFT_EN`
    —— 全部是**连接器焊盘级局部封死**（rip 掉封堵网后封堵网自己布不回去），
    按 F2 留给用户手补。

139. **🚨 停进程绝不能用命令行子串匹配 —— 会杀掉父进程和其他实例（2026-12-06，我的失误）**
    为了停掉一个退化的路由任务（`bad_net_first.py B09A_FC2_b4`，92/143=64% 硬网，
    按 K130 本就不该启动），我用了：
    ```powershell
    Get-CimInstance Win32_Process | Where-Object {$_.CommandLine -match 'router_neg18'} |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
    ```
    - 后果：**连带杀掉父进程链，用户窗口标题从 `BM1746N1` 变成我的工程**
      （`lceda-pro` 宿主进程还活着，但用户的工程窗口丢了）。
    - **纪律**：停进程只许 `taskkill /T /F /PID <精确 PID>`，
      PID 必须来自**上一秒刚查的 `Get-CimInstance` 单条记录**。
      绝不用 `CommandLine -match` 批量 `Stop-Process`。
    - 另外：`taskkill /T` 会杀整棵子树，**杀前必须确认根 PID 是
      `apply_all`/`writer` 而不是 `apply_plan`**（K90）。

140. **写板器 `track-list`/`drc` 读数为 `err no json` ≠ 写入失败（2026-12-06，B06A_b2）**
    `apply_apply_summary.json` 里出现
    `tracks: "err no json in ...apply_tracks.json"`、`drc: "err no json ..."`，
    同时 `skip_reason: null`。看起来像失败，实测：
    - 现场 `pcb track-list` 读回 **2370 段**（正是计划段数）；
    - 现场 `pcb drc` → `{'Connection Error': 229, 'No Connection': 229}`，
      **无 `Clearance Error` 键 = 0 处**；
    - K93 核对：非电源未连 **30 == 计划 failed 30**，网名集合完全一致。
    ⇒ **铜已正确落盘，只是写板器自己的读数那一步超时/被截断**。
    - **判据**：summary 读数为 `err ...` 时，`tracks` 必须是 `None`/字符串，
      而**不是**一个偏小的整数。此时要**现场重读**（`track-list` + `drc`），
      并按 K93 核对，**不要直接判失败重写** —— 重写会白烧几十分钟（K109 同源）。
    - 这次 `ACTION_BUSY` 的处置（K101）：写板进程 CPU≈0.6s 确认卡死 →
      `taskkill /T /F /PID <精确>` → `easyeda daemon stop` + 后台 `daemon start`
      → health 出窗口 → 立即恢复。**全程没碰 lceda-pro**。

141. **🚨 仿真判据的两个假 PASS 陷阱（2026-12-06，72 板 ModelSim 联合仿真）**
    两条都实际发生过，都会把「没验证」说成「通过」：

    **(a) 缺金标准被当成通过。** `Simulation4/work/cmp_layers.py` 原逻辑在
    参考文件 `Simulation/rtl/dump_<层>_<v>.hex` 不存在时直接 `continue`，
    最后一律打印 `ALL LAYERS PASS`。
    - 实际后果：第二批 `sim_v9_16`（向量 8-15）用空 `init/` 跑出全零输出，
    比对器报「ALL LAYERS PASS」，我差点把它当成功。
    - **修法（已落地）**：无参考 ⇒ 记 `UNVERIFIED`，不计入通过，退出码非 0。
      摘要行必须是 `N/M vectors all-layers exact (K UNVERIFIED)`。
    - **通用判据**：任何比对工具的「参考数据缺失」必须与「比对通过」区分开，
      默认值必须是**未验证**，不是通过。

    **(b) 参考数据本身全零会被读成「完美匹配」。** `weights/x28s/vectors/`
    里 **向量 8 的 img_8 / exp_c1_8 / exp_p1_8 / exp_c2_8 / exp_p2_8 /
    exp_fc1_8 / logit_8 全是零**（784/4608/1152/1600/400/32/10 行全 `00`），
    而其余 15 个向量的对应文件都非零。
    - 后果：向量 8 的 `argmax_exp=0 argmax_got=0 logits_match=yes` 是
      **两个零匹配**，`logits_match` 等于自欺。真实判据必须加「logits 全零 ⇒ 
      该向量无效/跳过」这条。
    - **纪律**：跑任何向量前先做数据体检：
      `img_v / logit_v` 的非零行数必须 > 0，否则该向量**没有参考价值**，
      报告里写「数据缺失」而不是 PASS/FAIL。

    **(c) `init/` 目录必须跟着 DUT 走。** DUT 里写的是相对路径
    `.INIT("init/supervisor_lo.hex")`，仿真目录必须有 `init/`（12 个文件）。
    缺了不会报错——`$readmemh` 静默失败，ROM 全零，状态机永不动，
    测试台只报 `TIMEOUT` + `INPUT nonzero=0`。
    - **判据**：仿真目录创建后立即 `ls init | wc -l == 12`，
      且日志里必须有 `model loaded` 之后正常的 `[LD] sel=...` 装载行。

142. **金标准只覆盖向量 0-7，8-15 没有逐层参考（2026-12-06）**
    `Simulation/rtl/dump_*_<v>.hex` 只有 v=0..7（11-21 那次只落了 8 个向量的
    逐层 dump）。所以：
    - 向量 0-7：可用**逐层字节比对 + 阶段时间戳逐 ns 比对**（双轨，最强）；
    - 向量 8-15：只能靠测试台自报的 `argmax`/`logits_match`，
      **必须另建「logits 对 numpy 参考 `vectors/logit_v.hex`」的独立比对器**，
      否则只有单轨证据。
    - 数据体检结论：除向量 8 外，9-15 的 `img/logit` 都非零，可用。

141. **🚨🚨 难网的真正根因：90~100% 的失败网连到板底边连接器（2026-12-06 实测，用户已裁决）**
    对全部有 `failed` 的板逐网统计「它的焊盘里有没有落在下连接器带（y<450）」：

    | 板 | failed | 连底边 | 占比 |
    |---|---:|---:|---:|
    | `B08A_FC1_b5` | 5 | 5 | 100% |
    | `B06A_CONV2_b5` | 10 | 9 | 90% |
    | `B08A_FC1_b3` | 32 | 29 | 91% |
    | `B09A_FC2_b7` | 19 | 19 | 100% |
    | `B10A_ARGMAX_b3` | 19 | 19 | 100% |
    | （全批）| — | — | **30 块板 ≥50%** |

    **机理**：底边连接器带占 `y 0..430`，第一排 IC 从 `y=444` 起，
    **逃逸缝只有 13.8 mil**（K65 早就记录过）。50~100 个连接器网要从这条缝挤出来，
    必然有 5~32 个挤不过。**这不是布线算法能解决的，必须动布局。**
    - 判据：`min(pad.y for pad in net.pads) < 450` 即「连底边」。
      30 块板失败网 ≥50% 连底边 ⇒ 上移有效；另 5 块（`B05A_b1` 2/8、
      `B10A_b1` 2/12、`B05A_b4` 0/12、`B07A_b4` 0/12、`B08A_b1` 0/1）不是这个原因。
    - **用户裁决（2026-12-06）**：把 IC 块整体上移。
    - 关键澄清（用户当场纠正过我）：**排针 J1~J4 不动，所以板间连接完全不受影响**；
      上移只让**本板内部**的旧铜悬空，所以是**每块板独立处理**，
      不是「全批作废」。`failed=0` 的 9 块板**完全不用动**。

142. **IC 上移的实施口径（2026-12-06，已落地脚本）**
    | 类别 | `kind` | 是否上移 | 依据 |
    |---|---|---|---|
    | IC | `IC` | ✅ | 就是它们挡住了逃逸缝 |
    | LED | `LED` | ❌ | **C2**：最右固定列、`rot=0`、122 mil 节距 |
    | 背面驱动件 | `Rled`/`Rbase`/`Q` | ❌ | **C2：必须与 LED 同 y** |
    | 连接器 | `conns`（单独存）| ❌ | **B3**：位置由叠板咬合决定 |

    - 位移量：`shift = min(max_shift, 顶部余量 - 20)`，
      顶部余量 = `2797.766 − 本板 IC 上缘`。
    - **实测余量**（`work/plan_shift_ic.py`）：47 块里
      **28 块可移 300**、34 块可移 150+、最小 46（`B05A_b2`/`B07A_b2`）。
    - **跨层冲突预检**（`work/check_shift_conflicts.py`）：上移 300 后
      **只有 3/42 块有问题**（`B05A_b1` 5.65、`B08A_b1` -0.80、`B09A_b12` -35.30），
      因为背面件集中在右侧走廊、IC 在中间，上移后自然错开。
    - **脚本**：`work/shift_ic_blocks.py --boards ... --apply`（改 `pcb_bN.json`，留 `.bak_shift_<ts>`）
      → `work/apply_shift_to_dump.py <board>`（改 dump 供离线试布）。

143. **🚨 `pcb_bN.json` 的 `y` 是 bbox 中心，dump 的 `y` 是封装 anchor（G4/K40 的具体案例）**
    用 `apply_shift_to_dump.py` 把上移量套到 dump 上时，**必须按 bbox 中心对照**：
    ```
    按 anchor 比：  B08A_b3 位移众数 = 297 mil，只有 5/12 一致 ❌
    按 bbox 中心比：B08A_b3 位移     = 300 mil，12/12 一致 ✅
    ```
    原因：部分封装的 `anchor → bbox 中心` 差 3.5 mil（`U9041/U9042/U9043` 等），
    混用两种语义会得到「差一点点」的假位移。
    - **自检**：一致率必须 ≥90%，否则拒绝继续（脚本已内置 `return 3`）。
    - 得到正确位移后，上移 300 mil 使 IC 最低 `bbox.minY` 从 444 变成 **744.1**，
      底部逃逸缝 **13.8 → 314 mil（24 倍）**。

144. **🚨🚨🚨 HPCC 云集群：`squeue` 看不到别人 ≠ 没人排队；`--account` 缺了就静默失败（2026-12-06，浪费 1 小时混乱）**
    用户提供云服务器（`cancon.hpccube.com:65023`，账户 `xc7a75t`，**共享型**，199 节点 6368 核）
    专门让我把离线布线挪上去加速。我连续三次把作业规格缩小（32→16→8 核）并反复误判，
    真实原因有两条，都不是"我要求太多"：
    - **① `PrivateData = jobs / part_extend / usage / users`**：
      集群把**其他用户的作业对我完全隐藏**。所以 `squeue -a` 返回 0 行、`squeue -u me` 也空，
      看着像"整机没人用、我随时能跑"；但 `sinfo` 显示 5728/6368 核已分配、只有 114 核空闲。
      ⇒ **判断"有没有排队"只能看 `sinfo` 的空闲核，不能看 `squeue`**。
    - **② 提交必须带 `#SBATCH --account=xc7a75t`**：
      不带的话 `sbatch` 报 `Invalid account or account/partition combination specified`；
      更坑的是**在 `/tmp` 下建脚本会先报 `权限不够`**，两个错叠在一起容易被当成"脚本有问题"。
      ⇒ 脚本一律建在 `~/` 下。
    - **③ 配额是「单用户最多 20 个运行作业 / 20 个提交作业」**：
      想多拿核应**多提交几个小作业**去填空隙，不要单作业索要满节点（32 核满节点会长期 PENDING）。
    - **实测**：8 核 / 16 核作业 **15 秒内**就在 `j09r1n04`、`e10r3n12` 上调度成功；
      32 核要等到整节点空出来（`StartTime` 才给 17:00）。最终采用 **16 核 / 56 GB / 15 并发**，
      job `130279529` 立即 RUNNING。
    - **`--mem` 要 ≤ 3569 MB × 核数**（`DefMemPerCPU=3569`），16 核上限 57 GB，取 56 GB。

145. **云端布线作业的架构（`cloud/` 目录，2026-12-06 落地）**
    - **契约极简**：`dumps/<板>.json` 进 → `out/<板>/plan_final.json` + `verify.json` + `summary.json` 出。
      纯 numpy/scipy 计算，**不碰 EDA、不需要图形界面**。
    - `cloud/job/run_cloud.py`：板级并行（`--workers N`），每块板
      `round1 空板全布` → `round2+ 以上轮为 seed 只重布失败网`，每轮都跑 `verify_plan` 复算，
      选优口径 `(未布数, 间距错误)` 字典序（K92）。
    - `cloud/pack_dumps.py`：挑出「failed>0 或没有计划」的板打包上传（本次 37 块 / 31 MB），
      有 `dumps_shift/` 版本时优先用它（IC 上移版）。
    - `cloud/ingest.py`：取回后 **4 道闸门**（网数不丢 / `errors==0` / 云 failed < 本地 /
      本地用 K131+K132 修正版复算也 ==0），全过才安装，并留 `.bak_cloud_<ts>`。
    - **Python 环境**：登录节点 `python3` 是 3.6.8 无 scipy，`/usr/local/bin/python3.8` 在
      `cd ~` 后失效；**唯一可靠做法是自建 venv**
      `/public/home/xc7a75t/venv`（`--system-site-packages`，Python 3.9.6 + numpy 1.21.2 + scipy 1.7.1），
      且必须 `export LD_LIBRARY_PATH=/public/software/Biosoft/python3.9.6-gcc485/lib`。
    - **用户明确要求：所有脚本必须有硬超时**（"你的脚本总是容易卡住"）：
      路由器子进程 `timeout=tmax+1800`、复算 `timeout=3600`、Slurm 外层 `timeout 70h`。

146. **🚨🚨 EDA 连续跑一整天后写入速度会退化到 1/5，整体重启才能恢复（2026-12-06 实测）**：
    同一块板、同一份计划、同一台机器：
    - 白天（EDA 已连续工作 ~10 小时、46 块板、上千次 plan-apply）：**60~210 秒/分块**
    - 整体重启 EDA 之后：**4~20 秒/分块**，B08A_b5 整板 1538 段 / 24 块 **339 秒** 写完
    - 用户当时的判据就一句「之前一张 PCB 只要 5 分钟，现在明显慢」——**这个直觉是对的**。
    - **处置**：连续写板超过 ~3 小时就主动重启一次 EDA（脚本 `tools/eda_recover.py --recover`），
      流程：停写板 → `easyeda daemon stop` → 关 `lceda-pro` → 重开 → 等连接器 →
      `project open --project-uuid` → `doc ls` 复核。
    - **前提**（K80 的禁区仍有效）：先确认 `Get-Process lceda-pro | MainWindowTitle`
      **不是用户的 `BM1746N1`**。本次标题是 `B08R_FC1`，用户工程不在这个实例里，才敢重启。
    - 重启后窗口 id 会变（`9ca55f09…` → `50c66976…`），必须重新从 `easyeda health` 取。

147. **🚨 `pcb_bN` 文档 uuid 会随工程重开而变，写板/增量脚本必须读工程元数据**：
    实测 `B08A-7_FC1_PCB` 从 `95a5482e4a38542e` 变成 `b1fe21e61b759b25`，
    `B08A-9` 从旧值变成 `152a4f3490571c3c`。拿 `audit_all.json` 里的旧 uuid 会报
    `no document named or with uuid`。
    **唯一可靠来源**：`groups.docs(<组>)`（读 `split_projects.json`），`delta_apply.pcb_uuid()` 已改。

148. **🚨 写板 60~70 秒的 `doc open: connector did not respond — context deadline exceeded`
    有两个不同成因，处置完全相反**：
    - ① **daemon 窗口 id 过期**：`easyeda health` 能取到新 id，重发即成功（K105）。
    - ② **`ACTION_BUSY: a write/document transition is being verified`**：
      有事务卡在验证里。此时**先停写板器**（`taskkill /T /F <apply_all pid>`），
      再 `daemon stop` + `daemon start`。**写板器不停就会一直重试、一直续命**（K101）。
    - 判据：手工 `easyeda doc open <uuid> --project <uuid>`，1~2 秒成功 ⇒ 环境没问题，
      是脚本用了过期 id；报 `being verified` ⇒ 走 ②。

149. **🚨🚨 增量写铜（`work/delta_apply.py`）把写板从小时级压到分钟级**：
    K56 已证明 `plan-apply` **不会**删计划里不存在的网的旧铜，所以只补「原来 failed、
    现在布通」的那几个网就够了，不必整板 rip-up 重写。
    - 实测：B09A_b7 补 17 个网 **239 秒**（含 doc switch / save / DRC）；
      对照整板重写同尺寸板 700~850 秒。
    - **成立前提**：板上已有铜必须来自基线计划。判据用「增量网 = 基线 failed ∩ v2 已布通」，
      写完立刻 `pcb drc`，Clearance 必须 0，否则该板退回整板重写。
    - **必须 `doc switch`**：只 `ensure_project` 不切页时，`doc ready` 会空转 12 轮
      （实测每轮 10 秒，看起来像卡死）。
    - 全程持 `edalock` 单写锁（E6）。

150. **写入速度的决定因素排序（实测）**：EDA 进程新鲜度 ≫ CPU 争抢 > 块大小。
    - 路由进程 6 个跑满时，同一分块 27s → 210s；把路由进程设 `BelowNormal`
      （PowerShell `(Get-Process -Id X).PriorityClass='BelowNormal'`）后恢复到 ~80s。
    - 但**同样的负载下，刚重启的 EDA 仍然是 10~20s/分块** ⇒ 先重启 EDA，再谈并发。
    - `chunk=6` 保持不变（K103）：它影响的是单事务时长（ACTION_BUSY 风险），不是吞吐。
151. **🚨🚨🚨 EDA 越写越慢的真因是 Chromium 缓存膨胀到 21 GB，清缓存比重启更有效（2026-12-07 实测）**：
    `C:\Users\<user>\AppData\Local\lceda-pro\cache.x64.3` 整个 **22 GB**，其中
    **`Service Worker` 一个目录 21 GB**、`Code Cache` 487 MB、`Crashpad` 128 MB。
    - 症状演进：刚重启 10~20 秒/分块 → 跑 1~2 小时后 30 秒 → 再久 60~120 秒，
      表现为「同一块板越写越慢」，而 CPU 只有 16~34%（不是算力问题）。
    - **处置（顺序）**：①停写板器（`taskkill /T /F <apply_all pid>`）→ ②`easyeda daemon stop`
      → ③关 `lceda-pro` → ④**只删缓存子目录** → ⑤重开应用 + daemon → ⑥`project open`。
    - **可以删**：`Service Worker`、`Cache`、`Code Cache`、`GPUCache`、`GrShaderCache`、
      `ShaderCache`、`DawnGraphiteCache`、`DawnWebGPUCache`、`GPUPersistentCache`、
      `Shared Dictionary`、`blob_storage`。
    - **绝对不能删**：`IndexedDB`（9.6 MB）、`Local Storage`、`Network`、`Preferences`、
      `Local State` —— 工程本地数据在这里。删完 22 GB → 140 MB，工程照常打开、
      `doc ls` 全部正常。
    - 效果：分块 **30~120 秒 → 3~5 秒**，一块 1600 段的板 2~4 分钟写完。
    - **纪律**：长跑写板超过 2 小时就先看这个目录大小；>1 GB 就清，别等它退化。

152. **🚨🚨 跨仿真器移植：`always @*` 不能用来做「组合逻辑初值化」（2026-12-07，云端 iverilog 全 z 的根因）**：
    `models_eda.v` 里四个存储器（2×27C512 EPROM / HY6264 / CY62256）的地址译码写成
    ```verilog
    always @* for (j = 0; j < 13; j = j + 1) a[j] = (a_raw[j] === 1'b1);
    ```
    这是「X 乐观译码」（未知地址位当 0）。**`always @*` 的初始求值不被 LRM 保证**：
    ModelSim 在 t=0 会执行一次，Icarus **不执行**。于是只要地址在 t=0 后没变化过，
    `a` 永远停在 `x` ⇒ `mem[x]` 读写全部落空 ⇒ 权重/输入/中间结果全丢 ⇒
    寄存器锁存到 `z`，整条 C1 数据通路全 `z`。
    - **判别指纹**：`addr5` 能写成功而 `addr0` 失败 —— 因为 `addr5` 之前地址变过（触发了敏感块），
      而 `addr0` 是 t=0 的第一次写，从未触发。
    - **修法**：函数 + **连续赋值**（无条件求值），两个仿真器一致：
      `function [12:0] xopt; input [12:0] v; integer k; begin for (k=0;k<13;k=k+1) xopt[k]=(v[k]===1'b1); end endfunction`
      + `wire [12:0] a = xopt(a_raw);`
    - 另：iverilog 在 `posedge ~WE` 的那个 delta 里 `din` 尚未稳定，写块要 `#0` 后再采样。
    - **通用规则**：凡「t=0 就必须有确定值」的组合逻辑，**不许**用 `always @*`，
      必须用连续赋值或加 `initial`。移植到不同仿真器前先扫一遍这个模式。

153. **云端 72 板仿真设施（2026-12-07 建立）**：
    - 集群 `cancon.hpccube.com:65023`，用户 `xc7a75t`，**没有 ModelSim**，
      改用**自编译 Icarus Verilog 12**（`~/sim72/icarus/install/bin`）。
    - 全 72 板 DUT 必须用 **`-g2012`** 编译（测试台里有 `fork...join_any` + `disable`）。
    - `init/`（12 个 hex）必须与运行目录同级，DUT 里是相对路径，缺了静默全零（K141c）。
    - **按向量分作业**并行跑：`sbatch --array=0-15 ~/sim72/run_vec.slurm`，
      每向量一个独立目录 `~/sim72/runs/v<N>/`。单向量 iverilog 比 ModelSim 慢 10~20 倍，
      16 向量串行会超 3 天时限。
    - 资源：`--cpus-per-task=4 --mem=4000M`。**8G/2核会被拒**（内存:CPU 比超 DefMemPerCPU）。
    - 判据不变：`cmp_layers.py`（7 层逐字节，只有 v0~v7 有金标准）+
      `cmp_logits.py`（v9~v15）+ `check_vectors.py`（v8 全零缺陷）。

154. **🚨🚨 ModelSim(原生 Windows exe) 打不开 Git-Bash 的 `/d/...` 路径 → `$readmemh` 静默全零
    （2026-12-07，Simulation5 联合仿真 v1「7 层全 00」的真因）**：
    - 现象：v0 PASS，v1 **7 层全部差 32~4608 字节，参考非零、实测全 `00`**，
      测试台还报 `argmax_exp=0 argmax_got=0 logits_match=NO`。
      看起来像"逻辑坏了"，其实是**输入图像和权重根本没读进来**。
    - 真因：Git-Bash 里 `ROOT=$(cd ...; pwd)` 得到的是 POSIX 路径 `/d/Document/...`，
      直接拼进 `+wbase=` 传给 `vsim.exe`，ModelSim 当作相对路径，
      `$fopen` 失败后 **`$readmemh` 不报错、不中断**，payload 保持全零。
      `export MSYS_NO_PATHCONV=1` **解决不了**——变量值本身已经是 `/d/` 形式，
      不是参数转换阶段被改的。
    - **修法**：在 shell 里显式转换盘符前缀
      `win_path() { echo "$1" | sed -E 's|^/([a-zA-Z])/|\U\1:/|'; }`
      → `D:/Document/...`，再传 `+wbase=`。
    - **硬闸门（更重要）**：ModelSim 的 `$readmemh` 无返回值、无错误。
      必须改成先 `$fopen` 预检再读，失败 `$fatal`：
      ```verilog
      integer chk_fd;
      task read_mem_or_die;
        input [1023:0] path;
        begin
          chk_fd = $fopen(path, "r");
          if (chk_fd == 0) begin
            $display("FATAL: cannot open memory file: %0s", path);
            $fatal(1, "missing memory init file");
          end
          $fclose(chk_fd);
          $readmemh(path, payload);
        end
      endtask
      ```
      本工程 12 处 payload 读取已全部替换。
    - **判据**：日志里出现 `Failed to open readmem file` 就是这一类；
      但**没有该警告也可能是路径错**（某些版本静默），
      所以必须靠 `read_mem_or_die` 主动断言。
    - 副产物：`tb_numeric_current.v` 的**模块名是 `tb_numeric`**，
      `vsim <顶层名>` 要写 `tb_numeric`，写文件名会报
      `Failed to open -f file "tb_numeric_current"`。

155. **Simulation5 结构（2026-12-07 建立）**：
    - 12 组独立 ModelSim 工程 + 1 个联合工程，13/13 `project compileall` 实测 OK。
    - **组级 DUT 与联合 DUT 实例集合完全相等（902/902，双向差集 0）**，
      证明两者用的是同一份严格网表（`work/verify_same_netlist.py`）。
    - 组级端口方向必须按「组内是否有 output 引脚驱动该网」判定，
      否则纯组合板（B12）的 63 个边界网全成 inout，输入悬空 → 输出塌成 X。
    - `.mpf` 里**源文件必须写绝对路径**（相对 `..` 会被 ModelSim 解析成 `.`），
      且 `vlog_options` 不能写 `-g2012`（ASE 10.5b 不认，那是 iverilog 的选项）。
    - 联合测试台用 `fork...join_any`，必须 `-sv`；组级 DUT 是纯 Verilog-2001，不需要。

156. **🚨🚨🚨 「布不通」的第一嫌疑永远是 A* 扩展上限 vs 栅格规模，不是几何（2026-12-07 实测，纠正 K96/K97 的一部分）**：
    `router_v18.py` 的默认 `ROUTE_STEP=4` ⇒ 网格 `985×808×6 = 478 万格`，
    而 `ROUTE_PASS0_EXPAND=250k`、`ROUTE_ITER_EXPAND=1M,3M,8M` 在这个尺度下
    **连网格都盖不住**，长网必然报 `no path`；它和「真的没路」在日志里长得一模一样。
    - **铁证**：`B09A_FC2_b4` 的 `/B09_S09_FC2/FC_PSUM11`（J1.36→J4.21，2850 mil）
      在**空板**上：1M/3M 上限 → `no path`（7.5s / 22.6s）；
      提到 **8M → 31.5s 布通**（8 段 1 孔）。同一份 dump、同一个模型。
    - 用 BFS 直接跑连通性：从该焊盘出发要访问 **365 万格**才到目标 ——
      说明 `no path` 是**预算耗尽**，不是不连通。
    - **修法（本轮采用）**：`ROUTE_STEP=11`。11 > 10.5（`TRACK_INFLATE`），
      栅格化按整格进位仍满足 10.02 最小节距；网格缩到 `358×294×6 = 63 万格`，
      8M 上限相当于 12 倍网格，实测 **10 条残网 → 0**（B08A_FC1_b3、B09A_FC2_b3），
      且 `verify_plan` 复算 errors=0。
    - **判据**：报「布不通」前，必须做一次**空板单网探针**：
      空板都 `no path` ⇒ 先加扩展上限/换 STEP，**不许**下「几何无解/要动布局」的结论。
    - 配套：`ROUTE_PASS0_FULL` 也要一起给（>1800 mil 的边默认走 `MAX_EXPAND`），
      只设 `ROUTE_PASS0_EXPAND` 对长边**无效**（第一次重启 b4 就栽在这）。

157. **`pcb plan-apply` 对「计划里出现的网」是整网替换，电源缝合必须把已有铜并进计划（2026-12-07）**：
    第二轮只写 5 个新缝的 `+VLED` ⇒ 返回 `linesDeleted: 20, viasDeleted: 4`，
    把第一轮已经连好的 20 段全删了，剩下一堆未连。
    - **修法**（`work/power_vias.py`）：每轮计划 = dump 里的既有电源铜 + 本轮新增，
      并且把 DRC 判为「孤立过孔」的点位剔除、下一轮换点重试。
    - **判据**：`apply_rN.txt` 的 `linesDeleted` 不应大于本轮要替换的旧缝线数；
      若远超，就是漏并了既有铜。

158. **电源缝合的栅格余量：`build_masks` 不含板铜，且格心标记会吃掉 STEP/2（2026-12-07）**：
    - `router_v18.build_masks()` **只标焊盘**，路由器自己的铜靠 `rebuild()` 逐个 replay。
      缝合工具必须自己把 `dump.copper` 的走线/过孔灌进掩膜，否则短线直接穿过信号线
      （实测 13 处 `Track↔Track/Via/Hole` 0.0~0.5 mil）。
    - 格心标记误差最大 STEP/2，缝合用 `ROUTE_STEP=4 + PAD_INFLATE=12 + TRACK_INFLATE=13
      + VIA_PAD_INFLATE=21 + VIA_TRK_INFLATE=24`，并在写盘前对每段缝做**精确复算自检**
      （真实间距 +0.5 mil 余量），不合格就继续 BFS 找更远的点，而不是整条丢掉。
    - 连接器电源脚（40/板）在连接器带内被信号线围死，**固定候选位只能找到 28~37/40**，
      BFS 才能做到 **40/40**。

159. **🚨 `edalock` 会在 4×STALE 后把锁判为陈旧并让别的进程抢走（2026-12-07 实战）**：
    长跑任务（`power_vias.py`）只 `with eda_lock(...)` 拿一次锁、不续心跳，
    持锁 68 分钟后被后来的写板器判定过期抢走 → **两个写者同时写 EDA** →
    `ACTION_BUSY: a write/document transition is being verified` 死锁。
    - **纪律**：任何单次持锁超过 5 分钟的脚本必须起心跳线程
      （`from edalock import heartbeat` 每 45 s 调一次），`power_vias.py` 已加。
    - 判断：`edalock.py status` 显示的 pid 不是你预期那个，就说明锁被抢了。

160. **`pcb dump` 的 stdout 尾部会跟 `⚠ staleRisk ...` 提示行，`json.load` 直接炸**：
    `router_v18.Model(path)` 内部是 `json.load`，拿到带尾随文本的 dump 会抛
    `JSONDecodeError: Extra data`。`power_vias.py` 现在把 dump 另存一份纯净 JSON
    （`dump_clean_N.json`）再交给路由器，原文件保留给 `jl()`（raw_decode）解析。

161. **`plan-apply` 只报 `kind: length` 的差异时，铜其实已经写入**：
    `ok:false / reconciled:false` 但 `linesCreated>0`、`otherNetsIntact:true`、
    `mismatches` 全是 `length` ⇒ 引擎长度归一化差异，**不能整块判失败**。
    `apply_plan.py` 与 `power_vias.py` 都已按这个口径容忍，避免"写进去了又重写一遍"。

162. **残网的真解是"放宽到合法下限 + 允许 rip 邻居"，不是动布局（2026-12-07）**：
    - `B06A_CONV2_b2` 7→0、`B09A_FC2_b5` 20→12/20→0 分支，用的是
      `ROUTE_VIA_PAD_INFLATE=18`（真实下限 17.99）+ `ROUTE_PAD_INFLATE=9.5`（下限 8.98）
      + `--rip-max 24` + `--time 2400~3000`，**布局一个器件都没动**。
    - 放宽模型后必须用 `verify_plan.py` 复算（合法模型也会因栅格取整留下 3~5 mil 的
      track-pad 违规）：`work/nudge_clearance.py` 能修大部分；修不了的按"绕到两个焊盘
      之间的竖直通道"手工改线（45° 折角、端点必须落在既有段上），改完必须 0 error 才许装。
    - 判据：`install_s11.py` 四道闸门（网集合 / 复算 0 error / failed 严格下降 / 不出板框）。

163. **🚨 EDA 应用自己退出时，daemon 重启永远救不回来 —— 必须先查 `lceda-pro.exe` 在不在（2026-12-07 空转 1 小时）**：
    21:42 之后队列每 3 分钟报一次「没有 EDA 窗口 → 重启 CLI daemon → 仍不可用」，
    连续空转 **1 小时**，10 块 B08A 板全被判 `无法打开工程`。
    - **真因**：`lceda-pro.exe` **整个进程不存在了**（应用被升级/关闭，版本从
      V4.1.105 变成 **V4.1.126**）。daemon 只是一个转发进程，应用不在时它重启多少次
      都没有窗口可连，`windows: []`。
    - **判据（恢复流程第一步）**：`Get-Process lceda-pro` 为空 + `easyeda health` 的
      `windows` 为 `[]` ⇒ 不是 daemon 死锁、不是 ACTION_BUSY，是**应用没开**。
    - **处置**：`Start-Process 'C:\Program Files\lceda-pro\lceda-pro.exe'`（应用已经不在，
      不属于 K80 禁止的「杀 lceda-pro」）→ `easyeda daemon start` →
      `easyeda project open --project-uuid <组> --allow-discard-unsaved` → 重取 windowId。
      实测从启动到 `project open ok` 约 2 分钟，已完成的板在盘上不受影响。
    - **纪律**：看门狗遇到「no window」必须**先区分「窗口丢了」和「应用没了」**，
      只看 daemon 健康会一直自欺；连续 3 次 daemon 重启无效就应停下来报「应用不在」。
    - 副作用提醒：EDA 升级后连接器版本可能不匹配（本轮 connector 1.24.0 + 4.1.126 正常），
      恢复后第一条 `pcb dump` 成功才算恢复完成，否则先验连接器兼容性。

164. **🚨🚨 `easyeda daemon start` 是**前台阻塞**的，被 `timeout` 包住 = 到点把健康 daemon 杀掉，
     而连接器断线后只会 `GoingAway` 关闭、**永不自动重连**（2026-12-08 04:06 实测，我自己造的）**：
     为了重启 daemon 我写了 `timeout 90 easyeda daemon start`，它打印 `listening` 后继续运行，
     90 s 时被 SIGKILL。之后所有 CLI 调用瞬间失败（`document.current ok:false, durationMs:0`），
     并在 04:06:30~31 的一秒内把整块板的 6×pour-fit + rebuild + save + drc 全部打空，
     看起来就像「EDA 卡死 / 板子坏了」，其实**一次请求都没到 EDA**。
     - **正确启动**：`easyeda daemon start --background`（detach，日志 `~/.easyeda-agent/daemon.log`，
       返回后 `curl 127.0.0.1:60832/health` 能答才算起来）。**绝对不要**用 `timeout` 包 `daemon start`。
     - **判据**：`health` 的 `windows: []` + 审计日志里成串 `ok:false durationMs:0` ⇒ 连接器掉了，
       不是 EDA 慢、不是布局问题、不是 DRC 问题。
     - **恢复**：daemon 在后台起来后，连接器**仍不会自己回来**（实测等 30 分钟、
       把窗口 `SetForegroundWindow` 提到前台、对窗口发 `Ctrl+R` 全部无效）⇒ 只能**重启 EDA 应用**
       （`taskkill /IM lceda-pro.exe` 属 K80 禁止项，必须让用户关掉重开；应用不在时按 K163 启动）。
     - **纪律**：长跑批处理（pour / plan-apply / drc）之前先确认 `health` 里 `windows` 非空，
       并且**任何 daemon 重启都不得与批处理并行**——批处理中途 daemon 一死，整批就是白跑。

165. **🚨🚨 `pcb drc` 必须「前台窗口 + 长超时 + 只跑一次」，否则每跑一次就白屏一次（2026-12-08 实测，是"脚本一执行就卡死"的真因）**：
    官方 `easyeda pcb drc --help` 原文：**后台/被遮挡的窗口永远跑不完 DRC 的画布重算**，
    超时后把它提到前台跑一次，**绝不能在循环里重试**——每次重试都往同一个 webview 上再压一次重算，越压越死。
    - 旧 `pour_board.py` 用默认 `--timeout 60`（6 层铺铜板远远不够）+ `run()` 里自动重试一次
      ⇒ 铺完铜的板一做 DRC 就掉连接器、EDA 白屏，接着后面所有板 `rc=1 0s`。
    - **修法**：`focus_eda()`（SetForegroundWindow 我们自己的窗口）→ `pcb drc --json --timeout 900`
      → `attempts=1`（不重试）；批处理里每块板开始前也先提一次前台。
    - 修后实测：B03-7 / B11-1 / B11-2 / B12-2 / B12-3 / B01 / B04R-1/3/4/6/7/9/10/11 **全部一次 DRC 成功、零白屏**。
    - 判据：白屏前一刻日志里通常只有 `drc {}`（空）——说明 DRC 请求超时了，不是板子有问题。

166. **🚨 daemon v1.24.0 的 `/health` 把窗口放在**顶层 `windows`**，`found.raw.windows` 恒为空**：
    只读旧字段的脚本会拿到 `None` → 不传 `--window` → `project open` 报
    `explicit --window and --project-uuid are required`，后续每条命令 `rc=1 0s`（看起来像卡死）。
    `pour_board.live_window()` 已改成「先读顶层 `windows`，再退回 `found.raw.windows`」。

167. **EDA 的 `Service Worker` 缓存能涨到 2.5 GB，是白屏的帮凶**：
    2026-12-08 实测 `%LOCALAPPDATA%\LCEDA-Pro\cache.x64.3` 下
    `Service Worker` 2565 MB、`DawnWebGPUCache` 10 MB（mtime 正好是崩溃那一分钟）、`GPUCache` 2 MB。
    整体移到 `.work_route_20261205/eda_cache_bak_20261208`（**保留可回滚**，不要直接删）后重启，
    内存从 5.3 GB 降到 2.5 GB，同批 16 块铺铜零白屏。
    保留 `IndexedDB` / `Local Storage` / `Preferences`（登录态与本地设置）。

168. **铺铜板的内存刹车**：每铺完一块 6 层铺铜板，渲染进程涨 1.5~1.8 GB（单板 4~5 GB）。
    批处理里「> 5000 MB 就主动重启 EDA 再继续」实测能稳定推进（16 块零失败），
    代价是每 1~2 块多 80 s。**不要把这个重启当成故障**。

169. **🚨 电源剩余脚的真相：不是"没规划"，是「背面 SOT-23 的 GND/+VLED 焊盘在 L2 上没有同层铜，而过孔又放不下」（2026-12-08 实测定量）**：
    - 统计（B05A_b1）：未连电源脚 64 个，其中 **GND 24 个是 Q（SOT-23）在 L2**、
      **+VLED 24 个是 R 在 L2**、+5V 10 个、其余是 J/信号。B05A_b2 只有 19、b3 只有 2。
    - `power_vias.plan_bfs`（走线+过孔）在半径 260/520/1040/2080 下**全部 miss**：
      从焊盘可达的合法格只有 **144 格**（2 万格里），周围全是异网走线；6 层铺铜把 L2 占成 +5V，
      铺铜回流帮不上（BFS 模型里铺铜本来就不算障碍，真正的障碍是**走线密度**）。
    - 直接「焊盘中心打 16/8 小孔」能连上（19 → 7、59 → 2），但**引入两类新错误**：
      `Physical Error`（via-in-pad DFM，每板 11 个）和 **`Clearance Error`（8~78 个）** ——
      后者是因为过孔贯穿 6 层，撞到别的层的走线。**已用 `work/viapad_rollback.py` 全部回滚**（回到 0 Clearance）。
    - 加上真实间距自检（`P._stitch_violations` 按 24/12 保守半径）后只剩 10/64、2/59 可打 ⇒ **增益可忽略**。
    - **结论**：这 ~50 个/板（全批约 1200 脚）是**几何冲突**，只有三条出路：
      ① L2 做**分区铺铜**（GND 条带盖住 Q 列、+VLED 条带盖住 R 列，其余仍是 +5V）；
      ② 重布 L2 走线给过孔腾位置；③ 接受 via-in-pad（有 Physical Error，需树脂塞孔工艺）。
      **不要再用无自检的批量打孔**——它会静默制造几十个 Clearance Error。
    - 判据：任何"打孔连电源"的动作，跑完必须 `pour-rebuild → save → doc reload → drc`，
      且 `Clearance Error == 0` 才算数；`Physical Error` 只登记不判死（DFM 项）。

170. **🚨🚨 K169 的结论被推翻：那 ~1200 个电源脚绝大多数**不是**几何冲突，是「判据模型错」（2026-12-08 定案）**：
    K169 说「只有三条出路」，那是建立在三个错误模型上的。逐条纠正：
    - **错一：用轴对齐包围盒判间距。** `power_vias._stitch_violations` 把每条走线当 bbox，
      一条 45° 斜线的 bbox 是 226×226 的方块 ⇒ 焊盘旁边只要有斜线，整片区域判成禁区。
      换成**精确点/线段/矩形距离**后，同一批 10 个「打不了孔」的点 **8 个直接合法**。
      → `work/exact_clr.py`（seg_pt / seg_seg / seg_box / pad_dist）。
    - **错二：焊盘按外接矩形算铜。** DIP 是 `ELLIPSE`、DIP-20 是 `OVAL`，用 w×h 的方框会把
      贴着圆边走的斜线判成「压焊盘 −3.0 mil」（EDA 原生 DRC 实为 0）。必须按 `shape` 判：
      圆用半径、椭圆用径向、跑道形用「线段 + 半径」。
    - **错三：以为「打不了孔」。** 真正卡住的是**钻孔↔钻孔 11.8 mil（0.3mm）**规则（见 K171），
      不是电气间距。通孔焊盘正中心打孔永远违规，偏到盘边就合法。
    - 结论：**改用 15.75/11.81（0.4/0.3mm）过孔 + 精确几何 + 盘面偏移**后，
      B05A_b1 电源未连 66 → 16、B05A_b2 19 → 7（且余下全是**原本就孤立的信号平面孔**，不是焊盘）、
      B06A_b1 / B09A_b1 / B09A_b11 / B08A_b11 等直接清零。
    - **判据**：先按精确几何算「能不能打孔」，再决定要不要动布局；**不要再拿 bbox 结论去动 PCB**。

171. **🚨 钻孔↔钻孔 11.8 mil（0.3 mm）是与网络无关的硬规则 ⇒ 通孔焊盘正中心永远不能打孔**：
    实测 `Hole to Hole: (+5V) U5005_20 to e1371 distance is 0mil, should be >= 11.8mil` ——
    DIP 焊盘自己的钻孔 31.5 mil，过孔 11.81 mil 打在同一个中心，孔边距 0。
    - **正解**：过孔沿**盘面**偏移到盘边。DIP 焊盘 68.9×55.1，钻 31.5 ⇒ 中心距 ≥ (31.5+11.81)/2+11.8 = **33.5 mil**
      即合法，而盘半宽 34.45 仍包住过孔铜环（相切连通）。
    - 实现：`power_finish.inpad_via()` 以 4 mil 步长沿 x/y 与对角扫描盘内候选点，
      取第一个通过 `E.via_bad` 的位置。b1 的最后 5 个顽固脚靠这招解决 4 个。
    - **同一轮内新增的孔必须同时登记进 `holes` 模型**，否则两个焊盘会打到同一个点上，
      复验报 `Hole to Hole distance 0`（B07A_b2 / B10A_b2 各 1~2 处，已修）。

172. **🚨 过孔规则写入必须「无条件执行 + 现查规则名 + 按读回值选尺寸」（K169 的 Physical Error 真因）**：
    早先用 `pcb config via ... --dry-run` 返回里的 `changes` 字段判断「要不要写」，
    **该字段根本不存在** ⇒ 判断恒为假 ⇒ **一次都没写过**。b1 能用是上一轮手工改过；
    B05A_POOL1_b2 立刻报 11 个 `Physical Error: outer 15.8 should be 19.7~393.7`。
    - 规则名也不一定是 `viaSize`（有些板是厂能力预设的副本）⇒ 必须
      `pcb config get` → 递归找含 `viaOuterdiameterMin` 的字典 → 取它的 `editName`。
    - 写完后**再读一次**该值：`<= 0.45`（mm）才用 15.75/11.81，否则退回 **19.685/11.81**（规则默认合法值）。
    - 落地：`work/power_finish.ensure_via_rule()`。判据：日志里必须出现
      `过孔规则 viaSize minOuter=0.4000mm`，出现 `!! 过孔规则未生效` 就不要打小孔。

173. **写电源铜用 `pcb track` / `pcb via` 直接落，不走 `plan-apply`**：
    plan-apply 是「整网替换」语义（要合并 `existing_power`），块事务超时会触发 ACTION_BUSY（K103/K106），
    而电源收尾只是「几十段短线 + 几十个孔」。直接落的好处：失败只影响一条、可逐条重试、
    不受 chunk 限制、不会误删上一轮成果。
    - 64 块板的实测节奏：每板 20~60 s（含 dump + 2 轮 DRC），比 plan-apply 路线快一个数量级。

174. **🚨 DRC 的 `X is disconnected from other objects of the same network` 是「逐对象」报的，不代表该孔没用**：
    2026-12-08 我按「objType=Via 且报未连」删了 b1 的 13 个「孤立电源孔」，
    结果 +5V 从 8 **变差到 10**（那些孔其实是某个焊盘片段的唯一出口）。
    - **纪律**：不要用「报未连」当「可以删」的判据。要删孔只能用「同网同坐标重复」或
      「Physical Error 明确说尺寸不合法」这两类**确定性理由**（`work/via_fix.py`）。
    - 统计电源进度时也要把「焊盘」和「孤立孔」分开报，否则永远收不到 0。

175. **`pcb snapshot` 要求目标标签页在前台，否则 `PRECONDITION_REFUSED`**：
    「The EasyEDA tab is hidden, so the canvas is not repainted」。
    - 正解：`easyeda doc switch <pcbUuid>` → `SetForegroundWindow`（`.tmp_focus.ps1`）→ 再 snapshot；
      产物路径在返回的 `result.artifactPath`（`.easyeda/artifacts/*.png`）。
    - 后台可用的替代：`easyeda pcb layout render --actual --board dump.json --out board.svg --side both`
      （离线渲染，不抓画布，不需要前台）。

176. **「打板前检查包」的口径（`work/sample_pack.py`）**：
    每块板必须同时给：板框/层数/铺铜层分配、线宽与过孔尺寸分布、**原生 DRC**、
    **独立几何复算的最紧间距**（不复用 EDA 引擎，交叉验证）、正面本体重叠、连接器结构
    （首板 J3/J4 均 L2；中间板 J1↔J2、J3↔J4 焊盘重合；末板 J1/J2 均 L1）、DFM 附加项。
    - **DFM 的 `clearance` 一栏不能采信**：抽样 12 条逐条复算，实际余量 35~190 mil，
      是它自己的焊盘/钻孔模型偏大（`limitations` 里也写了「120 个焊盘钻孔几何未知」）。
    - 样板 B06A_CONV2_b1 实测：DRC `{}`、最紧余量 **+0.28 mil**、正面重叠 0、连接器结构 OK。

177. **🚨🚨🚨 批处理「记录里是 0」不能当完成 —— 只有全批现场 DRC 逐板读才算数（2026-12-08 实测）**：
    电源收尾批处理跑了 42 块，汇总表按 `rec.json` 的 `left_pads` 报「残留 34 个、35 块清零」，
    但主控用 `work/pwr_audit.py` 逐板跑**原生 DRC**重算，`B06A_CONV2_b2` 实测
    **74 个电源脚未连**、`B05A_POOL1_b4` 7 个、`B05A_POOL1_b1` 6 个。
    - 根因：b2 在批处理里连续两次 `project open 失败`（13:49:01 / 13:49:31），
      `finish/B06A_CONV2_b2/` 是**空目录**、根本没有 `rec.json` ⇒ 汇总里它整个不出现，
      被误读成「不需要处理」。同理 `rec.json` 只有一轮 `pads` 而无 `counts` 的板
      （b1/b4）其实是**中途中断**，不是「已经做完了」。
    - **纪律**：
      1) 批处理汇总只能用来**找候选**，进度必须以「每板现场 DRC 的电源未连焊盘数」为准；
      2) 目录存在但 `rec.json` 缺失/缺 `counts` ⇒ 记为**未做**，不许当 0；
      3) 收尾判据固定为 `pwr_audit.json`：`Clearance Error == 0` 且
         `pwr_pads == 0`（`pwr_vias` 只登记不判，K174）。
    - 工具：`python work/pwr_audit.py`（持 EDA 单写锁，逐板 `pcb drc --json`，
      产物 `.work_route_20261205/pwr_audit.json`）；报告用 `work/pwr_report.py`。

178. **🚨🚨 `pcb drc` 返回空 ≠ 干净；`power_finish` 曾把「空 DRC」当成「全连通」记成功（2026-12-08）**：
    `B06A_CONV2_b2` 那一轮复验时 DRC 返回 None（窗口抖动），
    `power_pads(None, dump)` 得到空表 ⇒ 日志打「74 → 0、退出码干净」，
    实际一个脚都没通（随后独立审计读到 23 个，且 74→23 只是铺铜残存的功劳）。
    - 已修 `work/power_finish.py`：`drc_ok()` 要求 JSON 里必须有 `counts`/`violations`，
      否则重试 3 次并以 `rec['error']='复验 DRC 无效'` 结束，**不许当 0**；
      起始 DRC 同样校验；`save` 改成 `save_ok()`（必须回 `saved`，失败重试 3 次），
      因为窗口抖动时 save 会静默失败、下次 `project open` 一开就把改动丢了。
    - 同理：**任何「统计 → 判 0」的脚本，都必须先证明统计源有效**（K81/K109 同一族）。

179. **🚨🚨 `exact_clr.seg_bad` 的「走线↔过孔」少减了线宽一半 → 离线判合格、EDA 报 3.8~5.6mil（2026-12-08 修）**：
    ```python
    dist = seg_pt(...) - vd/2.0          # 错：只减了过孔半径
    dist = seg_pt(...) - vd/2.0 - w/2.0  # 对：线边到孔边
    ```
    b2 写进 118 条 BFS 折线后 DRC 报 **6 处 Track↔Via 3.8~5.6 mil**，模型全判合格。
    - 同类检查必须同时扣掉**两边的物理半径**：线↔线 `(w1+w2)/2`、线↔孔 `vd/2+w/2`、线↔焊盘 `seg_pad_dist` 里已扣 `w/2`（对）。
    - 教训：任何「间距模型」只要少扣一个半径，就会在 EDA 里成批冒出小间距；改动后必须用真实 `pcb drc` 复核。

180. **🚨🚨 电源「在铺铜里」≠「连到主体」：须按最大铜岛判，且铺铜会被信号线切碎（2026-12-08 定案）**：
    b2 的 L18 +VLED 被 **488 条**信号线切成 5 块；焊盘/过孔落在小碎片里，
    位置在「铺铜多边形内」，但 DRC 报 `X is disconnected`。
    - 判据：用 `poured-list` 取**每 (net,layer) 面积最大的那块环**，只有落在这块里才算连到主体
      （`power_finish.build_main/pour_ok`）。
    - 只认主体后，b2 的 13 个脚从「全部打孔失败」变成「BFS 绕行可解」，74 → **4**。
    - 焊盘打不了孔时按顺序退：焊盘内孔 → 直线逃逸 → **连同网已通焊盘**（padlink）→
      走平面层到铺铜（link）→ **BFS 绕行到合法孔位**（`escape_path`，+VLED 600mil / 通孔 900mil）。
    - 通孔焊盘的 link/绕行必须走在**该网自己的平面层**（GND L1/L15/L17、+5V L2/L16、+VLED L18），
      走在 L1 去够 +5V 平面是白写（b2 的 4 个 +5V 通孔脚就是这么浪费了两轮）。

181. **🚨 别把「整板重布」当成万能药：对已经排得很满的板，重布结果可能更差（2026-12-08）**：
    `B09A_FC2_b5`（63 器件 / 3395 条铜 / 12 个失败网）两种重布都试过：
    - **带 seed 只补 12 网 + rip 邻网**：pending 从 12 涨到 **24**（CLK 都被撕掉）。
    - **空板整板重布 7200s**：278 条边跑到 iter3 仍有 **62 条 pending**（≈40 网），远差于现状。
    - 判据：**重布结果必须先跟现状比「未布通网数」**，更差就丢弃，不许直接写入。
    - 结论：b5 是**局部拥塞的局部最优**，要清零只能动布局（挪 IC/连接器开通道），属用户裁决项。
    - 另外 b5 左侧 DIP 列的 +5V/GND 通孔脚：`x≈277` 处**任何 +5V 铺铜环都不覆盖**（主环 400mil 内也没有），
      这类脚光靠打孔/拉线无效，必须扩铺铜或改层分配。

182. **🚨🚨 EDA V4.1.126 下连接器的「文档清单」接口整体失效 —— 但官方 API 还能救（2026-12-08 20:40 实测）**：
    症状链：`pcb docs` 恒 `count 0`、`doc ls` 报
    `schematic.pages.list failed: Cannot read properties of undefined (reading 'map')`、
    `project.open` 一律 `Official openProject returned false`、
    `--doc <uuid>` 报 `no document named or with uuid`、`mutationContextAvailable:false`
    （`handler-boundary documentUuid unavailable`）。**工程和板子都没丢**，只是清单接口坏了，
    看起来像"工程空了/文档没了"，极易误判成数据事故（我一开始就误判了）。
    - **绕法（唯一可行）**：用官方 API 直接列/开文档，不走 CLI 的清单路径：
      ```js
      // 列本工程全部 PCB（切工程后是异步加载的，必须轮询到非空，实测等 5s 才从 0 变 88）
      const r = await eda.dmt_Pcb.getAllPcbsInfo();   // [{uuid,parentBoardName,...}]
      // 按 uuid 直接打开，之后普通 CLI 的 --doc 就能用了
      await eda.dmt_EditorControl.openDocument('<pcbUuid>');
      ```
      通过 `easyeda debug exec --window <W> --code "..."` 下发；打开成功后
      `context.documentUuid` 会被填上，`pcb list/drc --doc <uuid>` 恢复正常。
    - 工程列表同理：`eda.dmt_Project.getAllProjectsUuid(teamUuid)` —— **必须带 teamUuid**，
      不带参数返回 `[]`，会再次误判成"没登录"（实际 `sys_Environment.getUserInfo` 有用户）。
    - `eda.dmt_Pcb.getAllPcbsInfo()` 是**按工程**的：`B01~B13` 原始 88 个 PCB 都在 `74CNN-BRD`
      （`86c1d8c5…`）；`B04R/B05A/B06A…` 拆分组各自有独立工程 uuid（见 `split_projects.json`）；
      `B11A/B12A/B13A` 的"分组工程"打不开属正常——实体板就是 `B11-1/2`、`B12-1/2/3`、`B13_LUT_REF`。
    - `pcb drc --json` 有违规时 **rc=1 但 JSON 完全有效**（尾行 `native verdict failed (...)`）。
      判"DRC 有没有跑成"只能看 JSON 里有没有 `counts`/`violations`，不能看 rc（K81 补充）。
    - `counts {}` + `passed:true, total:0` 是**真的 0 违规**（B02_TIMING、B04R-1 实测如此）；
      空跑的判据是**连 `counts` 键都没有**。
    - 工具：`work/status_live.py`（工程→API 列板→openDocument→原生 DRC，只读，持单写锁）。


183. **🚨 部分板的焊盘宽度以 mm 记录、且 `width/height` 是「旋转后实测」（B12-1，2026-12-09）**：
     `pcb list --include-pads` 在 B12-1_HOSTIO 上给出 205 个 `shape=['ELLIPSE',1.6,63]` /
     `['OVAL',1.46,71.9]` / `['ELLIPSE',1.2,47.2]` —— `shape[1]` 是**宽度 mm**、`shape[2]` 是高度 mil。
     实测换算 `w = shape[1]*39.3701` 后与正常板同封装（OVAL 57.5×71.9）完全吻合。
     **不要把宽也拉成高**（那样 OVAL 每边胖 7 mil，离线 verify 对现场铜报 160 处假间距）。
     另外 `width/height` 是**旋转后实测**（verify_plan 口径），`shape` 是未旋转尺寸，
     所以 `rot%180==90` 时 `width/height` 要交换（U10009 全部 rot=90）。修在 `work/res_all.py:_fix_slivers`。
184. **负 Y 资料原点板（B12-1 等）必须归一化后再布线**：`pcb list` 的 y∈[-3228,0]，
     而路由器/校验器只认 0..3228。`outline.centerlineBBox.minY < -1` ⇒ 全部 y `+3228.3465`，
     写回时再 `-3228.3465`（`res_all._norm_y` / `do_apply`）。不归一化时 verify 的
     `via-edge clearance -2084` 是纯坐标假象。
185. **🚨 有铺铜的板 apply 后必须 rebuild 两轮，并把铺铜间距升到 10 mil（2026-12-09 实测）**：
     `plan-apply` 只写走线不重算铺铜；第一次 `pour-rebuild` 之后 teardrop 才生成，
     它与铺铜只有 0.207~0.232mm，被 EDA 的 `copperThickness1oz` 规则（0.254mm）判违规
     （B12-1 一次报 18 处 `Copper Region(Filled) to TearDrop`，其中 3 处 0mm）。
     正确顺序：`drc-rules-set --pour-clearance 10`（raise-only，只升不降）→ `pour-rebuild`
     → save/reload → DRC，必要时再 rebuild 一次。实测 18 → 6 → 0。
186. **`pcb rip-up` 只认 `--project`，不认 `--project-uuid`**（传后者报 `unknown flag`，rc=1）。
     `plan-apply` 相反：只认 `--project-uuid`（K106）。两套参数不能混用（`work/apply_nets.py` 已分）。
187. **`--rip-any`（`work/../router_neg18.py`，2026-12-09 新增）**：残网补布时允许撕**邻网**腾空间；
     被撕的邻网立即重布，重布失败则 emit 阶段**回退到种子几何**（`restored_from_seed`），
     绝不把已布通的网写成 failed。种子取**现场铜**（`res_all.seed_from_dump`），diff 只写变化网。
     实测 B12-1：3 个残网 62s 全布通，离线新增间距 0。
188. **🚨 固件/仿真两类"多驱动 X"都要在写测试台前先排查（2026-12-10，argmax_board 实战）**：
     ① **RTL 多驱动**：`rep_valid` / `tx_data` / `tx_start` 同时出现在主 FSM 和"回复序列器"
     两个 `always @(posedge clk)` 里 ⇒ 综合/仿真都解析成 X。而 `uart_tx` 里 `if (start)`
     拿到 X 当**假**，于是一个字节都不发，看起来像"板子死了"。判据：ModelSim
     `examine -radix dec` 对单比特 X 显示 `-1`，但同一信号不同时刻一次读 0 一次读 -1
     ⇒ 不是时序问题，是**多驱动**。修法：把相关逻辑**并进同一个 always 块**（单驱动），
     不要用 `rep_go`/握手去跨块传脉冲。
     ② **测试台全双工漏洞**：板子收完 CRC 字节会立刻回（此时该字节还在线上），
     TB 若 `send_byte()` 阻塞返回后再 `recv_byte()`，会从帧中间抓第一个下降沿，
     解出垃圾（本次收到 `0x2b`）。判据：板子内部探针显示 TX 波形完全正确、
     但 TB 收到的首字节不对 ⇒ 是 TB 的收发没并发。修法：`fork send_byte(crc); recv_byte(bb); join`。
     ③ **非阻塞赋值读旧值**：`sh <= {1'b1,data,1'b0}; tx <= sh[0];` 的 `sh[0]` 是**旧值**
     （0x3FF 的 bit0=1），起始位会变成 1。必须 `tx <= 1'b0;`。
     ④ **同拍写入再读**：`scan_n <= nlg;` 与 `if (scan+1 >= nlg)` 在同一块里，
     `nlg` 读到的是**旧值 0**，扫描立刻退出。必须用 `scan_n` 锁存后再比较。
     ⑤ **边沿检测漏拍**：`scan_done = scanning_d && !scanning` 只亮一拍，
     而 `rep_valid` 下一拍才置位 ⇒ 永远错过。改用**电平触发**（`if (rep_valid) rep_go<=1`）。
189. **Quartus 18.0 三个环境坑（2026-12-10 实测）**：
     - `C:\Users\<user>\quartus2.ini` 里 `LICENSE_FILE=C:ntelFPGA\x1\x38.0uartus\bin64icense.dat`
       是**反斜杠被转义吃掉**的坏路径，导致任何工程（哪怕 3 行 assign）都报
       `Error (292026): Specified license file does not exist`。Standard Edition 本来免 license，
       报这个纯属 ini 写坏。修法：改成 `C:\intelFPGA\18.0\quartus\bin64\license.dat`（先备份）。
     - **器件名必须去掉 `N` 后缀**：`EP4CE10F17C8N` 报 `Error (125095): Part name ... is invalid`，
       正确写法是 `EP4CE10F17C8`（`N` 只是无铅/RoHS 标识）。
     - **不要猜引脚**：F17C8 是 256-ball BGA，各家开发板引出球位不同，编造 `PIN_C4` 之类会报
       `Error (171016): Can't place node ... illegal location assignment`，看起来像"装不下"。
       实测去掉全部引脚约束后 fitter 成功：**1510/10320 LE = 15%，0 存储位，14 引脚**。
     - 默认无 SDC 时 Quartus 把时钟约束成 **1000 MHz**（1 ns），slack 必然 −10.8 ns 假失败。
       写 `create_clock -period 20.000` 后 setup slack **+3.986 ns**、hold **+0.453 ns**。
190. **🚨 ModelSim ASE 10.5b 的 GUI 需要 `modelsim_ase/bin/` 符号链接，安装包不自带（2026-12-11）**：
     现象：`modelsim.exe` 启动后立刻消失，或 `package require Tk` 报
     `couldn't load library ".../tk8.5/../../bin/tk85.dll": this library or a dependent
     library could not be found in library path`。
     - 根因：Tk 的 DLL 搜索路径是 `win32aloem/tk8.5/../../bin/`，解析为
       `modelsim_ase/bin/`，**而安装包里根本没有 `bin/` 目录**（`tk85.dll` / `tcl85.dll`
       都在 `win32aloem/` 下）。
     - 修法（一条命令，已执行）：
       `cmd //c "mklink /D bin win32aloem"`（在 `C:\intelFPGA\18.0\modelsim_ase\` 下）
     - 注意 `zlib1.dll` 不在包里，但 Tk 8.5 不强制依赖，不影响启动。
     - **判据**：修之前 `package require Tk` 报 "library not found"；修之后错误变成
       Tcl 层的窗口相关报错（说明 DLL 已加载，只是当前会话没有桌面窗口站）。
       真正的 GUI 只能在用户自己的交互式桌面上验证。
191. **🚨 `.mpf` 里 `vsim_options {-c}` 会让双击打开的项目强制批处理、不建窗口（2026-12-11）**：
     - 13 个 `.mpf` 原来全带 `-c`，双击后 Transcript 有输出但**没有波形窗口**。
     - 已全部改为 `vsim_options {}`。
     - 同时 `run.do` 末尾的 `quit -f` 会让 GUI 跑完立即关闭 ⇒ 新增 `gui.do`
       （同样的 vlib/vlog，`vsim` 不带 `-c`，`run -all` 后**不 quit**）。
     - `run_group.bat <group> gui` 已改为 `vsim -gui -do "do gui.do"`。
     - **批处理路径不受影响**：`run.do` 保持原样（`-c` + `quit -f`），
       `run_group.bat <group>` 仍走 `vsim -c -do "run -all; quit -f"`。
192. **🚨 ModelSim `add wave` 报 `No objects found matching '/tb/RESULT3'` ⇒ vopt 裁掉了信号（2026-12-11）**：
     `RESULT0..3` 只连到 DUT 输出端口，TB 里除末尾一次采样外无其他引用，
     vopt 的静态分析判定为死代码并裁剪，仿真里存在但**波形数据库里没有对象**。
     - 修法：`vsim -voptargs="+acc" ...`（关闭优化，全部信号可见）
     - 判据：`vsim -c` 下 `examine /tb_numeric/RESULT3` 返回 `St0` 而不是报错。
       **不加 `+acc` 时 `find`/`examine` 都找不到，但仿真结果仍然正确**——
       所以「结果对」不能证明「信号可观测」。
193. **`vlib work` 在 `run_v0/` 下建出来的库是空的，因为 `modelsim.ini` 把 work 映射到了别处**：
     `run_v0\modelsim.ini` 里有 `work = .../projects/joint/work2020`，
     所以 `vlib work` 实际重定向到 `work2020`（31 MB 的统一编译库）。
     - **不要删这个 ini**，也不要以为建库失败。多个运行目录共享一个编译库是刻意的。
     - 判据：`ls run_v0/work` 只有 `_info` 是正常的（它只是个跳板）。
194. **ModelSim do 文件不支持 `\` 续行，注释必须用 `#` 不能用 `;`**：
     - `vlog ... \` + 换行 → 命令被截断，只编译第一个文件。
       必须每个文件一条 `vlog`。
     - `;` 开头是 ModelSim 老式注释，Tcl 解析器报
       `invalid command name "====..."`。新脚本一律用 `#`。
     - `add wave` 也不要跨行续，多个信号写在同一行参数里。
195. **`init/*.hex` 是相对 CWD 打开的，必须在 `run_v0/` 下启动仿真**：
     `projects/joint/init` 不存在，只有 `run_v0/init`。
     在 `projects/joint` 下跑会得到 `Failed to open readmem file "init/supervisor_lo.hex"`，
     所有 ROM 全 0，整板输出 X。

196. **🚨🚨🚨 新网表（2026-12-11）与仿真基线不是同一版：B06 少 24 颗逻辑 IC、B05A-4 少 2 个连接器（2026-12-11 实测）**
    用户 12-11 重新导出的 73 板网表（`.work_route_20261205/bridge/netlists_fresh_20261211/`，
     5298 器件 / 10349 网段，sha256 全对）与 12-06 版逐板比对结果：
     - **72 块板器件数、网数完全一致**（字节差异只是 MPN 段/格式）
     - **唯一实质差异：`B05A_POOL1_b4` 134 器件/171 网 → 132/166**，`J1`、`J2` 消失，
       连带 5 个只挂在 J2 上的网消失（`ADC1`/`WBC1`/`POOL1_IN_ADDR8/9/11`），
       另有 25 个网在 b4 上变成**单脚**（原来第二个脚在 J2 上）
     - 同组其它末板（B07A-4、B08A-12、B09A-12、B10A-4）**都保留 J1+J2**，
       只有 B05A-4 是 0 个连接器 ⇒ **B05→B06 接缝在 B05 侧没有连接器**
     - 反过来 `B05A_POOL1_b1` 多一个 `J20401`，而 B06A-1/B07A-1/B08A-1 都没有

     **为什么仿真仍然 PASS**：Protel2 网表是**按网名全局连通**的，
     `POOL1_OUT_ADDR1` 这类网全局 10 脚跨 5 块板，逻辑连通不依赖接缝焊盘。
     所以**接缝缺连接器不会让 16 向量仿真失败**，但**叠板时物理接不上**。
     - **判据**：接缝审计必须看「连接器是否存在 + 焊盘级配对」，不能只看网名集合。
     - 处置建议（需用户裁决）：B05A-4 补回 J1/J2，或确认这块板改用其它接缝方式。

197. **🚨🚨 B06 的 24 颗逻辑 IC 从 2026-12-06 起就没出现在任何正式导出里，仿真靠补丁才成立**
     缺失清单（`merged_72.json` 有、12-06 和 12-11 两版导出都没有）：
     `U8001`(SN74HC161N)、`U8002`(SN74HC688N)、`U8026/8029/8031–8034/8038/8039/8041–8044/8046–8051`(20× CD74HC283E)、
     `U8125/8126/8129/8130`(4× SN74HC157N)，分布 b8=10 / b9=5 / b10=9。
     - **症状**：不补的话 `C2OUT=0 / P2OUT=0 / FC1OUT=0 / FC2LOG=0`，
       `Write-cycle owner: C2=8170 FC=0`（C2 抢走所有写周期），`FC1 MACs=0`，
       判决恒为 0。**看起来像新网表坏了，其实是导出丢件。**
     - **补法**：`Simulation4/work/patch_b06_gap.py`，权威来源
       `tools/split_rebuild_20261126/.work/auth/B06R_CONV2_model.json`（772 器件）。
       该脚本已支持 `CNN74_MERGED_TARGET` 环境变量，可对任意 merged 文件打补丁
       （本次 +61 器件：24 逻辑 IC + 37 个 b8 的 LED/驱动件）。
     - **纪律**：任何新导出的 B06 网表，**先查 b8/b9/b10 的 U 器件数**
       （应为 22/18/22，导出实际给 12/13/13），不够就必须先跑补丁再生成 DUT。

198. **仿真基线固化为 `Simulation4/work/merged_fresh20261211_final.json`**
     - 由 12-11 新网表 + 排除 B13 + B06 补丁生成，72 板 / 5255 器件 / 7421 网 / 32061 脚
     - DUT `Simulation4/rtl_eda/cnn74_top_eda.v` 902 实例，编译进
       `Simulation5/projects/joint/work2020`（默认库）与 `work2020_fresh`
     - **16 向量 16/16 PASS，逐层非零计数与旧基线完全相同**
       （C1OUT 2668 / P1OUT 786 / C2OUT 945 / P2OUT 328 / FC1OUT 20 / FC2LOG 32）
     - 连通性等价证明 PASS：10627 脚 / 3782 网，split 0、merge 0、遗漏 0
     - 报告：`Simulation5/reports/FRESH_NETLIST_VERIFY_20261211.json`

199. **🚨🚨🚨 B06 那 24 颗 IC 是真实缺失，不是被优化掉（2026-12-11 PCB 实测裁决）**
     用户提供 PCB 侧权威数据（`.work_route_20261205/dumps_now/B06A_CONV2_b*.json`，
     pad.net 分组），据此逐项裁决：
     - **器件数**：PCB 上 B06 共 **137** 颗 U，旧仿真基线 **161** 颗，差 **24**。
       CD74HC283E：PCB 34 / 基线 52（**−18**）；SN74HC157N：31 / 35（−4）；
       SN74HC161N：8 / 9（−1）；SN74HC688N：6 / 7（−1）。
     - **网证据**：这 24 颗用到的 **136** 条信号网里，**97 条在 PCB 上零焊盘**；
       剩下 39 条全是共享控制网（`C2_ADD_SEL0/1`、`C2_OC_EN`、`C2_OC_PE_N`、
       `C2_CNT_RESET_N` 等），PCB 上由 **别的器件**（U8124/U8127/U8128/U8131、
       U8018/U8020、U8136、U8145）驱动，**这 24 颗的焊盘数为 0**。
     - **无输出负载**：这 24 颗的任何一个输出都没有驱动到非自身焊盘。
     - **功能后果（决定性）**：
       | 地址总线 | PCB 实际 | 旧基线 |
       |---|---|---|
       | `C2_IN_ADDR`  | 仅 bit 0..3（U8030+U8124） | 0..12 |
       | `C2_W_ADDR`   | 仅 bit 0..3（U8040+U8124） | 0..10 |
       | `C2_OUT_ADDR` | 仅 bit 0..3（U8128）      | 0..10（靠 U8129/U8130） |
       ⇒ C2 只能寻址 **16** 个位置（应为 2048），**conv2 结果写不出来**。
       PCB 侧 B06 只有 10 颗 AT27C512R EPROM，**没有 C2 输出用的 SRAM**。
     - **仿真对照**：用 PCB 权威网表生成 DUT（878 实例）跑向量 0 →
       `C2OUT=0 / P2OUT=0 / FC1OUT=0 / FC2LOG=0`，`argmax_hw=0`，**FAIL**。
       打补丁注入那 24 颗（902 实例）才 16/16 PASS —— **PASS 是补丁造成的假象**。
     - **结论**：这是**硬件缺口**，不是导出错误、不是优化。B06 b8/b9/b10 需要补
       C2 地址生成逻辑（U8001/U8002/U8031–U8051/U8125/U8126/U8129/U8130）。
       在返修之前，B06 出不了 conv2 输出，整条流水线无法分类。
     - 报告：`Simulation5/reports/B06_24IC_VERDICT_20261211.json`

200. **B05A_POOL1_b4 用 PCB 导出的网表，不用 12-11 原理图导出（用户 2026-12-11 指示）**
     - 12-11 原理图页丢了 J1/J2（132 器件/166 网），PCB 上是完整的
       （**134 器件 / 171 网 / 496 脚**），与 12-06 版逐脚完全一致。
     - 权威文件：`.work_route_20261205/bridge/netlists_pcb_20261211/B05A_POOL1_b4_fromPCB.enet`
     - 合成后的全批目录：`.work_route_20261205/bridge/netlists_final_20261211/`
       （73 板，其余 72 块沿用 12-11 导出，只替换 b4）
     - **`parse_protel2` 已修**：PCB 导出把器件记录写成**双 `[` 包裹**
       （`[\n[\nDESIGNATOR ...`），旧解析器把内层 `[` 当成新记录起点，
       导致 `U5028` 被静默丢弃（网段正常、只丢器件元数据）。
       修法：吸收连续的开 `[`，按配对数闭合。
       判据：`parse_protel2(fromPCB)` 必须给出 **134 comps / 171 nets**。

201. **B06 缺失 24 颗 IC 的影响范围与修复方案（2026-12-11 定稿）**
     **受影响板：仅 B06 的 b8 / b9 / b10 三块。b1~b7 完好**
     （器件数 10/16/14/11/17/14/17 与基线逐板相等）。
     | 板 | PCB U | 应有 U | 缺 | 缺的型号 |
     |---|---:|---:|---:|---|
     | B06A_CONV2_b8  | 12 | 22 | **10** | 283×8, 161×1, 688×1 |
     | B06A_CONV2_b9  | 13 | 18 | **5**  | 283×2, 157×3 |
     | B06A_CONV2_b10 | 13 | 22 | **9**  | 283×8, 157×1 |
     - **原理图导出里也没有这 24 颗** ⇒ 不是 PCB 摆放遗漏，是**设计源头就缺**，
       修复必须从原理图改起。
     - **功能缺口**（PCB 实测地址位宽）：
       `C2_IN_ADDR` 仅 bit0..3（应 0..12）、`C2_W_ADDR` 仅 bit0..3（应 0..10）、
       `C2_OUT_ADDR` 仅 bit0..3（应 0..10）⇒ C2 只能寻址 **16** 个位置（应 2048），
       conv2 结果永远写不出去。b10 上有 10 条断头网
       （`C2_IC9_C0`/`C2_OC24_8`/`C2_OC24_C1`/`C2_OC9_0`/`C2_T1_4..7`/`C2_T1_C1`/`C2_W1_C0`）。
     - **面积可行性**（按 50mil 栅格，含已布铜）：
       | 板 | 最大连续空闲矩形 | 需装 | 判定 |
       |---|---|---|---|
       | b8  | 3900×650 mil（y≥2100 完全干净，0 条铜） | 10×DIP-16 | **容易** |
       | b9  | 1700×400 mil（y≥2200 已有 180 条铜 + 右侧 LED 列） | 5×DIP-16 | 中等 |
       | b10 | 200×3200 mil（y≥2200 已有 136 条铜） | 9×DIP-16 | **困难，需改布局** |
     - **推荐顺序**：先改 **b8**（顶部全空）验证 C2 地址高位恢复，再改 b9、b10。
     - 补件清单（含每脚网名）：`Simulation5/reports/B06_ADD_LIST_20261211.json`
       方案对比：`Simulation5/reports/B06_AFFECTED_BOARDS_AND_FIX_20261211.json`

202. **B06 修复后网表的两向量验证通过（2026-12-11）**
     修复方式：`patch_b06_gap.py` 把 24 颗 IC 注入 `merged_final20261211_noB13.json`
     （+61 器件 = 24 逻辑 IC + 37 个 b8 的 LED/驱动件），B06 变成 b8=22 / b9=18 / b10=22。
     DUT 902 实例，**24 颗全部在 DUT 里**（逐个 ref 核对）。
     ```
     v0: argmax_hw=3 (RESULT=0011)   C2OUT=945 P2OUT=328 FC1OUT=20 FC2LOG=32  PASS
     v1: argmax_hw=1 (RESULT=0001)   C2OUT=595 P2OUT=221 FC1OUT=20 FC2LOG=32  PASS
         logits_match=yes  <- 有黄金参考，10 个 logit 逐位相同
     NUMERIC RESULT: 2/2 vectors pass, 0 total errors
     ```
     - 写周期分配恢复正常：`C1=4608 C2=1600 FC=72 POOL=1552`（缺件时是 `C2=8170 FC=0`）
     - FC1 MACs 12800（缺件时 0）
     - 连通性等价证明 **PASS**：10848 脚 / 3860 网，split 0、merge 0、遗漏 0
     - 报告：`Simulation5/reports/B06_REPAIR_VERIFY_2VEC_20261211.json`

203. **`verify_netlist_equivalence.py` 新增 `CNN74_AUTH` 与两级 scope 前缀处理**
     - DUT 若是从「补过 B06 缺口」的 merged 模型生成，权威侧必须用**同一个 merged 模型**
       （`.enet` 导出里没有那 24 颗，拿它比会把注入脚全判成"不在权威网表里"）。
       用法：`CNN74_AUTH=<merged.json> python verify_netlist_equivalence.py`
     - merged 模型的网名有两级前缀（`G::B06R-8::UNCONNECTED-(U8001-TC-PAD15)`），
     `strip_scope()` 必须**循环剥到底**，只剥一层会让 19 个 UNCONNECTED 脚被误判成"丢脚"。
     - 判据：PASS 时 `unexplained_pins == 0` 且 `splits == merges == 0`。

204. **物理保真度监测器 `Simulation5/projects/joint/bus_monitor.v`（2026-12-11）**
     用户要求"尽可能完整恢复真实的物理连接状态和控制逻辑"。在**不改 DUT**（保持网表纯净）
     的前提下，从 TB 侧挂一个监测模块，用层次引用观察关键总线：
     - **检查项**：`DATA0..7` 竞争（20 个三态驱动器共享）、`MEM_D0..7` 竞争（21 个 RAM/ROM 共享）、
       有使能但总线全 Z（浮空）、`RESULT3..0` 出现 X/Z、上电与复位后的总线状态
     - **判据必须区分两种失效**：全 Z + 使能有效 = **浮空**；出现 X = **两个驱动器对抗**。
       把两者混成一个判据会误报（第一版就犯了这个错，把 270 次收尾空闲报成竞争）
     - **必须用 [START, DONE] 活跃窗口门控**：判决完成后 TB 把 `LOAD_nOE` 留在无效态、
       没人驱动 DATA，那里的全 Z 是**台架空闲**，不是板子缺陷。
       实测未门控时 270 次误报全部落在最后 6.375 µs，间距正好 1 个 8 MHz 周期（125 ns）
     - **实测结果（2 向量，11,843,058 周期）**：竞争 0、浮空 0、RESULT 上 X/Z 0 → **CLEAN**
     - **上电状态**：t=3µs 探测 `RESULT3..0=0000 BUSY=0 DONE=0 ERROR=0 RESET_N=1`，
       全部通过真实 `RESET_N` 链建立确定初态，判决路径无 X
     - **共享总线清单**：655 条网有 ≥2 个三态驱动器，最密的是 `DATA0..7`（20）、
       `MEM_D0..7`（21）——这些正是实物上使能重叠就会短路的位置
     - **时钟树**：单一 8 MHz 源 `B12-1_HOSTIO|X10001`，经网表扇出到 **298 脚 / 60 块板**
     - 编译方式：`vlog +define+BUS_MONITOR bus_monitor.v tb_numeric_current.v`
       （TB 里用 `ifdef BUS_MONITOR` 保护，不定义时原流程不受影响）
     - 报告：`Simulation5/reports/PHYSICAL_FIDELITY_20261211.json`

205. **本模型有意不建模的部分（用户 2026-12-11 确认）**
     用户明确"零延迟，我们只需要验证网表连接正确"，所以以下**故意不加**：
     门延时、驱动强度/扇出电容、上升下降时间、模拟阈值与噪声容限、电源跌落、PCB 寄生。
     - 这些只影响信号完整性问题，不影响"逻辑是否连通、算得对不对"
     - 判据：要证明的是**电气同构 + 功能正确**，不是时序余量
     - 若将来要做时序分析，必须另建带 SDF 反标的版本，**不要**往当前行为模型里塞延时
       （会破坏 16 向量回归的可比性）

206. **🚨 `wave_demo.bat` 暂存权重时会把 stock 的 `logit_0.hex` 一起拷进去，
     导致自己的图片被判 FAIL（2026-12-11 修）**
     `wave_demo.bat` 的 xcopy 循环把 `weights\x28s\vectors\*.hex` 全部拷进
     `.work_image\vectors\`，**只排除 `img_0.hex`**，于是 `logit_0.hex` / `exp_*_0.hex`
     也跟着进来 —— 那是 **stock MNIST 向量 0（数字 0）的黄金答案**。
     而 `img_0.hex` 是用户暂存的任意图片。
     - 症状：硬件其实算对了，测试台却报
       `FAIL: vector 0 B10 hardware argmax 3 != expected 0`
       （`have_ref=1`，拿数字 3 的输出比数字 0 的参考）
     - `run_image.py` 的 `stage()` 早就删这 6 个文件，**`wave_demo.bat` 漏了这一步**
     - 修法：暂存后显式删除 `logit_0.hex exp_c1_0.hex exp_p1_0.hex exp_c2_0.hex
       exp_p2_0.hex exp_fc1_0.hex`
     - 判据：自定义图片的日志必须是 `logits_match=n/a`；出现 `logits_match=yes/NO`
       说明黄金参考没删干净
     - 教训：**两个入口（Python 脚本 / bat）暂存同一批数据时必须共用同一份清理逻辑**，
       否则「脚本能跑、双击报错」这种分裂现象会被误判成硬件问题

207. **🚨 图片极性默认改为「白底黑字」，且必须能一眼看出喂进网络的是什么（2026-12-11）**
     用户用自己的手写「2」（`Simulation5/projects/joint/img/sim.png`，28×28 白底黑字）
     跑识别，输出 **8**。复现确认根因是**极性反了**：
     - `sim.png` 四角 = 255（白底）、笔画 = 0。而网络约定 **0=背景 / 255=墨迹**。
     - 旧默认 `invert=False` ⇒ 整张白背景被当成墨迹（**732/784 像素"有墨"**），
       网络看到的是个白方块 ⇒ 输出 8。
     - 加 `--invert` 后输出 **2**，正确。
     - **新默认 `invert=True`（白底黑字）**，因为照片/扫描/画图工具都长这样；
       黑底白字的训练集风格样本用 `--no-invert`，不确定用 `--auto-invert`
       （按图像 2px 边框的中位数判，>127 视为白纸）。
     - **判据**：正常手写图的 ink 像素应占 3%~30%（本次 52/784 = 6.6%）；
       若接近 100%，就是极性反了。脚本已内置这条告警，全 0 时直接拒绝跑仿真。
     - 新增 `Simulation5/host/render_input.py`：把 784 个字节画成 28×28 网格，
       **每个格子填该像素灰度并印上 0-255 数值**，`--compare` 还能把原图放左边。
       `run_image.py` 默认生成这张图（`--no-preview` 关闭），
       解决"ASCII 图太抽象、看不出到底喂了什么"的问题。
     - **纪律**：凡是"识别结果不对"的反馈，先看这张 28×28 网格图 + ink 比例，
       确认输入正确再怀疑网络。极性错误会伪装成"模型不准"。

208. **`run_image.py` 默认 headless，看不到 ModelSim 是正常的；要波形加 `--gui`（2026-12-11）**
     用户反馈"python 脚本不会在 ModelSim 里产生任何变化，但结果是对的"——
     因为 `run()` 用的是 `vsim -c`（纯命令行，无窗口），结果只写进 `sim_image.log`。
     - 新增 `--gui`：改用 `vsim -gui -do "do <wave_demo.do>"`，窗口打开、波形加好、
       跑完停在判决窗口。默认仍是 headless（快、可批处理）。
     - **🚨 GUI 模式下外层 vsim 绝对不能同时传 `tb_numeric` / `-voptargs`**：
       `wave_demo.do` 内部自己会 `vsim -voptargs="+acc" -work work tb_numeric`，
       外层再传一遍 ⇒ 设计被加载两次 ⇒ **SIGSEGV（sig 11）栈回溯崩溃**。
       正确写法：`vsim -gui -do "do <path>.do"`，仅此而已。
     - `wave_demo.do` 的 wbase 改为读环境变量 `WBASE`（`run_image.py` 会设成
       当前暂存目录），这样 GUI 加载的一定是**待测的那张图**，而不是写死的旧路径。
     - GUI 模式不写 `sim_image.log`（transcript 在 ModelSim 窗口里），
       `report()` 必须先 `os.path.exists()` 再打开，否则 FileNotFoundError。
     - **判据**：GUI 跑完 `run_v0/transcript` 应有
       `vector 0: argmax_sw=… argmax_hw=…` 与 `VERDICT: CLEAN`；
       出现 `Signal caught: signo [11]` 就是上面的双重加载。

209. **`make_input.py` 的 ASCII 预览已删除，改用 `render_input.py` 的灰度网格（2026-12-11）**
     ASCII 字符画"很抽象"（用户原话），且恰好掩盖最要紧的错误（极性反了、笔画被裁掉）。
     - `ascii_art()` 整函数删除，`show()` 只保留一行数值摘要
       （`nonzero / min / max / mean`）。
     - 看转换结果一律用 `render_input.py`：28×28 网格、每格印 0-255 数值、
       `--compare` 可把原图并排。`run_image.py` 默认生成（`--no-preview` 关闭）。
     - **`run_image.bat` 已重写成 `run_image.py` 的薄包装**：旧版自己实现了一遍
       暂存逻辑，与 Python 版分叉——它一直把 stock 的 `logit_0.hex` 拷进暂存区
       （导致自定义图片拿错参考报 FAIL），还残留一条半截 `vsim` 命令，
       其 `^` 续行符把后面三行（注释 + `set WBASE`）吞成了参数。
       **纪律：同一件事只实现一次，bat 只做转发。**

210. **🚨 W27C512 烧录镜像：`lut_hi.bin` 曾长期是旧无符号版（2026-12-25 修复）**
     `gen_lut.py --signed` 原来只覆盖 `lut_lo.hex`/`lut_hi.hex`，**不更新 `.bin`**
     ⇒ 仓库里 `lut_hi.hex` 是有符号（d942fd1b…）而 `lut_hi.bin` 是无符号（c6e93852…）。
     仿真按 `.hex` 装载（`gen_current_dut.py` 的 `MEM_OVERRIDE` 写的是 `.bin` 名，
     但实际取同 stem 的 `.hex`），所以 16 向量仿真用的是有符号表；
     而编程器若直接烧 `lut_hi.bin` 会得到**旧 V1 无符号表**（HI 字节 32640/65536 项不同）。
     - 修：`gen_lut.py` 默认即有符号，`.bin` 与 `.hex` 一起写；`--unsigned` 只写
       `lut_*_unsigned.*`，**绝不覆盖 canonical**；旧无符号 `.bin` 已删，
       仅留 `lut_lo_unsigned.hex` / `lut_hi_unsigned.hex` 作参照。
     - 新增 `tools/verify_w27c512_burn.py`（197 项，只读可重复）：
       镜像存在/大小/`.bin==.hex`、LUT 全 65536 项有符号复算、5 个生成器临时沙箱
       重放逐字节一致、final+fresh 两套网表 54 片 ROM 位号→镜像分类一致、
       BOM 54 片集合一致、仿真 DUT 52 个 INIT 与 52 组引脚逐脚一致、
       `accept_joint.py` → `PASS=15 UNVERIFIED=1 FAIL=0`。
     - 清单：`docs/W27C512_BURN_LIST.md`、`BOM/W27C512_BURN_MANIFEST.csv`
       （54 行 = 系统 52 + B13 参考 2，含每片 MD5）。
     - 纪律：**烧录只认 canonical `.bin`/`.hex`，`*_unsigned.*` 永不烧**；
       改任何生成器后必须重跑 `python tools/verify_w27c512_burn.py`。
