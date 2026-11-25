# B09-1_FC2 二次清理报告（再回退 4 网，Clearance 归零）

## 1. 范围与身份

- 任务：仅对 PCB `B09-1_FC2` 做最小追加回退，使 Clearance 归零；严禁重新布线、严禁追加其它板。
- EDA 窗口 UUID：`1a8490d1-3bbf-4194-b49a-676742b6799e`（health found，connector v1.19.0 / EasyEDA 4.1.105，工程 `74CNN-BRD` / UUID `86c1d8c59be2462ebb49fab075a5c297`，PCB doc UUID `8a3a76f2e90b7946`）。
- 所有 EDA 命令显式携带 `--window <W> --project 74CNN-BRD`，写操作带 `--doc 8a3a76f2e90b7946`；rip-up 使用 Python `subprocess` argv 传参（避免 Git Bash 把 `/B09_...` 转义为 `C:/Program Files/Git/...`）。
- 未修改 config.inf；未使用 autoroute / route-short；未重新应用任何 plan；未增改任何其它板或网。

## 2. 权威 reload 与重检 DRC（情形判定）

- `doc reload 8a3a76f2e90b7946`：`status=passed`、`saved=true`、`closed=true`、`reloaded=...`、`activeRestored=...`、`readiness.ready=true`（115 器件），无 100% 降级，**未使用 eda_recover**。见 `_reload2.stdout.log`。
- reload 后重检 DRC `_recheck1_drc.json`：`passed=false`、`Clearance Error=10`、`Connection Error=231`。10 项 Clearance 与 reload 前 `_final_cleanup_drc.json` 完全相同。
- 判定：**情形 B**——(a) 类疑似幽灵泪滴 5 项在权威 reload 后仍全部存在，并未因缓存刷新消失。

### (a) 类残留 5 项——primitiveId 定位

| DRC 项 | objType | 涉及的 FC2_REQ_Q4 primitiveId | dump 中定位 |
|---|---|---|---|
| (FC_ACC_MR_N): e92 ↔ (FC2_REQ_Q4): e64，0mm | TearDrop to Via | `c4dc9772dc94263e` | FC2_REQ_Q4 via @ (2725, -1368.3465)，真实存在 |
| 同上，0.049mm | Hole to TearDrop | `c4dc9772dc94263e` | 同上 |
| (FC_ACC_MR_N): e93 ↔ (FC2_REQ_Q4): e64，0mm | TearDrop to Via | `c4dc9772dc94263e` | 同上 |
| 同上，0.049mm | Hole to TearDrop | `c4dc9772dc94263e` | 同上 |
| (FC2_REQ_Q4): e571 ↔ (FC_ACC_MR_N): e93，0mm | TearDrop to Track | `a15bf636089b6a42` | FC2_REQ_Q4 line @ (2725,-1368.3465)→(2945,-1368.3465)，真实存在 |

- 另一侧的 e92 (`6787a01560ba56fe`)、e93 (`e2fcf4af49ddab5a`) 是泪滴对象，不在 dump 的 copper 类别中；权威 dump 中 FC_ACC_MR_N 的 lines/vias/arcs/regions/fills 全为 0（已回退网）。
- **结论：5 项 (a) 类的真实一侧全部属于 FC2_REQ_Q4 铜（via e64 / track e571）；回退 FC2_REQ_Q4 会同时删除这两个 primitive，从而消除全部 5 项。删除可接受。**
- (b) 类残留 5 项为板框 AABB 近似：`FC_BM5`×3（Board Outline to Track 0.254mm）、`FC_PSUM10`×1、`FC_RQ_HIGH`×1（Board Outline to Via 0.203mm），对应 primitiveId 在 dump 中逐一确认分别属于这三网；板框对象 `4d956a0a226f350c`。

## 3. 最小回退集与执行

- 最小追加回退集 = **FC2_REQ_Q4 + 3 个板框近似网 = 4 网**（情形 B 规定）：
  - `FC2_REQ_Q4`（49 lines / 8 vias）
  - `/B09_S09_FC2/FC_BM5`（29 lines / 1 via）
  - `/B09_S09_FC2/FC_PSUM10`（13 lines / 2 vias）
  - `/B09_S17_FC2/FC_RQ_HIGH`（23 lines / 2 vias）
- 备份：回退前抓取 `_before_cleanup2.json`（+`.capture.json`），`identityVerified=true`，window/doc 匹配，`semanticSha256=90e515c7034f7f5c5e2bae34c24192e826c957afeffc538eeaedcaf65510629e`（与上一轮 `_after_cleanup.json` 一致），lines=4178 / vias=473。
- 逐网 preflight：精确名唯一存在，均在 232 网 manifest 中；注意存在前缀相近网 `/B09_S09_FC2/FC_PSUM1` 与扩展名网 `FC_RQ_HIGH_L*`，CLI 的 `--net` 为精确匹配（rip-up 响应 `nets` 字段逐一仅列出目标本身），事后逐网哈希确认无旁带删除。
- 4 次 rip-up 全部 `ok:true`、`skippedLockedTotal=0`；实际删除合计 lines 114 / vias 13（49+29+13+23；8+1+2+2）。执行脚本 `_cleanup2_ripup.py`，日志 `_cleanup2_ripup.log`、`_cleanup2_ripup_result.json`。

## 4. 回退后核对（rip-up 后、保存前）

- `_after_ripup2_check.json`（+`.capture.json`）：lines 4178→4064（-114）、vias 473→460（-13），与 4 网删除量精确吻合。
- 4 个回退网 lines/vias 均为 0；第一次清理已回退的 5 网仍为 0（无铜复现）。
- 其余 228 个已应用网逐网 lines/vias 规范化哈希 100% 一致，mismatch=0。
- 固定对象 components(115) / outline(3) / silk(345) / rules(10) 哈希全部 **MATCH**；copperLayers=6 不变；partial 仍仅为已知的板框 AABB 近似提示。

## 5. 保存、重载与最终权威 DRC

- `pcb save` 返回 `saved:true`（req_97051）。
- `doc reload`：status=passed、saved=true、closed=true、reloaded/activeRestored 成功、readiness.ready=true（115 器件），无降级，见 `_reload2_final.stdout.log`。
- 最终 dump `_after_cleanup2.json`：lines=4064 / vias=460，4 回退网仍为 0，其它网与固定对象哈希不变，`identityVerified=true`，`semanticSha256=5e0fd56582a020d6b255ec67d52ada571df71d70a7ebe5429bdc4bc0508f4c39`。
- 最终 DRC `_final_cleanup2_drc.json`（+`.stderr.log`）：`passed=false`（仅因 Connection Error），`total=256`，`counts={'Connection Error': 256}`，**Clearance Error = 0**。DRC 明细与 nativeResult 均无任何 Clearance 项。

## 6. 连接错误与信号未连接

| 口径 | 清理前 `_final_chunks_drc` | 第一次清理后 `_final_cleanup_drc` | 本次回退前 `_recheck1_drc` | 最终 `_final_cleanup2_drc` |
|---|---:|---:|---:|---:|
| Clearance Error | 122 | 10 | 10 | **0** |
| Connection Error（全部） | 199 | 231 | 231 | 256 |
| 信号网 Connection（扁平口径，排除 GND/+5V/+VLED） | 46 | 78 | 78 | 103 |

- 本次新增 Connection 25 项，全部且仅分布在 4 个回退网：FC2_REQ_Q4 +19、FC_BM5 +2、FC_PSUM10 +2、FC_RQ_HIGH +2；其它网计数不变，无新网掉线。
- 按主控既定口径（清理前信号未连接 168，第一次清理 +32）推算：**最终信号未连接 = 168 + 32 + 25 = 225**。扁平明细口径为 103，两种口径的增量一致（+25）。
- 电源网 Connection 仍为 153，本次完全不变。

## 7. 证据路径（均相对 `D:\Document\tempPrj\74Series-CNN`）

- `tools/routing_batch/applied/B09-1_FC2/_reload2.stdout.log`（权威 reload）
- `tools/routing_batch/applied/B09-1_FC2/_recheck1_drc.json`（reload 后重检 DRC）
- `tools/routing_batch/applied/B09-1_FC2/_before_cleanup2.json`（+`.capture.json`，回退前备份）
- `tools/routing_batch/applied/B09-1_FC2/_cleanup2_ripup.py` / `_cleanup2_ripup.log` / `_cleanup2_ripup_result.json`
- `tools/routing_batch/applied/B09-1_FC2/_after_ripup2_check.json`（+`.capture.json`，保存前逐网核对）
- `tools/routing_batch/applied/B09-1_FC2/_save2.stdout.log`、`_reload2_final.stdout.log`
- `tools/routing_batch/applied/B09-1_FC2/_after_cleanup2.json`（+`.capture.json`，最终权威回读）
- `tools/routing_batch/applied/B09-1_FC2/_final_cleanup2_drc.json`（+`.stderr.log`，最终 DRC）
- `tools/routing_batch/applied/B09-1_FC2/_CLEANUP2_REPORT.md`（本报告）

## 8. 结论与异常

- **情形 B**；权威 reload 后 (a) 类 5 项仍在，(b) 类 5 项为板框近似。据 primitiveId 确认 (a) 类真实侧为 FC2_REQ_Q4 铜，据此回退 4 网（FC2_REQ_Q4 + 3 板框网）。
- **Clearance 归零：122 → 10 → 0**。已保存（`saved:true`）、重载、权威回读与 DRC 确认。
- 其它已应用网铜哈希与固定对象全部 MATCH；无重新布线、无追加其它板。
- 异常/注意：rip-up 脚本首次两轮因 preflight 对前缀相近网（FC_PSUM1 / FC_RQ_HIGH_L*）过于严格而中止，**未执行任何写入**；第三轮放宽后正常执行。脚本最终在 dump 回读后因控制台 GBK 编码无法打印 ⚠ 字符而抛异常退出，但 dump 文件已完整落盘，并已独立逐网哈希核验通过。信号未连接随回退增加而上升属预期（以断线换 Clearance 归零）。
