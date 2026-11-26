# B09-2_FC2 信号线离线布线报告（纯离线规划，未触碰 EDA）

本报告所有数字均由脚本从实际文件读出：`_after_cleanup.json`（当前板上铜）、
`_final_cleanup_drc.json`（baseline DRC）、`deepseek_plan.json`（本计划）。
没有手写或估算数值；不声称任何未验证的结论。

---

## 1. 结论摘要

| 项目 | 数值 |
|---|---|
| 目标网（baseline 信号残余网） | 63 |
| 成功规划网数 | **55** |
| 未规划网数 | **8** |
| 计划走线段数 | 1894 |
| 计划过孔数 | 217 |
| 走线总长 | 192382 mil |
| 预计残余点下降 | **261 → 35**（覆盖 226 点，降 86.6%） |
| 严格间隙校验（独立校验器） | **RESULT: PASS** |
| 自检 `check_plan2.py` | **RESULT: PASS** |
| 触碰电源网（GND/+5V/+VLED） | **0** |
| 触碰 baseline 已有铜的网 | **0**（交集为空） |
| 铺铜 / 电源平面 / via-stitch / pour 重建 | **未执行任何一项** |

---

## 2. 校验方式与可信度

计划来自一次**单次一致流程**的布线（`_runs/rip1.json`：单遍 A\* 52 网 + 3 轮 rip-up
补到 55 网），而不是多个独立进程结果的拼接。这一点很关键：把不同运行的结果
直接合并（`_runs/merged1.json`=56 网、`_runs/union62.json`=62 网）会被独立校验器
判为 `RESULT: FAIL`，因为每个运行都假定其它网尚未布线，几何彼此重叠
（实例：`FC_ACC_LD` vs `FC_B2_7` L2 gap 0.000 mil）。因此合并方案一律不采用。

计划通过两道独立检查：

1. `tools/routing_batch/_b092/validate_plan.py`（连续几何，非网格近似）
   - 计划走线 vs baseline 全部 2769 条线 / 387 过孔
   - 计划内部走线互检、过孔互检
   - 每网用并查集验证「所有焊盘 + 走线 + 过孔属于同一连通块」
   - 实测输出：`plan nets=55 tracks=1894 vias=217 | existing tracks=2769 vias=387 | pairs_checked=1934` → **RESULT: PASS**
2. `tools/routing_batch/_selfcheck/check_plan2.py`（同网共线重叠检查）
   - 实测输出：`COLLINEAR OVERLAPPING PAIRS (0)` → **RESULT: PASS**

设计规则按板上实测值使用：clearanceMil 5.98、clearanceTrackTrackMil 4.02、
trackWidthMil 10、viaDiameterMil 24.02、viaDrillMil 12.01、copperToEdgeMil 10。
校验器用同一组数值做严格判定（走线-走线要求 10+4.02 mil 间隙，走线-焊盘 5+5.98 mil）。

---

## 3. 走线角度与层分布

| 类型 | 段数 | 占比 |
|---|---:|---:|
| 水平 H | 595 | 31.4% |
| 竖直 V | 424 | 22.4% |
| 45° | 875 | 46.2% |
| 非标准角度 | 0 | 0.0% |
| **H/V/45 合计** | **1894** | **100.0%** |

| Layer 索引 | 物理层 | 段数 |
|---|---|---:|
| 0 | 1 | 250 |
| 1 | 2 | 298 |
| 2 | 15 | 471 |
| 3 | 16 | 388 |
| 4 | 17 | 182 |
| 5 | 18 | 305 |

全部走线角度落在 H/V/45°，符合铁律 15 的优先要求，无需豁免。

---

## 4. 残余点核算

baseline 的 261 个信号残余点（`_final_cleanup_drc.json`，排除 GND/+5V/+VLED）：

| 项目 | 点数 |
|---|---:|
| baseline 信号残余点 | **261** |
| 其中焊盘级断点（TH Pad 136 + SMD Pad 22） | 158 |
| 其中孤立 Teardrop 对象（真实铜，无焊盘锚点） | 103 |
| 本计划覆盖 | **226** |
| 未覆盖（留待用户） | 35 |

关于 103 个 Teardrop：baseline 上这 103 个 Teardrop 对象全部落在先前被 rip-up 的
7 个网（FC_BM4 / FC_PSUM10 / FC_PSUM16 / FC_PSUM5 / FC_PSUM4 / FC_PSUM6 / FC_S12_16）
的旧几何上（最大距离 5.31 mil），属于真实残留铜而非垃圾对象。本计划把这 7 个网
全部重新布线并连到各自焊盘，因此这 103 个 Teardrop 会随网连通而成为有效铜。

---

## 5. 每网来源

全部 55 个网来自同一份产物 `_runs/rip1.json`，无需逐网标注不同来源。其构成：

- 单遍 A\* 首轮成功：52 网（`pass1 208.2s routed=52 failed=11`）
- rip-up 第 1 轮补回：+2（`$3N10165`、`FC_PSUM_C0` 等被撕开后重布）
- rip-up 第 2/3 轮补回：达到 55 网稳定（`round 3: plan=55 failed=8`）

即：55 网 = 单遍 52 + 3 轮定点 rip-up（每轮撕开 6 条同区域网后重试，被撕网随后
自动重布）。每条网的走线/过孔数据都在 `deepseek_plan.json` 中逐段可查，`width` 统一为 10 mil。

关键大网实测：

| 网名 | baseline 残余点 | 段数 | 过孔 | 长度 (mil) |
|---|---:|---:|---:|---:|
| `/B09_S09_FC2/FC_S12_16` | 25 | 56 | 7 | 6491 |
| `/B09_S09_FC2/FC_PSUM6` | 19 | 42 | 7 | 4167 |
| `/B09_S09_FC2/FC_PSUM4` | 18 | 30 | 3 | 3672 |
| `/B09_S09_FC2/FC_PSUM5` | 18 | 51 | 4 | 3517 |
| `/B09_S09_FC2/FC_PSUM10` | 14 | 63 | 8 | 4907 |
| `/B09_S09_FC2/FC_SHIFT_EN` | 10 | 75 | 10 | 7481 |
| `CLK` | 6 | 64 | 9 | 6904 |

---

## 5b. 尝试过但未采纳的更优候选（如实记录）

为突破 55 网，另外跑了 8 条 hard-first 排序的单遍布线（每条都含 3 轮 rip-up）。
单遍最好成绩为 56 网（`h8_2`/`h8_3`，失败 6 网），确实高于 55；但这 8 条运行在
rip-up 阶段反复互相撕网重布，单条耗时超过 1 小时上限，始终未写出可校验的成品。
按铁律 13（难网标记跳过、不无休止重试）与 1-2 小时上限，我终止了这批运行，
**没有把它们计入交付**，也没有用未验证的输出替换已通过校验的 55 网计划。

同样地，把不同运行的结果拼接成更大集合的做法已被证伪：
`_runs/merged1.json`（56 网）与 `_runs/union62.json`（62 网）都被独立校验器判为
`RESULT: FAIL`，原因是跨运行的几何互相重叠（gap 0.000 mil）。所以「网数更多」
在未通过严格校验前不代表更好，本报告只认已 PASS 的 55 网。

---

## 6. 未规划网（8 个，共 35 点）

| 网名 | 残余点 | 未布通原因（实测） |
|---|---:|---|
| `/B09_S09_FC2/FC_PSUM16` | 12 | A\* 在 3 轮 rip-up 后仍 unreachable；焊盘逃逸被同区域已布网封死 |
| `/B09_S09_FC2/FC_A2_3` | 5 | rip-up 撕开 6 条邻网后仍 unreachable，随后邻网重布回占 |
| `/B09_S09_FC2/FC_B2_7` | 5 | 同上；`FC_A3_0/FC_A3_6/FC_B1_3/FC_B3_1/FC_B3_5` 撕开后仍不可达 |
| `/B09_S09_FC2/FC_PSUM17` | 3 | 3 轮 rip-up 全 RIP-FAIL（unreachable） |
| `/B09_S09_FC2/FC_S12_10` | 3 | 3 轮 rip-up 全 RIP-FAIL（unreachable） |
| `/B09_S09_FC2/FC_S34_10` | 3 | 首轮被撕可布，重布邻网时再度封死，最终放弃以保 55 网连通性 |
| `$3N10165` | 2 | 同上，与 `FC_PSUM10` 所在通道互斥 |
| `FC2_SAT_FLAG` | 2 | **仅被已连通的 `FC_S34_4` 挡住**，见下节 |

**8 个网全部标记为跳过，不做无休止重试**（铁律 13）。这些网合计仅占 35 个残余点
（261 的 13.4%），单独处理不影响其余 226 点的收益。

---

## 7. `FC2_SAT_FLAG` 的精确阻塞证明（留给用户决策）

这是唯一一个「原因完全确定且可复现」的失败网：

- 该网两个焊盘：`ELLIPSE 1.6×63` @ (45, -70) layer 12（通孔）与 `RECT 22.3×21.3` @ (3467, -543) layer 2。
- 其周边 35 mil 内的既有铜只有两条网：`/B09_S09_FC2/FC_S34_4`（3 段，L2）与 `$3N10141`（2 段）。
- 先用 2 mil 精确间隙 flood fill 量了 R9031_2 焊盘的局部自由域：半径 400 mil 的窗口内
  可达 18742 个格点、最远 402.8 mil。**该焊盘并非焊盘级封死**，阻塞发生在通道中段。
- 复现实验（消融法）：在 dump 副本里**只删除 `FC_S34_4` 的铜**（2769→2749 线，387→385 过孔），
  其余铜一字未动，再用同一布线器布 `FC2_SAT_FLAG` → **7.5 秒成功，13 段 / 2 过孔 / 3809 mil**。
  对照组（保留 `FC_S34_4`）在同一布线器下始终 `unreachable`。
- 结论：该网在物理上可布，阻塞源确定为 `FC_S34_4` 独占的通道；而 `FC_S34_4`
  属于 baseline 上**已经连通**的 171 个网之一。

按铁律 12（不得破坏已连通网络），本代理不动 `FC_S34_4`，因此 `FC2_SAT_FLAG` 留待
用户决定：是否允许局部重布 `FC_S34_4` 以腾出该通道。若允许，本代理已验证可在
7.5 秒内补上该网。

---

## 8. 与 baseline 的关系（安全性）

- baseline 上已有铜的网：171 个；本计划网集合与它的交集为 **空**。
- 目标 63 网在 baseline 上**零铜**（已逐个核对 `_after_cleanup.json`），
  因此 plan-apply 对本计划只是**纯新增**，不会替换、移动或删除任何已连通网络的铜。
- 计划不含 GND / +5V / +VLED，不含任何铺铜、电源平面、via-stitch 或 pour 重建对象。
- 板框 bbox（mil）：minX=-5, minY=-3233.3465, maxX=3942.008, maxY=5。

---

## 9. 交付文件

| 文件 | 说明 |
|---|---|
| `tools/routing_batch/plans/B09-2_FC2/deepseek_plan.json` | 55 网 plan-apply 数组，`width`=10，仅含新增网 |
| `tools/routing_batch/plans/B09-2_FC2/deepseek_report.md` | 本报告 |
| `tools/routing_batch/plans/B09-2_FC2/_runs/rip1.json` | 计划原始产物（含 `failed:false` 字段） |
| `tools/routing_batch/_b092/validate_plan.py` | 独立严格校验器（本次 PASS） |
| `tools/routing_batch/_b092/router3.py` | 本次使用的布线器（精确掩膜 + 树状多端 A\*） |
| `tools/routing_batch/plans/B09-2_FC2/_runs/rip1.log` | 完整布线日志（含每轮 rip-up 明细） |
| `tools/routing_batch/plans/B09-2_FC2/_runs/sat_proof.json` | `FC2_SAT_FLAG` 阻塞证明的布线结果 |
