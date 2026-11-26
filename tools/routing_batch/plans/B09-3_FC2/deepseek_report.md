# B09-3_FC2 DeepSeek 离线重规划报告（78 个从未规划的网）

- 生成时间：2026-11-26
- 板：B09-3_FC2（6 层，copperLayers=6）
- 基线快照：`tools/routing_batch/applied/B09-3_FC2/_after_cleanup_fix.json`（3046 线 / 379 孔 / 138 网）
- 基线 DRC：`tools/routing_batch/applied/B09-3_FC2/_final_cleanup_fix_drc.json`（信号未连接 **203 点 / 80 网**）
- **全程纯离线**：未连接 EDA、未访问 localhost、未运行任何 `easyeda` 命令、未 autoroute、未 route-short、未 apply、未 rip-up 任何已布铜、未改 applied_status。

## 1. 结论摘要

| 指标 | 数值 |
|---|---:|
| 目标网（brief 的 needs_unplanned） | 78 |
| **本次规划成功网** | **51** |
| 规划后**实测**信号残余（按权威 DRC 同口径逐网折算） | **98 点 / 29 网** |
| 对比基线 | 203 点 / 80 网 → **98 点 / 29 网**（−105 点，−51 网） |
| 78 网内部：已解 / 未解 | 51 网（105 CE 点）/ 27 网（88 CE 点） |
| 78 网之外的残余（历史遗留，非本次目标） | `FC_B_LAT7` 8 点、`LEDPWR_A` 2 点 = 10 点 / 2 网 |
| 计划走线 / 过孔 | 999 段 / 120 孔 |
| 走线总长 | 102248 mil |
| H/V/45° 合规率 | **100.00%**（H 322、V 163、45° 514、其它角度 0） |
| 与已布 138 网铜的 Clearance 违规 | **0** |
| 网间（计划网之间）Clearance 违规 | **0** |
| 连通性失败网 | **0** |
| 含电源网（GND / +5V / +VLED） | **无**（计划中 0 条电源铜、0 个电源过孔） |
| `failed` 网（计划内） | **0**（所有条目 `failed=false`） |
| check_plan2 自检 | **PASS**（0 个共线重叠对） |
| 独立几何审计 | **PASS** |

## 2. 关键发现：为什么这 78 网此前全部失败

原 `manual_router2` / `route_targeted` 使用固定焊盘掩膜 `PAD_MARGIN = CLR + TRACK_W/2 = 11`，且在 `_pad_cells` 里再加 2 mil，实际等价 **13 mil** 焊盘禁入带。

本板实测规则（dump.rules，live 测得）：

| 规则 | 值 |
|---|---:|
| clearanceMil | 5.98 |
| clearanceTrackTrackMil | 4.02 |
| trackWidthMil | 10 |
| viaDiameterMil | 24.02 |
| viaDrillMil | 12.01 |

正确的最小中心线距离应只有 **5.98 + 5 = 10.98 mil**。13 mil 掩膜在密集 DIP 行（0.1 in 节距、焊盘 Ø63 mil）里把相邻焊盘之间的通道整条封死，因此：

- 旧路由器对这 78 网几乎全部瞬时返回 `unreachable`（约 700k 状态就耗尽，属"封闭区域"，不是预算不足）；
- 换个顺序只是改变哪 138 网先占位，残余仍是同一批网。

用 5 mil 与 2.5 mil 网格、按实测 10.98 / 14.02 / 22.99 / 30.00 间距重建自由空间后，78 网在只有已布铜作障碍时**全部可达**（连通性检查 78/78）。也就是说前期"unreachable"是**工具掩膜过保守造成的假失败**。

## 3. 方法

1. **精确间距模型**（`scratch_b093_plan/core.py`）
   - 焊盘按封装几何逐层生成：RECT（含旋转）、OVAL（stadium = 轴线 buffer 短边/2）、ELLIPSE（圆形近似）；通孔焊盘（layer 12 / 有 hole）贯穿 6 层，SMD 焊盘只占本层。
   - A* 自由空间三点判据：轨道中心线到**外网焊盘铜** ≥ 10.98；到**外网轨道中心线** ≥ 14.02；到**外网过孔中心** ≥ 22.99。
   - 过孔放置：到外网焊盘 ≥ 17.99、到外网轨道 ≥ 22.99、到外网过孔 ≥ 30.00。过孔**即使在自身焊盘上**也必须满足这些距离（此前的漏洞正是"过孔压在自己焊盘上却贴到邻脚"，已修正）。
   - 已布 138 网铜 + GND/+5V/+VLED 全部为不可变障碍，永不被 rip-up。
2. **搜索**：A*（8 方向 H/V/45、禁切角、EDT 目标距离启发、via 代价 150、层向偏好 H/H/V/V），每网窗口 = 本网焊盘包围盒 + 400 mil，网格 2.5 mil，单网状态上限 1.5M。
3. **多焊盘网**：以最近邻生成链，逐段把已连铜作为目标集合（多源 A*），保证整网连成一棵连通树。
4. **逐网验收门禁**：每网必须同时满足（a）电气连通（并查集：焊盘/线段/过孔）与（b）精确间距零违规，否则整网丢弃（不进入计划）。
5. **多轮尝试**：short / hard / span-desc / 随机顺序共 12 轮 + 多网 rip-up 爬山（只 rip 计划内目标网）。最优稳定在 51 网（5 mil 基线 41、5 mil + 400 mil 窗口 46、2.5 mil + 400 mil 窗口 49→51）。

## 4. 交付物

| 文件 | 说明 |
|---|---|
| `tools/routing_batch/plans/B09-3_FC2/deepseek_plan.json` | plan-apply 数组，51 项，`failed=false` |
| `tools/routing_batch/plans/B09-3_FC2/deepseek_report.md` | 本报告 |
| `tools/routing_batch/plans/B09-3_FC2/deepseek_plan_audit.json` | 独立审计结果（PASS，0 违规） |
| `tools/routing_batch/plans/B09-3_FC2/_deepseek_meta.json` | 每网线/孔数、失败原因、耗时 |
| `tools/routing_batch/progress.jsonl` | 进度记录（追加） |

层映射（plan Layer → 板层）：`0→1, 1→2, 2→15, 3→16, 4→17, 5→18`。
各层线段数：层1=140、层2=172、层15=222、层16=213、层17=145、层18=107。

## 5. 自检与独立审计

`python -I tools/routing_batch/_selfcheck/check_plan2.py tools/routing_batch/plans/B09-3_FC2/deepseek_plan.json`
→ `RESULT: PASS`（0 个共线重叠对），exit 0。

独立审计（`scratch_b093_plan/audit_final.py`，shapely 精确几何，逐层）：

```
plan nets 51
nets 51, lines 999, vias 120, total length 102248 mil
angles: {'H': 322, 'V': 163, 'D45': 514}  H/V/45 share 100.00%
membership/bbox/failed: 0
connectivity failures: 0
clearance violations: 0 nets
RESULT: PASS
```

审计判据（与 DRC 同口径）：轨道↔外网焊盘 ≥ 5.98、轨道↔外网轨道 ≥ 4.02（边到边）、轨道↔外网过孔 ≥ 5.98、过孔↔外网焊盘 ≥ 5.98、过孔↔外网轨道 ≥ 5.98、过孔↔外网过孔 ≥ 5.98。检查对象同时包含 138 已布网的铜与计划网之间的互相间距。

## 6. 实测残余（按权威 DRC 同口径逐网折算）

折算方法：以 `_final_cleanup_fix_drc.json` 中每个网的 Connection Error 条数为唯一口径。计划已保证 51 个目标网整网连通（独立审计 0 连通失败），故这些网的 CE 归零；未解网保持其原始 CE 条数。

| 口径 | 基线 | 规划后（预计实测） |
|---|---:|---:|
| 全部信号残余点 | 203 | **98** |
| 全部信号残余网 | 80 | **29** |
| 其中：78 个目标网 | 193 点 | 88 点 |
| 其中：78 网之外历史遗留 | 10 点 | 10 点（未动） |

> 说明：这是**离线折算值**，需在 EDA 串行应用 + save + reload + fresh DRC 后以实测复核。计划本身不含电源网、不含 `failed` 网。

### 6.1 未解网清单（27 网，88 CE 点，全部标记「留待用户处理」）

| 网名 | 基线 CE 点 | 未解原因 |
|---|---:|---|
| /B09_S09_FC2/FC_SHIFT_EN | 10 | 10 焊盘全球网；已布铜 + 本板 6 层容量下 A* 要么超 1.5M 状态，要么在某焊盘处被封闭 |
| /B09_S09_FC2/FC_A0_0 | 5 | 5 脚跨板网；密集 DIP 行通道被已布铜占满 |
| /B09_S09_FC2/FC_A0_1 | 5 | 同上 |
| /B09_S09_FC2/FC_A0_2 | 5 | 同上 |
| /B09_S09_FC2/FC_A0_6 | 5 | 同上 |
| /B09_S09_FC2/FC_A1_7 | 5 | 含 J20803 排针 + 4 芯片脚，跨区 |
| /B09_S09_FC2/FC_B0_0 | 5 | 5 脚跨板网 |
| /B09_S09_FC2/FC_B0_1 | 5 | 5 脚跨板网 |
| /B09_S09_FC2/FC_B0_7 | 5 | 5 脚跨板网 |
| /B09_S09_FC2/FC_PSUM13 | 3 | 3 脚含排针 + R9049 |
| /B09_S09_FC2/FC_PSUM_C2 | 3 | 3 脚含排针 + R9055 |
| /B09_S09_FC2/FC_A1_D0 | 2 | 2 脚；已布铜通道封闭 |
| /B09_S09_FC2/FC_A1_D2 | 2 | 同上 |
| /B09_S09_FC2/FC_A1_D4 | 2 | 同上 |
| /B09_S09_FC2/FC_A1_D5 | 2 | 同上 |
| /B09_S09_FC2/FC_A1_D7 | 2 | 同上 |
| /B09_S09_FC2/FC_A_LAT5 | 2 | U9237 → U9242，走廊被占 |
| /B09_S09_FC2/FC_B0_D4 | 2 | 2 脚；通道封闭 |
| /B09_S09_FC2/FC_B0_D6 | 2 | 同上 |
| /B09_S09_FC2/FC_B1_D2 | 2 | 同上 |
| /B09_S09_FC2/FC_B1_D3 | 2 | 同上 |
| /B09_S09_FC2/FC_B1_D6 | 2 | 同上 |
| /B09_S09_FC2/FC_B1_D7 | 2 | 同上 |
| /B09_S09_FC2/FC_B_LAT3 | 2 | U9238 → U9243 |
| /B09_S09_FC2/FC_B_LAT4 | 2 | U9238 → U9244 |
| /B09_S09_FC2/FC_S12_4 | 2 | J20803.43 → U9272.4 |
| /B09_S09_FC2/FC_S12_8 | 2 | J20803.47 → U9273.4 |

未解的共性原因：这 27 网的目标焊盘都落在**已被 138 网铜占满的密集 DIP 行/右侧模块走廊**里。单网在只有已布铜作障碍时可达，但在与本批其它 50 个目标网共享同一走廊时，A* 无法在 6 层内找到互不冲突的通道；不 rip-up 已布 138 网（按任务约束）即为其上限。继续求解需要放宽约束（允许 rip-up 已布网、增层、或移动器件），不属本代理权限。

## 7. 规划成功网清单（51 个，全部连通且 0 间距违规）

共 51 网 / 999 线 / 120 孔。以下为 `deepseek_plan.json` 的完整网名清单（按字典序）：

`$2N2368`, `$2N2381`, `$2N2388`, `$2N2395`, `$2N2416`, `$2N2430`, `$2N2444`, `$4N103`, `$4N91`, `/B09_S09_FC2/FC_A0_D0`, `/B09_S09_FC2/FC_A0_D1`, `/B09_S09_FC2/FC_A0_D2`, `/B09_S09_FC2/FC_A0_D3`, `/B09_S09_FC2/FC_A0_D4`, `/B09_S09_FC2/FC_A0_D5`, `/B09_S09_FC2/FC_A0_D6`, `/B09_S09_FC2/FC_A0_D7`, `/B09_S09_FC2/FC_A1_D3`, `/B09_S09_FC2/FC_A_LAT4`, `/B09_S09_FC2/FC_A_LAT6`, `/B09_S09_FC2/FC_A_LAT7`, `/B09_S09_FC2/FC_B0_3`, `/B09_S09_FC2/FC_B0_D0`, `/B09_S09_FC2/FC_B0_D1`, `/B09_S09_FC2/FC_B0_D2`, `/B09_S09_FC2/FC_B0_D3`, `/B09_S09_FC2/FC_B0_D7`, `/B09_S09_FC2/FC_P1_11`, `/B09_S09_FC2/FC_P1_12`, `/B09_S09_FC2/FC_P1_13`, `/B09_S09_FC2/FC_P1_3`, `/B09_S09_FC2/FC_P1_4`, `/B09_S09_FC2/FC_P1_5`, `/B09_S09_FC2/FC_P1_6`, `/B09_S09_FC2/FC_P1_7`, `/B09_S09_FC2/FC_P2_10`, `/B09_S09_FC2/FC_P2_11`, `/B09_S09_FC2/FC_P2_12`, `/B09_S09_FC2/FC_P2_13`, `/B09_S09_FC2/FC_P2_2`, `/B09_S09_FC2/FC_P2_3`, `/B09_S09_FC2/FC_P2_4`, `/B09_S09_FC2/FC_P2_5`, `/B09_S09_FC2/FC_P2_6`, `/B09_S09_FC2/FC_P2_8`, `/B09_S09_FC2/FC_P2_9`, `/B09_S09_FC2/FC_S12_10`, `/B09_S09_FC2/FC_S12_11`, `/B09_S09_FC2/FC_S12_14`, `/B09_S09_FC2/FC_S12_5`, `/B09_S09_FC2/FC_S12_6`

## 8. 边界与合规声明

- **未碰 EDA**：本代理全程只运行本地 python（numpy / scipy / shapely），未执行任何 `easyeda` 子命令，未访问 localhost:49620/60832，未启停 lceda-pro。
- **未碰电源网**：GND / +5V / +VLED 无任何新建铜/过孔；计划中 0 条电源网条目。
- **未铺铜**：无 pour / power-plane / via-stitch / pour-rebuild。
- **未改已布铜**：138 网铜与全部电源铜只作障碍，未 rip-up、未移动。
- **未改固定对象**：排针 J、板框、LED/Q/R/RP 坐标与层均未涉及。
- **未应用**：未执行 plan-apply、未 save、未 reload、未改 applied_status；等待主控独立门禁复核后再串行应用。
- **角度**：100% H/V/45°，无非常规角度。
