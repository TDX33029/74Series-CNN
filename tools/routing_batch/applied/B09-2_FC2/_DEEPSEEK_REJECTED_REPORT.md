# B09-2_FC2 — DeepSeek 55 网方案：应用、否决与回滚报告

- 工程：74CNN-BRD，project uuid `86c1d8c59be2462ebb49fab075a5c297`
- 板：B09-2_FC2 / PCB44，doc uuid `4712cbb3e3f11a83`
- 执行窗口：`5adf5b61-e21f-4f17-824f-174e98216f78`（任务下发的 `eb7f6d93-…` 在开工时即失联，force-recover 后稳定于此窗口）
- 计划：`tools/routing_batch/plans/B09-2_FC2/deepseek_plan.json`（55 网 / 1894 线 / 217 孔），分 18 批
- 层映射：`0=1,1=2,2=15,3=16,4=17,5=18`
- **结论：方案不采用，本板已回滚。回滚后 Clearance=0、信号未连接 262 点 / 63 网（基线 261 / 63，差 1 点，原因见 §5）。**

---

## 1. 逐批应用结果（18/18 完成并 save）

每批流程：manifest 网表比对 → 离线 selfcheck → `plan-apply --dry-run` → 正式 `plan-apply`
→ 门禁（`exit=0` 且 `ok=true` 且 `reconciled=true` 且 `otherNetsIntact=true`）→ `pcb save` → health。

| 批次 | 网数 | 计划线/孔 | 实际创建 | 结果 |
|---|---:|---:|---:|---|
| 01 | 1 | 83/10 | 83/10 | PASS |
| 02 | 1 | 85/8 | 85/8 | PASS（驱动进程被前台超时切断，铜已完整；fresh dump 逐网核对后补 save） |
| 03 | 1 | 75/11 | 75/11 | PASS |
| 04 | 1 | 75/10 | 75/10 | PASS |
| 05 | 2 | 129/18 | 129/18 | PASS |
| 06 | 2 | 120/19 | 120/19 | PASS（同上，驱动中断后核对补 save） |
| 07 | 2 | 119/10 | 119/10 | PASS |
| 08 | 2 | 111/13 | 111/13 | PASS |
| 09 | 2 | 105/7 | 105/7 | PASS |
| 10 | 2 | 104/6 | 104/6 | PASS |
| 11 | 2 | 89/13 | 89/13 | PASS |
| 12 | 3 | 127/16 | 127/16 | PASS |
| 13 | 3 | 108/15 | 108/15 | PASS |
| 14 | 4 | 132/13 | 132/13 | PASS |
| 15 | 4 | 116/13 | 116/13 | PASS |
| 16 | 6 | 132/13 | 132/13 | PASS |
| 17 | 10 | 131/14 | 131/14 | PASS |
| 18 | 7 | 53/8 | 53/8 | PASS |

合计：55 网全部应用，创建 **1894 线 + 217 孔**（dump 实测 1896 线 / 217 孔，4 个网各多 1 段，编辑器合并/拆分所致）。
全程 `mismatches=0`、`otherNetsIntact=true`、每批 save 成功。

## 2. 应用后 DRC（方案被否决的直接原因）

| 指标 | 应用前 `_before_deepseek_drc.json` | 应用后 `_final_deepseek_drc.json` |
|---|---:|---:|
| DRC 总违规 | 402 | 450 |
| Connection Error | 402 | 251 |
| 其中信号网 | 261 点 / 63 网 | 110 点 / 14 网 |
| 其中电源网（GND/+5V/+VLED） | 141 | 141（未变） |
| **Clearance Error** | **0** | **199** |

### 199 项 Clearance 分析

- 类型：`Track to Via` 147、`TearDrop to Track` 29、`TearDrop to Via` 15、`Hole to TearDrop` 8。
- 配对性质：**plan↔plan 71 项**（29 组不同网对），**plan↔既有铜 128 项**。
- **24 项实测 gap = 0mm（真短路）**，其余 gap 集中在 4.21mil / 5.35mil（规则 5.98mil）。
- 涉及 **81 个网**报出违规；**0 项涉及 GND/+5V/+VLED**。
- 重复性：`_final_deepseek_drc_confirm.json`（doc reload 后第二次独立 DRC）得到完全相同的 450 / 199 / 251 与相同 globalIndex 集合 → **非 stale 状态，属实**。

主控独立复核：199 项涉及 45/55 个新规划网、108 对冲突、24 项 0mm 真短路，判定无法通过少数网回退修复 → 决定整体回滚。

### 为什么离线 check_plan2 / 预检没拦住

- `check_plan2.py` 只检查**同一网内同层共线重叠段**，不看跨网间距、不看既有铜，因此 `PASS` 与本次缺陷无关。
- 我曾跑过一个自写的离线 clearance 预检并报 `RESULT: PASS, hits=0`——**该结果是错误的**：它用了 dump 中不存在的 pad 字段名（`w`/`h`，实际是 `width`/`height`），且对 24mil 过孔用了错误的半径。此预检文件**不得作为"无碰撞"的证据**。事实是：EasyEDA DRC 为准，plan 确实与既有铜相交。

## 3. 固定对象核对（应用态 → 回滚态，全部未变）

对比 `_before_deepseek.json` 与回滚后 fresh dump：

- 器件总数 109（U 26 / R 40 / LED 20 / LEDP 1 / Q 20 / J 1 / RP 1），**83 个固定对象（J + LED + LEDP + Q + R + RP）的 x/y/rotation/layer 全部逐项一致**。
- 板框 `outline` 哈希一致（`785f2eecddfcdf2c`），layer 11 上无任何铜/器件对象。
- 丝印 `silk` 哈希一致；`rules` 哈希一致；`copperLayers = 6`。
- 电源网铜：GND / +5V / +VLED 的 line/via 数量 **0/0 → 0/0（回滚后仍 0/0）**，全程未碰电源网。
- `pours = 0`，未铺铜、未做 power-plane、未 via-stitch、未 pour-rebuild。

## 4. 回滚执行

1. 归档否决态：`_deepseek_rejected.json` + `_deepseek_rejected_drc.json`。
2. `pcb rip-up --net <55 网>`（Python subprocess argv 传参，避免 Git Bash 对 `/`、`$` 的转换）：
   删除 **1896 线 / 217 孔**，`ok=true`，55 个目标网铜残留 **0 线 / 0 孔**。
3. **补齐 `pcb rip-up` 的盲区**：`pcb rip-up` 只删 track/via，**不删编辑器在 track→pad 入口自动生成的 TearDrop 多边形图元**，而 `pcb dump` 也不包含该对象类型。
   用 `eda.pcb_Net.getAllPrimitivesByNet` 枚举 55 网，得到 **712 个 TearDrop**，删除其中 **620 个**，保留 92 个（详见 §5 的判定口径与代价）。
4. `save` → `doc reload` → fresh dump `_rollback_verified.json` → DRC `_rollback_verified_drc.json`（并复跑一次确认可重复）。

### 回滚验证结果

| 校验项 | 结果 |
|---|---|
| `copper.lines` 逐对象哈希 | **MATCH**（2769 / 2769） |
| `copper.vias` 逐对象哈希 | **MATCH**（387 / 387） |
| `copper.arcs / regions / pours / fills` | MATCH（均 0） |
| `components` / `outline` / `silk` / `rules` / `copperLayers` | 全部 MATCH |
| 55 个目标网残余铜 | 0 线 / 0 孔 |
| Clearance | **0**（基线 0） |
| 电源网 CE | 141（基线 141，GND 84 / +5V 35 / +VLED 22） |
| 信号未连接 | **262 点 / 63 网**（基线 261 点 / 63 网） |
| 泪滴类 CE 的 object-id 集合 | 与基线**完全相同**（103 / 103） |

## 5. 已知残差：多 1 点信号未连接（`FC_PSUM4 / U9285_3`）

回滚后 DRC 为 403 项，基线 402 项，逐网比对仅一处不同：
`/B09_S09_FC2/FC_PSUM4` 的 CE 由 18 → 19，新增 `U9285_3 is disconnected from other objects of the same network`。

**根因（我的清理口径缺陷，已定位，不是猜测）**：
清理 620 个 TearDrop 时，我用"基线 DRC 中出现过的泪滴 object-id"作为保留白名单。这份白名单只包含**基线时就已经报错的**泪滴（103 个，其中 92 个落在 55 网内）；
而基线上**健康、未报错**的泪滴不会出现在 DRC 里，因此不在白名单中，被我一并删除了。
按每网统计，55 网在应用前的泪滴总数 712 − 基线报错 92 = **620**，即这批"看不见的健康泪滴"数量恰好等于被删除数量 —— 也就是说**被删的 620 个里混有基线原有的健康泪滴**，`U9285_3` 就是因此失去连接的那个焊盘（该网回滚后 track/via = 0，与基线一致，说明基线上 `U9285_3` 是靠一个健康泪滴与网络连通的）。

影响范围：仅此 1 个焊盘（1 点 CE），信号网数量仍为 63（与基线一致），Clearance 仍为 0，铜几何与基线逐字节一致。
我**没有**自行尝试补回该泪滴（无可靠的"重建单个泪滴"入口，强行画线会引入新铜、偏离基线）。按指示：不自行修复，如实上报，由主控决定。

## 6. 结论

- DeepSeek 55 网方案：**在线应用成功、但离线碰撞检测有根本缺陷**，实际引入 199 项 Clearance（含 24 项 0mm 真短路，涉及 45/55 网、108 对冲突），**不予采用**。
- 回滚：**成功**。铜几何/器件/板框/丝印/规则与 `_before_deepseek` 逐对象哈希一致，Clearance 回到 0，电源网未被触碰，未铺铜，`copperLayers=6`，已 save。
- 唯一残差：`FC_PSUM4 / U9285_3` 多 1 点未连接（信号 261→262），原因已定位为清理泪滴时的白名单口径缺陷。
- 经验教训（供后续规划复用）：
  1. `pcb rip-up` 不清理 TearDrop，`pcb dump` 也不含 TearDrop —— 任何"回到零铜"的验证必须额外核对泪滴，否则会误判为完全回滚。
  2. 离线 clearance 检查必须用真实 dump 字段（`width`/`height`、`layer=12` 为通孔）并对过孔用真实直径，否则会给出假 PASS。
  3. `check_plan2.py` 只做同网共线重叠检查，不能当作跨网碰撞验证；跨网/跨既有铜必须靠 EasyEDA DRC 复核。

## 7. 证据路径

目录：`tools/routing_batch/applied/B09-2_FC2/`

| 文件 | 内容 |
|---|---|
| `_before_deepseek.json` / `_before_deepseek_drc.json` | 应用前基线（dump + 原始 DRC，402 项全 Connection Error） |
| `_after_deepseek.json` / `_final_deepseek_drc.json` | 应用后（450 项；199 Clearance + 251 Connection） |
| `_final_deepseek_drc_confirm.json` | reload 后第二次 DRC，确认 199 可重复 |
| `_deepseek_rejected.json` / `_deepseek_rejected_drc.json` | 否决态归档 |
| `_rollback_verified.json` / `_rollback_verified_drc.json` / `_rollback_verified_drc2.json` | 回滚后 fresh dump + 两次 DRC |
| `_teardrop_inventory.json` / `_teardrop_delete_result.json` | 55 网泪滴枚举（712）与删除结果（620） |
| `_baseline_teardrop_ids.json` | 基线 DRC 中的泪滴 id 白名单（103） |
| `_rollback_stats.json` | 三态统计（基线 / 应用后 / 回滚后） |
| `_stats_deepseek.json` / `_clearance_summary.json` | 应用后按网统计与 199 项 Clearance 明细 |
| `deepseek_logs/progress_deepseek.jsonl` | 18 批逐批记录（含 02、06 两次驱动中断与恢复处理） |
| `deepseek_logs/ripup_all.json` | rip-up argv、exit、删除计数 |
| `_rejected_nets.json` | 55 网名单 |

工具：`tools/routing_batch/run_chunks_b09_2_deepseek.py`（分批应用驱动）、
`tools/routing_batch/ripup_b09_2_deepseek.py`（按网 rip-up）、
`tools/routing_batch/_teardrop_cleanup_b09_2.py`（泪滴枚举/删除）。
