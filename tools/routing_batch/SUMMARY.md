# 74CNN-BRD 全板手动布线批处理总结

- 工程：74CNN-BRD，工程 UUID `86c1d8c59be2462ebb49fab075a5c297`
- 触发：`config.inf` == `isCompleted=1;`（未修改该文件），configMtime `1795467892`
- 运行锁：`tools/routing_batch/.run_lock`（本次运行结束后释放）
- 全程仅用 `pcb plan-apply`（显式坐标队列），未用 autoroute / route-short / GUI 自动布线

## 一、总体结果

| 项目 | 数量 |
|---|---:|
| 全工程 PCB | 47 |
| 无需布线（基线无信号未连接） | 14 |
| 需布线（有信号未连接点） | 33 |
| 需布线板中：完全成功 | 15 |
| 需布线板中：部分成功（违规网留用户） | 8 |
| 需布线板中：失败回滚 | 0 |
| 需布线板中：跳过/留用户（基线 Clearance 等） | 0 |
| 已成功应用的网络总数 | 3060 |
| 各板信号未连接点合计（应用前→终检） | 9774 → 2018 |

> 注：各板终检残余分为三类，均按用户「无法走线的交给我处理」约定保留：
> 1. 离线规划阶段未解出的网络（unreachable / states 预算）；
> 2. 电源网 GND / +5V / +VLED（默认不布，交用户手动处理）；
> 3. 与 AABB 板框近似、同网过孔重叠、网间间距冲突相关的违规网（已定向回退，避免 DRC Clearance）。

## 二、逐板状态

| 板 | 状态 | 信号未连接(前→后) | 应用网数 | Clearance |
|---|---|---:|---:|---:|
| B03-3_MEMORY | success_with_teardrop_artifacts | - → 32 | - | - |
| B04-1_CONV1 | deepseek_partial_success | 26 → 2 | 8 | 0 |
| B04-2_CONV1 | deepseek_layout_fix_success | 940 → 106 | 183 | 0 |
| B04-3_CONV1 | success_after_fix | 254 → 101 | - | - |
| B05-1_POOL1 | success | 30 → 6 | 9 | 0 |
| B05-2_POOL1 | success | 2 → 0 | 1 | 0 |
| B06-1_CONV2 | success_with_teardrop_artifacts | 66 → 17 | 25 | 0 |
| B06-2_CONV2 | partial_success_outline_net_left_to_user | 376 → 202 | 63 | 0 |
| B06-3_CONV2 | success_with_teardrop_artifacts | 51 → 21 | 13 | 0 |
| B06-4_CONV2 | partial_success_outline_net_left_to_user | 441 → 99 | 130 | 0 |
| B06-5_CONV2 | partial_success_outline_nets_left_to_user | 430 → 57 | 179 | 0 |
| B06-6_CONV2 | success_with_teardrop_artifacts | 8 → 8 | 2 | 0 |
| B06-7_CONV2 | success | 2 → 0 | 1 | 0 |
| B07-1_POOL2 | success | 584 → 36 | 230 | 0 |
| B07-2_POOL2 | success | 4 → 0 | 2 | 0 |
| B08-1_FC1 | success | 594 → 84 | 228 | 0 |
| B08-2_FC1 | partial_success_outline_nets_left_to_user | 580 → 140 | 192 | 0 |
| B08-3_FC1 | deepseek_partial_success_teardrop_skipped_2_nets | 570 → 156 | 178 | 0 |
| B08-4_FC1 | partial_success_outline_net_left_to_user | 475 → 74 | 175 | 0 |
| B08-5_FC1 | partial_success_violation_nets_left_to_user | 463 → 142 | 146 | 0 |
| B09-1_FC2 | partial_success_violation_nets_left_to_user | 617 → 103 | 223 | 0 |
| B09-2_FC2 | teardrop_artifacts_cleared_by_user | 580 → 172 | 171 | 0 |
| B09-3_FC2 | deepseek_success | 571 → 108 | 184 | 0 |
| B09-4_FC2 | success | 431 → 76 | 140 | 0 |
| B09-5_FC2 | success | 452 → 6 | 180 | 0 |
| B10-1_ARGMAX | success_with_two_split_retries | 602 → 148 | 180 | 0 |
| B10-2_ARGMAX | partial_success_violation_nets_left_to_user | 605 → 105 | 214 | 0 |
| B12-1_HOSTIO | success_with_teardrop_artifacts | 20 → 17 | 3 | 0 |

## 三、例外与注意事项

- **B04-1_CONV1**：主流程因 AABB 板框近似产生 3 项 Clearance 完整回滚；DeepSeek 追加用 `export-dsn` 取得真实板框、内缩 30mil 重规划，8/9 网布通，信号 26→2，Clearance=0。剩余 C1_ACC21 两焊盘留用户。
- **B04-2_CONV1**：基线 TH Pad Clearance 151（芯片排布过密）；DeepSeek 追加参照 B06-2 已验证列坐标平移 25 片 DIP 使 Clearance 归零，再分 32 批重布 183 网，信号 940→106，Clearance=0；40 个 unreachable/电源网留用户。
- **B09-2_FC2**：DeepSeek 计划因 199 项 Clearance（24 项真短路）被否决并整体回滚；回滚误删健康泪滴致 1 点 U9285_3 残差。用户后续修复清空全部 103 个孤立 Teardrop Connection Error（泪滴假象），权威 DRC total 403→313、信号 262→172 点/63 网、Clearance=0，铜线/过孔与基线哈希逐对象一致、固定对象全等。剩余 U9285_3 为 TH Pad disconnected（非泪滴对象），交用户确认。
- **B03-4_MEMORY**：规划为空（0 网），未应用。
- **B09-3_FC2**：首次因遗漏层叠升级（copperLayers=2 但 plan 含 1253 条内层线）导致 80 网断线；升级 6 层修复后，DeepSeek 又定位旧路由器焊盘掩膜 13mil 过保守（实测仅需 10.98mil）导致 78 网假性 unreachable，按实测规则重规划；门禁 PASS 后独占 EDA 应用 46 网，信号 203→108 点/80→34 网，Clearance=0；3 网因基线幽灵泪滴 0mm 碰撞及过孔距板框回退，未删基线泪滴。
- **泪滴（Teardrop）假象**：B03-3、B06-1、B06-6、B06-3、B12-1 等板的部分残余 Connection Error 全为孤立 Teardrop 对象；相关焊盘经几何/网络路径复核已连通，按约定不再重试。
- **AABB 板框近似**：全部 47 板 dump 的 outline 均为 bbox 近似（`unexpected-start:R`），离线路由器按矩形判断板边，部分真实板框缺口处走线会触发 Clearance；相关网已定向回退，留用户手动处理。
- **B09-1_FC2**：终检 122 项网间间距违规（真实短路风险），按冲突图最小顶点覆盖分两轮回退 9 网，Clearance 归零。
- **B08-3_FC1**：DeepSeek 离线规划冻结 42 网快照、门禁 PASS 后分 8 批应用；40 网落地，2 网（FC_MEM_STAT_NWE/FC_P1_15）因基线幽灵泪滴 0mm/0.089mm 冲突仅 rip-up 触发网跳过（泪滴未删）；信号 216→156 点/80→40 网，Clearance=0，固定对象零变动。

## 四、证据

- 每板原始 DRC / dump / apply 日志：`tools/routing_batch/applied/<板名>/`
- 规划文件与自检：`tools/routing_batch/plans/<板名>/`
- 逐板状态：`tools/routing_batch/applied_status.json`

