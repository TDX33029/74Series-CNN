# B09-1_FC2 收尾清理报告（回退 5 违规网）

## 1. 范围与身份

- 任务：仅对 PCB `B09-1_FC2` 回退 5 个违规网络，断开全部网间 Clearance 冲突；严禁重新布线、不得波及其它网。
- EDA 窗口 UUID：`1a8490d1-3bbf-4194-b49a-676742b6799e`（连接有效，connector v1.19.0 / EasyEDA 4.1.105，工程 `74CNN-BRD`，工程 UUID `86c1d8c59be2462ebb49fab075a5c297`，PCB doc UUID `8a3a76f2e90b7946`）。
- 所有 EDA 命令均显式携带 `--window <W> --project 74CNN-BRD`，写操作带 `--doc 8a3a76f2e90b7946`。
- 未修改 config.inf；未使用 autoroute / route-short；未重新应用任何 plan；未增改任何其它板或网。

## 2. 最小顶点覆盖推导

- 回退前 DRC（`_final_chunks_drc.json`）Clearance=122。按 message 中的 `网A ↔ 网B` 解析冲突图（排除 5 项板框近似 `Board Outline to Track/Via`），得到 5 条网间冲突边 + 1 条 FC2_REQ_Q3 自冲突边：

| 冲突网对 | 项数 |
|---|---:|
| /B09_S09_FC2/FC_BM3 ↔ FC2_ACC21 | 44 |
| /B09_S09_FC2/FC_OUT_DATA5 ↔ FC2_ACC31 | 28 |
| /B09_S09_FC2/FC_ACC_MR_N ↔ FC2_REQ_Q4 | 25 |
| /B09_S09_FC2/FC_ACC_MR_N ↔ /B09_S09_FC2/FC_BM17 | 14 |
| /B09_S17_FC2/FC_RQ_B23_3 ↔ FC2_ACC19 | 5 |
| FC2_REQ_Q3 自冲突（同网双过孔孔距 0.076mm < 0.3mm） | 1 |

- 该图 5 条边互不共享端点，自冲突环需选其自身；穷举所有顶点组合得唯一最小覆盖（大小 5），恰为下列 5 网。另一端的 5 网（FC2_ACC21 / FC2_ACC31 / FC2_REQ_Q4 / FC_BM17 / FC2_ACC19）全部保留。

## 3. 回退执行

- 先备份 `_before_cleanup.json`（include-copper；semanticSha256 `0d2d7fb2518add87fdcb228556a9c74b288fe35641812d2c7f863e15487be1eb`，与上一轮 `_after_chunks.json` 一致）。
- 逐网名 dry-run 核验：在 fresh dump 的 232 个有铜网中，5 个目标网名均精确且唯一匹配（子串匹配各仅 1 项），无前缀误配；5 个冲突对端网亦精确匹配。
- 使用 Python `subprocess.run(argv 列表)` 逐项传 `--net`，避免 Git Bash 把 `/B09_...` 转义为 `C:/Program Files/Git/...`；5 次 rip-up 全部 `ok:true`，`skippedLockedTotal=0`。逐项实际删除量：

| 回退网 | lines | vias |
|---|---:|---:|
| /B09_S09_FC2/FC_ACC_MR_N | 61 | 8 |
| /B09_S09_FC2/FC_BM3 | 47 | 5 |
| /B09_S09_FC2/FC_OUT_DATA5 | 35 | 4 |
| /B09_S17_FC2/FC_RQ_B23_3 | 8 | 1 |
| FC2_REQ_Q3 | 51 | 5 |
| **合计** | **202** | **23** |

## 4. 回读核对（rip-up 后、保存前）

- 铜计数：lines 4380 → 4178（-202），vias 496 → 473（-23），arcs/pours/poured/regions/fills 均 0 且不变；routedLines 4380 → 4178。删除量与 5 网清单精确吻合。
- 5 网回退后铜全部为 0（lines/vias 均 0）。
- 其余 227 目标网逐网 lines/vias 规范化哈希 100% 一致（lines 227/227、vias 173/173 有铜网，0 处不一致，0 新网）；冲突对端 5 网铜量未变。
- 固定对象：components / outline / silk / rules 的规范化 SHA256 全部 MATCH；copperLayers=6 不变；partial 仍仅为已知的板框 AABB 近似提示。

## 5. 保存与重载

- `easyeda pcb save` 返回 `saved:true`（request req_96964）。
- `easyeda doc reload 8a3a76f2e90b7946` 返回 status=passed、saved=true、closed=true、reloaded 成功、activeRestored 成功、readiness.ready=true（115 器件）。
- 重载后 dump `_after_cleanup.json`：lines=4178、vias=473，semanticSha256 与保存前回读一致（`90e515c7034f7f5c5e2bae34c24192e826c957afeffc538eeaedcaf65510629e`），capture 身份同上窗口/文档。未触发 100% 降级，未使用 eda_recover。

## 6. DRC 前后与独立复核

| 项目 | 清理前（_final_chunks_drc） | 清理后（_final_cleanup_drc） |
|---|---:|---:|
| Clearance Error | 122 | **10（未归零）** |
| Connection Error（全部） | 199 | 231 |
| 其中信号网连接错误（排除 GND/+5V/+VLED） | 46 | 78 |

- 连接错误新增 32 项，全部且仅分布在 5 个回退网：FC_ACC_MR_N +22、FC_BM3 +2、FC_OUT_DATA5 +3、FC_RQ_B23_3 +2、FC2_REQ_Q3 +3；其它原有断线网计数不变，无新网掉线。
- 按主控既定口径（清理前信号未连接 168）推算：**最终信号未连接 = 168 + 32 = 200**。该 +32 增量在 DRC 扁平明细与原生违规树两种口径下一致（扁平明细中信号网 Connection 行 46 → 78，电源 153 不变；原生树中信号网分组 18 网/46 项 → 23 网/78 项），故无论沿用哪种基线计数，增量均为 32。
- 其它 227 目标网残余 Connection Error 仍为 0（无新增断线）。

### 残留 Clearance 明细（10 项，按 objType）

| objType | 项数 |
|---|---:|
| Board Outline to Track | 3 |
| TearDrop to Via | 2 |
| Hole to TearDrop | 2 |
| Board Outline to Via | 2 |
| TearDrop to Track | 1 |

1. **真实网间残留 5 项（需主控关注）**：均涉及 `/B09_S09_FC2/FC_ACC_MR_N ↔ FC2_REQ_Q4`，泪滴/孔与过孔/走线距离 0mm 或 0.049mm（要求 0.102–0.176mm），坐标约 (2717, -1368) 与 (2741, -1363)，对象 ID 6787a01560ba56fe / e2fcf4af49ddab5a / c4dc9772dc94263e / a15bf636089b6a42。位置与清理前 FC_ACC_MR_N↔FC2_REQ_Q4 的 25 项相同区域。
2. **板框近似残留 5 项**：`/B09_S09_FC2/FC_BM5` 3 项 Board Outline to Track（0.254mm < 0.3mm）、`/B09_S09_FC2/FC_PSUM10` 1 项 Board Outline to Via（0.203mm）、`/B09_S17_FC2/FC_RQ_HIGH` 1 项 Board Outline to Via（0.203mm）；板框对象 ID 4d956a0a226f350c，AABB 近似所致，与清理前同类 5 项完全一致。

### 分析（不自行动手）

- 5 项板框近似属已知非真实冲突（板框 AABB 近似），清理前后一致。
- 5 项 FC_ACC_MR_N↔FC2_REQ_Q4 残留出现在已回退的 FC_ACC_MR_N 上，且 DRC 在 reload 后仍报告其泪滴对象（e92/e93）与 FC2_REQ_Q4 铜贴近。可能是 tear drop 残留对象未随 rip-up 清除，或 DRC 使用了未刷新的 tear drop/几何缓存；已回读确认 FC_ACC_MR_N 的 lines/vias 铜为 0，泪滴不属于 dump 的 copper 类别，无法由 dump 直接核验。按指令不扩大回退范围，不删除泪滴/不改 FC2_REQ_Q4，上报主控决定。

## 7. 证据路径（均相对 D:\Document	empPrj<Series-CNN）

- `tools/routing_batch/applied/B09-1_FC2/_before_cleanup.json`（+ .capture.json）
- `tools/routing_batch/applied/B09-1_FC2/_after_ripup_readback.json`（保存前逐网核对）
- `tools/routing_batch/applied/B09-1_FC2/_after_cleanup.json`（+ .capture.json，保存重载后）
- `tools/routing_batch/applied/B09-1_FC2/_final_cleanup_drc.json`（+ .stderr.log）
- `tools/routing_batch/applied/B09-1_FC2/_CLEANUP_REPORT.md`（本报告）

## 8. 结论与异常

- 回退 5 网执行成功且保存（saved:true）、重载、回读完成；其它 227 目标网铜哈希与固定对象均保持不变。
- **异常：Clearance 未归零（122 → 10）**；5 项真实网间残留（FC_ACC_MR_N↔FC2_REQ_Q4 区域）+ 5 项已知板框近似残留。已逐项列出，未扩大回退范围，交主控处置。
- Connection Error 199 → 231（+32，全部在 5 个回退网）；信号未连接 168 → 200。
