# B09-2_FC2 收尾清理报告（仅回退 7 违规网）

- 日期：2026-11-25
- 工程：74CNN-BRD（uuid `86c1d8c59be2462ebb49fab075a5c297`）
- 板：B09-2_FC2（PCB44，uuid `4712cbb3e3f11a83`）
- 窗口 UUID：`c37c10ab-4c11-4546-b905-55449bbe7923`（health / project doc / doc ls 三处核验一致）
- 操作范围：仅 rip-up 以下 7 网；未重新布线、未追加任何板或网、未修改 config.inf、未用 autoroute/route-short、未重新应用任何 plan。

## 1. 回退对象（rip-up 网数 = 7）

| 网名 | 回退前 objects | 回退前 lines | 回退前 vias | 回退后 objects |
|---|---:|---:|---:|---:|
| /B09_S09_FC2/FC_BM4 | 21 | 19 | 2 | 0 |
| /B09_S09_FC2/FC_PSUM10 | 44 | 38 | 6 | 0 |
| /B09_S09_FC2/FC_PSUM16 | 58 | 53 | 5 | 0 |
| /B09_S09_FC2/FC_PSUM5 | 52 | 46 | 6 | 0 |
| /B09_S09_FC2/FC_PSUM4 | 45 | 39 | 6 | 0 |
| /B09_S09_FC2/FC_PSUM6 | 49 | 43 | 6 | 0 |
| /B09_S09_FC2/FC_S12_16 | 95 | 86 | 9 | 0 |
| **合计** | **364** | **324** | **40** | **0** |

- 备份：`_before_cleanup.json`（fresh dump 与备份 semanticSha256 均为 `7d85c88e…4b8ed771d`）。
- dry-run：在 fresh dump 中 7 网名各自唯一精确匹配（exact-match-count=1），无 startswith 型近邻误匹配（FC_PSUM5_LO_N 等相似网未被命中）。
- 实际执行：Python `subprocess.run(argv)` 列表逐项传 `--net <name>`，rip-up 返回 `ok:true`，删除 324 lines + 40 vias，`skippedLockedTotal=0`。
- 权威回读：7 网在 `_after_cleanup.json` 中 lines=0、vias=0、nets 计数=0。

## 2. 前后 copper 计数

| 快照 | 有铜网数 | lines | vias | semanticSha256 |
|---|---:|---:|---:|---|
| `_before_cleanup.json` | 178 | 3093 | 427 | `7d85c88ef473e3cf0828e3eb44a3e6ff94cea6bbb9b8fa467e9b6ad4b8ed771d` |
| `_after_cleanup.json`（save+reload 后） | 171 | 2769 | 387 | `baba3bfe64766ba5d9479a927f0e2ace01ab5163df7527e8dc64dcc8ebdbd92d` |

差值 324 lines + 40 vias，与 7 网对象数精确相等；无新增网。

## 3. 其它 171 网保持性

- 逐网 lines/vias 按 primitiveId 排序后做 SHA256 对比：**171/171 全部一致，hash diffs = 0**（rip-up 后回读与权威 reload 后回读双重确认）。
- 7 个回退网的残余铜：**0**（lines/vias/objects 全为 0）。

## 4. 固定对象核对（before vs after，SHA256）

| 对象 | 结果 |
|---|---|
| components（109 件） | MATCH |
| outline（bbox，AABB 近似） | MATCH |
| silk（327 项） | MATCH |
| rules | MATCH |
| copperLayers（6 层） | MATCH |

## 5. DRC 前后（权威 reload 后重跑）

前：`_final_chunks_drc.json` → `passed:false`，total=302：Clearance Error **10**，Connection Error 292（其中信号未连接 **151** / 56 网，按主控口径排除 GND/+5V/+VLED 等）。

后：`_final_cleanup_drc.json` → `passed:false`（因存在未连接点），total=402：

| 规则 | 前 | 后 |
|---|---:|---:|
| Clearance Error | 10 | **0** |
| Connection Error（全部） | 292 | 402 |
| 其中信号未连接（主控口径） | 151（56 网） | **261（63 网）** |

- Clearance **归零**：10 项全部来自被回退的 7 网自身（前次报告已逐项列明），无残留项。
- 新增信号未连接点 = 261 − 151 = **110**，全部落在 7 个被回退网，没有一项落在其它 171 网：

| 回退网 | 新增 Connection Error 行数 |
|---|---:|
| /B09_S09_FC2/FC_BM4 | 4 |
| /B09_S09_FC2/FC_PSUM10 | 14 |
| /B09_S09_FC2/FC_PSUM16 | 12 |
| /B09_S09_FC2/FC_PSUM5 | 18 |
| /B09_S09_FC2/FC_PSUM4 | 18 |
| /B09_S09_FC2/FC_PSUM6 | 19 |
| /B09_S09_FC2/FC_S12_16 | 25 |
| **合计** | **110** |

- 其它 171 目标网的 DRC 逐行三元组（rule/net/message）对比：**前 292 行 = 后 292 行，新增 0、消失 0**；Clearance 残余 0。
- 按主控口径报：信号未连接 **261**（代理若含 Clearance 口径则为 261，Clearance 已为 0）；原有 151 保持不变。
- B09-1 泪滴幽灵对象问题：本次权威 reload 后 DRC 未出现任何 Clearance/Teardrop 幽灵残留（402 项均为 Connection Error，objType 分布 TH Pad 235 / Teardrop 103 / SMD Pad 64 均为未连接点）。

## 6. 保存与恢复

- `pcb save`：`saved:true`（`ok:true`，req_104707）。
- `doc reload 4712cbb3e3f11a83 --json`：`status:passed`、`saved:true`、`closed:true`、`reloaded` 与 `activeRestored` 均为 `4712cbb3e3f11a83`，`readiness.ready:true`，componentCount=109。
- 连接器未 100% 降级，普通恢复有效，**未执行** `--force-recover`。

## 7. 异常

- dump 提示 board outline 为 AABB 近似（`format: unexpected-start:R`），与清理前口径一致；固定对象 outline hash 前后一致，非本次引入。
- 无其它异常；7 个回退网留待用户手动处理，未扩大回退范围。

## 8. 证据路径（均在本目录）

- `_before_cleanup.json` / `_before_cleanup.json.capture.json`
- `_dryrun_fresh.json`（dry-run 精确匹配用 fresh dump）
- `_readback_ripup.json`（rip-up 后即时回读）
- `_after_cleanup.json` / `_after_cleanup.json.capture.json`（权威 reload 后）
- `_final_cleanup_drc.json` / `_final_cleanup_drc.stderr.log`
- 前次对照：`_final_chunks_drc.json`、`_CHUNKS_REPORT.md`
