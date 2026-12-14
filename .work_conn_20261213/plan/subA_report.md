# subA_v41 离线布线报告（26 连接器跨组自由重排版）

> 全程离线：未调用任何 EDA / easyeda CLI / autoroute。
> 本次交付**已采用用户新授权的跨组自由重排**：连接器物理顺序与输入布局不同，因此主交付计划必须配 `subA_pads_layout.json` 复核。

## 0. 交付物 ↔ 布局 对应关系（复核必读）

| 文件 | 内容 | 必须配对的布局 | 复核命令 |
|---|---|---|---|
| **`subA_v41_plan.json`** | **主交付**：312/312 布通，坐标对应重排后布局 | **`subA_pads_layout.json`** | `python .work_subA_v41/check21_new.py .work_conn_20261213/plan/subA_v41_plan.json` |
| `subA_pads_layout.json` | 重排后的焊盘布局（格式与 `pads_new_layout.json` 完全相同） | — | — |
| `subA_v41_plan_oldlayout.json` | 旧布局版计划（回退用，312/312） | `pads_new_layout.json`（原文件） | `python .work_conn_20261213/plan/check21.py .work_conn_20261213/plan/subA_v41_plan_oldlayout.json` |

⚠️ **重要**：原 `check21.py` 硬编码读取 `.work_conn_20261213/plan/pads_new_layout.json`（旧布局）。拿它去校验主交付计划会误报 853 处 track-pad（焊盘已按新顺序搬家），这是**预期现象、不是真实违规**。
`check21_new.py` 是我在**自己目录**里对原脚本的逐字复制、仅把焊盘路径换成 `subA_pads_layout.json`（未改动任何原始验证脚本）；等价做法：在任意目录建 `.work_conn_20261213/plan/pads_new_layout.json` → 指向重排布局，从该目录运行原 `check21.py`。

## 1. 结论

| 项 | 结果 |
|---|---|
| 布通信号网 | **312 / 312（100%）**，达标线 297 |
| 失败网名单 | **无**（GND / +5V / +VLED 三个电源网按约定 `failed=true` 空条目） |
| `check21_new`（对新布局） | `errs: {} total: 0`，bad nets 0 |
| `angle_check` | `segs: 4260 non-HV45: 0 90deg joints: 0` |
| 自研独立复核 | 312/312；A 焊盘未达 0、B 图不连通 0、C 网格/角度/线宽违规 0 |
| 总线段 / 总过孔 | **4260 / 91**（旧布局版 7167 / 592） |
| 六层段数分布 | **L0 1121 / L1 698 / L2 663 / L3 653 / L4 587 / L5 538**（六层全用） |
| 走线总长 | **631,791 mil ≈ 16.05 m**（旧布局版 ≈ 30.5 m） |
| 板边 | 铜 x∈[175, 12037.5]、y∈[-3275, -675]，最小边距 172 mil（远超 12） |
| 耗时 | 全量重布 312 网 **29 s**；序优化约 6 min |

## 2. ① 新的连接器物理顺序（**从左到右**，26 个全列）

```
 1 J20411   2 J20407   3 J20408   4 J20409   5 J20410   6 J20401   7 J20402
 8 J20405   9 J20404  10 J20403  11 J20406  12 J20101  13 J21103  14 J20207
15 J20206  16 J21002  17 J21001  18 J21101  19 J20001  20 J21102  21 J20204
22 J20208  23 J20205  24 J20201  25 J20203  26 J20202
```

一行版（左→右）：`J20411 J20407 J20408 J20409 J20410 J20401 J20402 J20405 J20404 J20403 J20406 J20101 J21103 J20207 J20206 J21002 J21001 J21101 J20001 J21102 J20204 J20208 J20205 J20201 J20203 J20202`

旧序（左→右）作对比：`J20411 J20410 J20409 J20408 J20407 J20406 J20405 J20404 J20403 J20402 J20401 J20101 J21002 J21001 J20001 J21103 J21102 J21101 J20208 J20207 J20206 J20205 J20204 J20203 J20202 J20201`

## 3. ② 如何由该顺序得到计划里的端点坐标

`subA_pads_layout.json` 是 **对输入布局的逐块刚体平移**，规则如下：

1. **成块**：每个连接器 J 与其 2 个去耦电容（`C…`，全部为 GND/+5V/+VLED 电源网，不参与信号网）视为一个物理块（几何归属按电容相对连接器的 x 偏移 239.6 / 288.8 / 338 mil 判定，52 个电容全部无歧义归位，每连接器恰好 2 个）。
2. **槽位不变**：26 个 x 槽位保持原值 `150.0, 622.4, 1094.8, 1567.3, 2039.7, 2512.2, 2984.6, 3457.0, 3929.5, 4401.9, 4874.4, 5346.8, 5819.3, 6291.7, 6764.1, 7236.6, 7709.0, 8181.5, 8653.9, 9126.3, 9598.8, 10071.2, 10543.7, 11016.1, 11488.5, 11961.0`（节距 472.44 mil）；重排 = 把第 k 个连接器块整体平移到第 π(k) 个槽。
3. **刚体平移**：每块只改 x（`x_new = x_old + (槽位_新 − 槽位_旧)`），y 完全不变；块内相对几何零变化。校验结果：1768 个焊盘、20 个设计号组**零非刚体位移**、网名逐一相同、无跨块焊盘重叠、焊盘 x∈[150, 12299] 在板内。
4. **计划坐标的来源**：布线器的全部起点/终点/障碍都直接取自 `subA_pads_layout.json` 的焊盘坐标；输出坐标落在 12.5 mil 网格（全部为该网格整数倍，C 项 0 违规）。
5. **端点—焊盘对应**：`selfcheck` 的 A 项按新布局逐焊盘验证 —— 312 个网的**全部**焊盘都有线段端点（或过孔）落在其中心 **31.5 mil 以内，0 例外**；B 项验证每网铜+焊盘图连通，0 例外。

> 结论：主交付计划的每个坐标都能在 `subA_pads_layout.json` 里逐焊盘对上；不复用任何旧布局坐标。

## 4. ③ 与旧顺序对比（量化）

指标定义：`crossings` = Σ每网（最左序位 − 最右序位），与 `totalSpan` 同值；`maxSeam` = 单条接缝（相邻连接器之间通道）最多被多少网跨越，决定逃逸难度；`maxSpan` = 单网跨越的最大连接器个数。

| 序 | crossings / totalSpan | **maxSeam** | maxSpan |
|---|---:|---:|---:|
| 旧序（左→右原样） | 1315 | **82** | 22 |
| 主控参考序（只供对照） | 1073 | 72 | 20 |
| **本次采用序** | **1124（−14.5%）** | **69（−15.9%）** | 22 |

- 每条通道的切数曲线（旧）：`32,51,53,56,17,35,64,61,54,43,14,16,28,40,53,70,71,68,72,74,69,82,69,72,51`
- 采用序的切数曲线：`32,32,23,27,17,39,52,63,58,34,14,16,33,37,41,49,55,65,66,65,67,67,69,59,44`（峰值从"单点 82"摊平为 65~69 平台）
- **取舍依据**：主控明确「maxSeam 决定逃逸难度、要压低」。参考序 crossings 更低但其峰值 72、且单网跨度 20；采用序把峰值压到 69。两条序都做过 2-opt + 任意插入的**穷举抛光**，均已是局部最优（无法在不升 maxSeam 的前提下再降 crossings），属 Pareto 前沿上的两个点；按 maxSeam 优先选采用序。
- 重排的结构性收益（不受重布方式影响）：**网跨距总和 621,259 → 531,023 mil（−14.5%）**，即干线铜长的理论下限直接下降 14.5%；峰值接缝 82→69 意味着最挤通道的逃逸需求下降 15.9%。
- 实际计划规模对比（注意口径）：旧布局版计划是在 v28 既有铜（3086 段/258 孔）上补 131 网得到的，天然带绕行；新布局版是在**空板**上全量重布 312 网。因此段数/孔数下降同时包含"重排"和"干净重布"两个因素，不能全记在重排账上：

| 计划 | 线段 | 过孔 | 铜长 |
|---|---:|---:|---:|
| 旧布局版（备份） | 7167 | 592 | 30.5 m |
| **重排版（主交付）** | **4260** | **91** | **16.05 m** |

## 5. 算法与关键参数

- **布线器**：自研 6 层 12.5 mil 网格 A*；状态 `(cell, layer, dir)`，后继仅同向/±45°（禁 90°/135°/180°）；过孔为同格换层（6 层通孔，代价 90 mil 当量）；启发式八方向 octile。
- **精确间距模型（与 check21 同口径 + 整段保证）**：`infl(R)=sqrt(R²+78.125)`，保证整段（≤17.68 mil）而非仅节点满足半径 R。半径：异网焊盘 `pad_r+9`、异网走线 12、异网过孔 19、过孔可用域 `max(pad_r+16, 49.31)`/异网过孔 26、板边由网格边界保证。
- **多焊盘网**：Prim 式（最近的未连焊盘接到已连焊盘），失败换 `via_cost=40/160` 重试。本次 312 网**全部一次成功**（vc=90，最长单网 <2 s）。
- **顺序**：按网跨距降序（长网先布），312 网全量重布在**空板**上进行，每布完一网即把该网铜（走线 12、过孔 19/26）写入障碍图，因此后布网自动避让先布网。
- **批量校验**：每 25 网生成计划并用新布局跑一次全量 `check21_new` + `angle_check`，全部 `legal=True`；收尾再全量一次。

## 6. 验证原文（逐字）

### 6.1 `python .work_subA_v41/check21_new.py .work_conn_20261213/plan/subA_v41_plan.json`

```
.work_conn_20261213/plan/subA_v41_plan.json
errs: {} total: 0
bad nets: 0
```

### 6.2 `python .work_conn_20261213/plan/angle_check.py .work_conn_20261213/plan/subA_v41_plan.json`

```
segs: 4260 non-HV45: 0 90deg joints: 0
```

### 6.3 自研独立复核（`.work_subA_v41/selfcheck.py <plan> <layout>`）

```
plan entries 315 widths [6]
target nets missing from plan: 0 []
routed signal nets: 312/312
A pad-not-reached: 0 []
B graph-disconnected: 0 []
C geometry/grid violations: 0 []
vias total 91 segs total 4260
per-layer segs (routed only) [1121, 698, 663, 653, 587, 538]
SELFCHECK OK
```

### 6.4 全板最小间距（`.work_subA_v41/margin.py <plan> <layout>`；数值=超出硬性下限的量，≥0 即合法）

```
hole-hole          min    4.141 mil
track-pad          min    6.371 mil
track-track        min   11.678 mil
track-via          min   12.000 mil
via-ownpad-hole    min   43.373 mil
via-pad            min    8.861 mil
via-via            min    7.951 mil
```

### 6.5 旧布局版计划（回退用）复验

```
$ python .work_conn_20261213/plan/check21.py .work_conn_20261213/plan/subA_v41_plan_oldlayout.json
.work_conn_20261213/plan/subA_v41_plan_oldlayout.json
errs: {} total: 0
bad nets: 0

$ python .work_conn_20261213/plan/angle_check.py .work_conn_20261213/plan/subA_v41_plan_oldlayout.json
segs: 7167 non-HV45: 0 90deg joints: 0
```

## 7. 统计明细（主交付）

- 每网平均 13.7 段 / 0.29 孔；单网最多 67 段、3 孔（CLK 13 焊盘）。
- 走线 bbox：x 175.0~12037.5 mil、y -3275.0~-675.0 mil —— 完全落在焊盘带内，未动用顶部 675 mil 空带与电容区（不需要）。
- 板边最小余量：走线 172 mil、过孔 ≥185 mil（要求 ≥12）。

## 8. 复现方式

```bash
cd <repo root>
# 1) 序优化（可选，结果已落盘 .work_subA_v41/order_final.json）
python .work_subA_v41/order_polish.py
# 2) 生成重排布局（结果已落盘 subA_pads_layout.json）
python .work_subA_v41/mk_layout.py .work_subA_v41/order_final.json
# 3) 在新布局上全量重布 312 网（结果已落盘 subA_v41_plan.json）
python .work_subA_v41/runner_new.py --batch 25 --order desc
# 4) 复核
python .work_subA_v41/check21_new.py .work_conn_20261213/plan/subA_v41_plan.json
python .work_conn_20261213/plan/angle_check.py .work_conn_20261213/plan/subA_v41_plan.json
python .work_subA_v41/selfcheck.py .work_conn_20261213/plan/subA_v41_plan.json .work_conn_20261213/plan/subA_pads_layout.json
python .work_subA_v41/margin.py   .work_conn_20261213/plan/subA_v41_plan.json .work_conn_20261213/plan/subA_pads_layout.json
```

脚本：`.work_subA_v41/order_opt.py|order_opt2.py|order_polish.py`（序搜索）、`mk_layout.py`（布局生成/刚体平移校验）、`astar.py`（布线核心）、`runner_new.py`（新布局全量重布）、`check21_new.py`（读新布局的 check21 副本）、`selfcheck.py`、`margin.py`。

## 9. 附录：旧布局版计划（备份，非主交付）

- 文件 `subA_v41_plan_oldlayout.json`：312/312、7167 段、592 孔、30.5 m、六层 [1514,1138,1101,1044,1166,1204]，`check21`（原脚本，读 `pads_new_layout.json`）total=0、角度 0/0。
- 其做法：以计划目录既有合法计划 `plan_final_v28.json` 的 181 网为底座（已独立复核），其余 131 网用同一套 A* 补齐。
- 保留原因：若主控复核链路仍强制按 `pads_new_layout.json` 计算，可直接回退到该计划，无需任何改动。
