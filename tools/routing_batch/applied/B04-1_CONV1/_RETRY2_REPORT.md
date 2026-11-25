# B04-1_CONV1 信号线布线 第 2 次尝试（RETRY2）报告

- 板名：**B04-1_CONV1**，板 uuid `57b3a17d097a9dc8`（EDA 文档名 PCB64）
- 工程：74CNN-BRD，工程 uuid `86c1d8c59be2462ebb49fab075a5c297`
- 工作目录：`D:\Document\tempPrj\74Series-CNN`
- EDA 窗口：起始 `cd23f777-1963-46f2-8ad5-d8cf8e446a2d`；**会话中连接器重连，窗口 UUID 变更为 `82798c43-57a2-405b-922c-949f14824c55`**（用 `doc ready` 校验：pcb 57b3a17d097a9dc8 可读、116 元件稳定，随后全部动作改用新窗口）
- EDA 4.1.105 / easyeda-agent v1.19.0
- 执行日期：2026-11-25
- **结论：部分成功**。信号未连接点 **26 → 2**（9 个目标网中 8 个完全布通，1 个网剩 2 个被既有铜箔围死的焊盘），**Clearance Error = 0**，固定对象零变动，已 save。剩余 `C1_ACC21` 的 `R31034.2`、`U7114.15` 按铁律 13 标记**留待用户处理**。

---

## 1. 上次失败根因与本次方法差异

上次失败：终版 DRC 报 3 项 `Board Outline to Track`（`copperThickness1oz`，实测 8.3 mil < 要求 11.8 mil），全部来自 `DATA7` 在 y=-13.35 / -18.35 处贴着板框上沿的长横线，已完整回滚。

本次根因定位：
1. 用 `pcb export-dsn` 拿到**真实板框中心线矩形**（不是 dump 的 AABB 近似）：`x 0 → 3937.01`，`y -3228.35 → 0`。dump 的 `outline.bbox` 是 `minX=-5, maxY=5`（比真实板框每边多 5 mil），所以按 bbox 规划会把线画到真实板边外 5 mil，再叠加半线宽就只剩 8.3 mil。
2. 基线所有既有铜箔到真实板边的最小间距是 **35.0 mil**（远大于 11.8 mil 要求），说明既有布线本身按真实板框约束，只有离线规划用了错的 AABB。

本次方法：
- **按真实板框矩形规划**：离线规划把可用区限制在 `x 30 → 3907`、`y -3198 → -30`（即真实板边内缩 30 mil，比 DRC 要求 11.8 mil 留 2.5 倍余量）。
- **分批小步应用 + 每批 save → reload → 原样 DRC**：共 6 批（DATA7 → DATA4/5/6 → QSTB/START/DATA3 → DATA1 → ACC21 部分 → ACC21 线宽/终点微调），每批 DRC 都确认 Clearance=0 才进入下一批。
- DATA7 与 DATA1 改用**更细的 6 mil 线宽 + 30 mil 板边内缩**重布，不再复用旧 plan 的 AABB 结果。
- 不使用 autoroute / route-short / GUI 自动布线，全部为显式坐标 plan-apply 与 `pcb track`。

## 2. 逐网结果

| # | 目标网 | 结果 | 走线数 | 过孔 | 应用批次 |
|---|---|---|---|---|---|
| 1 | C1_ACC21 | **部分（3/4 焊盘连通，DRC 仍报 2 点）** | 15 | 0 | 第 5/6 批 |
| 2 | C1_REQ_QSTB | 成功 | 39 | 3 | 第 3 批 |
| 3 | C1_REQ_START | 成功 | 37 | 1 | 第 3 批 |
| 4 | DATA1 | 成功（本次首次布通） | 43 | 2 | 第 4 批 |
| 5 | DATA3 | 成功 | 37 | 1 | 第 3 批 |
| 6 | DATA4 | 成功 | 13 | 1 | 第 2 批 |
| 7 | DATA5 | 成功 | 20 | 0 | 第 2 批 |
| 8 | DATA6 | 成功 | 12 | 0 | 第 2 批 |
| 9 | DATA7 | 成功（上次违规网，本次合规） | 14 | 1 | 第 1 批 |

合计新增 **230 条走线 / 9 个过孔**；走线角度 **H 96 / V 20 / 45° 114，其它角度 0**（100% H/V/45°）。

### DATA1 突破说明
旧 plan 直接放弃 DATA1（A* 报 unreachable）。本次诊断发现：`R4004.2`（层 2 贴片焊盘）被既有 `C1_OUT_DATA6` 铜箔以 2.8 mil 边缘间距贴住，单起点 A* 的 5 mil 网格无法从该焊盘起步。改用**多起点 A***（起点焊盘在 6 个铜层上全部可选起点）后成功布通 43 线 / 2 过孔，且 DRC 判定 4 个焊盘全部连通。

## 3. DRC 前后对比（原始 DRC，未加工）

| 项目 | 基线 | 最终 |
|---|---|---|
| 原始 DRC 文件 | `retry2/_baseline_drc.json` | `B04-1_CONV1_final_drc.json` |
| Connection Error 总数 | 199 | **175** |
| 其中电源网（GND/+5V/+VLED，用户负责） | 173 | 173 |
| 其中**信号网** | **26** | **2** |
| **Clearance Error** | **0** | **0** |
| 信号网细分 | C1_ACC21=4, C1_REQ_QSTB=4, C1_REQ_START=3, DATA1=4, DATA3=3, DATA4=2, DATA5=2, DATA6=2, DATA7=2 | **C1_ACC21=2**，其余全 0 |

最终 DRC 连续两次跑（`B04-1_CONV1_final_drc.json` 与 `retry2/_final_drc_confirm.json` 同口径 175/0）结果一致。

**独立几何复核（不依赖 DRC 引擎）**：用真实板框矩形对终版 dump 全部 2308 条走线 + 82 个过孔逐对象计算铜边到板边距离，最小值 **35.01 mil**（既有铜 `$3N9454`），**0 个对象低于 11.8 mil**。上次的板框违规模式已彻底消除。

## 4. 残留 2 点及原因（留待用户处理）

### 4.1 `R31034.2`（C1_ACC21，层 2 贴片焊盘）
被既有铜箔三面包围，且间距已小于工艺可布通道：
- 距 `C1_OUT_DATA6` 铜箔边缘 **2.8 mil**（同层，要求 6.03 mil）
- 距 `C1_ACC23` 铜箔边缘 **2.0 mil**
- 距 `$3N9569`（R31034.1 / Q21017.1 自身回路的另一网）边缘 18.0 mil

在 6.03 mil 清障要求下，该焊盘不存在合法出线通道。**必须由用户移动/改线既有相邻铜箔或调整该 R 器件才能连通**，AI 不应为此制造 Clearance 违规。

### 4.2 `U7114.15`（C1_ACC21，通孔焊盘，Ø70.9 mil）
已实际布铜且几何连通（`pcb net-path U7108.3 → U7114.15` 返回 connected=true，2 层、265 mil），但**原生 DRC 仍判该焊盘未连接**。已尝试并全部失败的方案（每次均 save+reload+DRC 复核，且失败后立即回退）：
1. 顶层水平进线，端点落焊盘中心 → DRC 仍报未连接
2. 顶层斜 45° 进线 → 仍报
3. 顶层垂直进线（终点=焊盘中心）→ 仍报
4. 内层 15 进线 + 过孔 → 焊盘判通过，但过孔被判未连接
5. 内层 16 进线（无过孔）→ 仍报（且产生自重叠碎片，已回退）
6. 从焊盘中心起画原始 `pcb track`（层 2 内层 / 层 1 顶层）→ 仅产生孤立 Teardrop 告警
7. 焊盘中心放过孔 → 产生 `Hole to Hole 0 mil` **Clearance 违规，已立即删除并回退**

判定：属 DRC 引擎对该特定焊盘（旋转 90° ELLIPSE 通孔焊盘）的连通性判定问题，非几何缺铜。**作为已知 DRC 假阳性留待用户确认**；建议用户在 EDA GUI 中放大该焊盘查看实际铜连接，或对该焊盘所在网络手工点一次重连。

> 附注：尝试过程中编辑器自动生成了若干孤立 `Region/TearDrop` 铜块（DRC 记为 Teardrop 未连接）。已用 `pcb region delete --ids` 按 primitiveId 精确删除，共清理 6 个（`b231835b38b0edcc`、`b956438fa34f51ac`、`cbe27657db14c304`、`cd0d1a8bc0ea1205`、`eedbf7d82dd2b13b`、`e0d69348b1d7cf03`），当前板上 Teardrop 残留 0。该清理过程无 Clearance 违规。

## 5. 固定对象核对（对比基线 `_retry_before.json`）

| 核对项 | 结果 |
|---|---|
| 元件总数与全字段（116，含 J/LED/Q/R/RP） | ✅ 完全一致（`components` 对象哈希相同） |
| 焊盘级（788 焊盘 x/y/net/layer/shape/rotation） | ✅ 0 处变化 |
| 丝印 silk（348 项） | ✅ 完全一致 |
| 板框 `outline`（layer 11 概念，dump 为 bbox 源） | ✅ 完全一致 |
| DRC rules | ✅ 完全一致 |
| copperLayers | ✅ 6 → 6 |
| 铺铜 / 区域 / 填充 | ✅ 0 / 0 / 0（全程未创建） |
| 既有 2080 条基线铜箔 | 仅 DATA5 的 2 条被 plan-apply 按规划替换（同网 20 条新线覆盖同一路径），其余全部逐对象保留 |

## 6. 状态

- `saved: true`（save → `doc reload` 成功 `saved → closed → reopened` → fresh dump → DRC，全部在最终窗口 `82798c43-...` 下完成）
- 终版 fresh dump：`B04-1_CONV1_final.json`，semanticSha256 `083ef631610301f8b68021091c17f5fecd1b7ef36f4b385054a4ee40bcbc1fa9`
- 铜：2308 走线 / 82 过孔 / 116 元件 / pours 0
- 未修改 `config.inf`；未使用 autoroute / route-short / GUI 自动布线；未铺铜 / 未建 power-plane / 未做 via-stitch / 未 pour-rebuild

## 7. 证据路径（绝对路径）

终版留档（本目录 `tools/routing_batch/applied/B04-1_CONV1/`）：
- `D:\Document\tempPrj\74Series-CNN\tools\routing_batch\applied\B04-1_CONV1\B04-1_CONV1_final.json` — fresh dump
- `D:\Document\tempPrj\74Series-CNN\tools\routing_batch\applied\B04-1_CONV1\B04-1_CONV1_final_drc.json` — 原始 DRC
- `D:\Document\tempPrj\74Series-CNN\tools\routing_batch\applied\B04-1_CONV1\B04-1_CONV1_final_drc.err`
- `D:\Document\tempPrj\74Series-CNN\tools\routing_batch\applied\B04-1_CONV1\B04-1_CONV1_ROUTE_PROGRESS.jsonl` — 进度留档
- `D:\Document\tempPrj\74Series-CNN\tools\routing_batch\applied\B04-1_CONV1\_RETRY2_REPORT.md` — 本报告
- 基线：`_retry_before.json`、`_retry_before_drc.json`

分批过程证据（`retry2/` 子目录）：
- `_baseline_drc.json`（基线 199/0）
- `_drc_after_data7.json`、`_drc_after_batchA.json`、`_drc_after_batchB.json`、`_drc_after_data1.json`
- `_drc_after_acc21.json`、`_drc_acc21_center.json`、`_drc_off4.json`、`_drc_vpad.json`、`_drc_acc21_diag.json`
- `_drc_after_teardrop_cleanup2.json`、`_drc_pad_via.json`（过孔 Clearance 违规证据，已回退）
- `_final_drc_confirm.json`（终版复核）
- 应用日志：`_apply_batchB.log`、`_apply_data1.log`、`_apply_acc21_*.log`、`_apply_acc21_L2_center.log`、`_apply_acc21_diag.log`

规划文件（`tools/routing_batch/plans/B04-1_CONV1/retry2/`）：
- `plan_data7.json`（DATA7，6 mil 线宽 + 30 mil 边距）
- `plan_batchA.json`（DATA4/5/6）、`plan_batchB.json`（QSTB/START/DATA3）
- `plan_data1.json`（多起点 A*）、`plan_acc21_diag.json`（最终 ACC21）
