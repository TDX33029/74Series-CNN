# B04R_CONV1-1 布线完成报告（2026-12-01）

## 结论

**布线完成并通过验收。** 真实 DRC：`Clearance Error = 2`（均为 TearDrop，嘉立创残留，用户认可忽略）、`Connection Error = 0`。

| 项 | 值 |
|---|---|
| 板 | `B04R_CONV1-1` / PCB `B04R_CONV1-1-PCB`（`e24a9142b0f38e03`） |
| 工程 | `74CNN-BRD-1129`（`f915e75a7ef6476a9362d994bfcd2727`） |
| 走线 | **3540 段** |
| 过孔 | **133** |
| 布线网数 | **142**（141 信号 + +VLED） |
| 非法角度 | **0**（全部 H/V/45°） |
| 铺铜 | 6 层交替：L1+5V / L2 GND / L15+5V / L16 GND / L17+5V / L18 GND |
| 器件位置 | **未改动**（LED 16 / J1 / 17 IC 全原位） |

## 分层走线分布

| 层 | 段数 |
|---|---:|
| L1 Top | 934 |
| L2 Bottom | 894 |
| L15 Inner1 | 482 |
| L16 Inner2 | 438 |
| L17 Inner3 | 408 |
| L18 Inner4 | 384 |

## 验收证据

1. **离线独立验证**（`verify_plan.py`，不复用布线器代码，独立重算 9 类间隙）
   - `track-pad / track-hole / track-track / via-pad / via-track / via-via / track-edge / via-edge / bad-layer` 全部 **0**
   - 未连引脚 **0**
   - 非法角度 **0**
2. **原生 DRC**（`easyeda pcb drc`，铺铜前后各一次）
   - 铺铜后：`Clearance = 2`（Track↔TearDrop）、`Connection = 0`
3. **铺铜前基线**：删除全部旧铺铜后 `Clearance = 2`、`Connection = 80`；重铺 6 层后 `Connection = 0`

## 关键修复（本轮踩坑，按重要性）

### 1. 🚨 `cand.sort()` 覆盖了优先级置顶（+VLED 卡了 3 轮的真因）
`cand.sort(key=key)` 会把刚插到队首的特殊网重新排回后面。`+VLED` 因此实际是第 65 个布的，那时右侧底层走廊已被信号线切碎。
**修法**：**排序之后**再强制置顶。

### 2. 🚨 同网焊盘的净空环自锁（0 秒失败的根因）
焊盘净空区若按"一律阻挡"处理，走线被自己的焊盘净空环困在焊盘内芯，永远出不去。
**修法**：`pad_infl` 按**网络归属**存储（`-2` 无pad / `-1` 阻挡 / `nid` 本网可通行）。

### 3. 🚨 SMD 网被布到内层（71 个引脚假 "未连" 的根因）
背面 Q/R 的焊盘在 L2，A* 起点若允许任意层，会从内层起步导致端点不在焊盘上。
**修法**：`astar(start_layers=pad_layers(pin), goal_layers=pad_layers(pin))`。

### 4. 🚨 过孔对走线的避让不足
检查框用 18 mil 而实际需要 21 mil（via 半径 12.01 + 线半宽 3 + 净空 5.98），加栅格离散误差，实测残留 55 处 via-track 冲突。
**修法**：`VIA_TRK_INFL = 26`、`VIA_PAD_INFL = 22`，并加 `via_block` 按网络归属。

### 5. 🚨 旧铺铜未删导致 3444 个假 Clearance
`pcb rip-up` 只删走线，**不删铺铜**。旧铺铜与新走线短路，DRC 报 `Copper Region(Filled) ↔ Track/Via/Hole` 共 3444 处。
**修法**：`pcb pour-delete --ids <全部>` 逐个删除，再 `pour-fit` 重铺。**`pour-delete` 没有 `--all` 参数，必须逐个传 id。**

### 6. 🚨 `pcb rip-up` 后必须 reload 再 apply
否则 `plan-apply` 卡死在 `staleRisk`（实测僵死 15 分钟）。且 `doc reload` 在本环境不稳定（会关掉标签页且重开超时），
**正确恢复顺序**：`project open --project-uuid` → `doc open <pcb>` → 重新取 windowId（每次重连都变）。

### 7. 45° 限制
"视线拉直"优化会生成任意角度长斜线（占 10.6%）。
**修法**：拉直时只接受 `0°/45°/90°` 斜率，并对残留非法段强制拆成 `45° + H/V` 两段。

## 已知遗留（非 AI 职责或用户已认可）

| 项 | 数量 | 说明 |
|---|---:|---|
| TearDrop Clearance | 2 | 嘉立创残留泪滴，用户明确认可忽略 |
| 铺铜过孔缝合 | — | 用户要求"过孔连接孤岛"；本轮 `floatingIsland=0`，铺铜未产生悬空孤岛，**未额外加缝合过孔** |

## 产物

| 文件 | 说明 |
|---|---|
| `.work_b1route_20261201/b1_plan_v16.json` | 定稿布线计划（142 网） |
| `.work_b1route_20261201/b1_apply_v16.json` | plan-apply 格式（layer 0..5 映射） |
| `.work_b1route_20261201/b1_verify_v16.json` | 离线独立验证报告 |
| `.work_b1route_20261201/drc_final.json` | 铺铜后原生 DRC 原始输出 |
| `.work_b1route_20261201/router2.py` | 六层布线器 |
| `.work_b1route_20261201/verify_plan.py` | 独立验证器 |
