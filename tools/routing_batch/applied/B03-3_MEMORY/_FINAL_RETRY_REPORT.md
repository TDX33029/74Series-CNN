# B03-3_MEMORY 第 4 步 EDA 应用报告 —— 最后一次修正尝试（应用并保存成功）

- 板名：B03-3_MEMORY（uuid `7ce97899ea288f46`，窗口中显示为 PCB13）
- 工程：74CNN-BRD（uuid `86c1d8c59be2462ebb49fab075a5c297`）
- 工作目录：`D:\Document\tempPrj\74Series-CNN`
- EDA 窗口：`f388944b-704a-43f8-8993-9f9c5edbb216`（全程在线，未断连、未卡死，未调用 recover_and_open.py）
- 执行时间：2026-11-24（UTC 03:44–03:47）
- 规划文件：`tools/routing_batch/plans/B03-3_MEMORY/plan_fixed.json`（按手册优先选用，未使用原始 plan.json）
- 结论：**自检 RESULT: PASS、dry-run exit 0、正式 plan-apply exit 0（`ok=true`、`reconciled=true`、passes=1、0 mismatches），应用 4 网；已 save（saved=true）、doc reload、fresh dump、终版 DRC。Clearance 始终 0，固定对象与所有非目标网铜逐项零变动，未触发铁律 4 回滚。本板最后一次尝试已完成并保存，不再重试。**

> 注意：终版 DRC 的信号未连接点数较基线**增加**（18 → 32），全部为新建/遗留 teardrop（泪滴）对象被判孤立，目标网焊盘级未连接点已清零（FC2_ADDR10 3→0，其余三网基线即无焊盘级报错）。详见第 4、6 节。

## 1. 应用前自检与备份

| 项目 | 结果 |
|---|---|
| `python -I .../_selfcheck/check_plan2.py <plan_fixed.json>` | **RESULT: PASS**；4 网、145 线 / 5 过孔；共线重叠对 **0**（原 plan.json 的 7 处同网同层共线重叠已清零）→ `_selfcheck_fixed.txt` |
| 切换前景文档 | `doc open 7ce97899ea288f46` 成功；`doc ready` 确认 92 稳定元件；`doc ls` 显示 ★PCB13 为前景 |
| 备份 dump | `_before_final_retry.json`：**92 元件、1268 线 / 57 过孔**，与主控两次还原后的现场基线完全一致；原 `_before.json` 保留未覆盖 |
| 基线 DRC | `_before_final_retry_drc.json`：exit 1（预期：仍有违规）；**92 Connection Error**（信号 18 + 电源 74），**Clearance 0**，无其他规则违规 |

> 所有 EDA 命令均显式带 `--window f388944b-...`、`--project 74CNN-BRD`，写操作带 `--doc 7ce97899ea288f46`；plan-apply 显式传 `--project-uuid 86c1d8c...` 与 `--layer-map 0=1,1=2,2=15,3=16,4=17,5=18`。未使用 autoroute / route-short / GUI 自动布线；未铺铜、未 pour-rebuild；未修改 config.inf。

## 2. 执行链与退出码

| 步骤 | 命令要点 | 结果 |
|---|---|---|
| dry-run | `plan-apply --plan plan_fixed.json --project-uuid 86c1d8c... --layer-map 0=1,1=2,2=15,3=16,4=17,5=18 --doc 7ce97899... --dry-run` | **exit 0**，`ok=true`、`dryRun=true`、`replaceNets=4`、`linesCreated=145`、`viasCreated=5`、`linesDeleted=64`、`viasDeleted=5`、`otherNetsIntact=true`；25 项 mismatch 均为应用前预期的 length / via-extra / via-missing |
| 正式应用 | 同上去掉 `--dry-run` | **exit 0**（`_apply_final_retry.exit`），`ok=true`、`reconciled=true`、**passes=1**、`linesCreated=145`、`viasCreated=5`、`linesDeleted=64`、`viasDeleted=5`、`leftoverSweeps=0`、`otherNetsIntact=true`、**mismatches=0**；stderr 仅 staleRisk 提示（save+reload 后消除） |
| 保存 | `pcb save` | **exit 0**，`ok=true`、**`saved=true`**（seq 6450） |
| 重载 | `doc reload 7ce97899ea288f46` | **exit 0**，`✓ reloaded pcb`（saved → closed → reopened）；`doc ls` 确认 ★PCB13 仍为前景 |
| fresh dump | `pcb dump --include-copper --out _after_final_retry.json` | exit 0；92 元件、**1353 线 / 57 过孔**（净增 +85 线 / 0 过孔；编辑器对共线段的拆分/合并导致与 145−64=81 的净差略有出入） |
| 终版 DRC | `pcb drc --json --timeout 120` → `_final_retry_drc.json` | exit 1（预期：仍有违规）；**106 Connection Error**、**Clearance 0** |

## 3. 应用网数

- 自检确认 **4 网**、0 共线重叠：`/B03_S04_MEMORIES/MEM_D6`、`/B03_S04_MEMORIES/MEM_NOE_INT`、`/B03_S04_MEMORIES/NCS_LUT0_LO`、`FC2_ADDR10`。
- dry-run 与正式应用均为 **4 网全部替换**（`replaceNets=4`），正式应用对账通过、0 mismatch、`reconciled=true`。
- 规划 report 中的第 5 网 `DATA3` 因几何不可达标记「留待用户处理」，**未纳入 plan、未触碰**。
- 离线复核终版 dump：4 个目标网全部有铜，长度与规划一致（MEM_D6 6623.1 / MEM_NOE_INT 11045.3 / NCS_LUT0_LO 4027.7 / FC2_ADDR10 3722.9 mil，合计 25418.9 mil）。其中 FC2_ADDR10 从 0 线增至 22 线，规划几何集合完全匹配；另两网因 EDA 在交点处拆段，dump 线段数（42 / 61）较规划（41 / 58）多 1 / 3 条，属编辑器原生行为，plan-apply 按长度对账已通过。

## 4. DRC 未连接点数

| 项目 | 应用前（基线） | 应用后（终版） | 变化 |
|---|---:|---:|---:|
| Connection Error 合计 | **92** | **106** | **+14** |
| ├ 信号网未连接点 | **18** | **32** | **+14** |
| │ ├ MEM_D6 | 5（4 泪滴） | 10（10 泪滴） | +5 |
| │ ├ MEM_NOE_INT | 3（3 泪滴） | 12（12 泪滴） | +9 |
| │ ├ NCS_LUT0_LO | 5（5 泪滴） | 8（8 泪滴） | +3 |
| │ ├ FC2_ADDR10 | 3（3 焊盘） | **0** | -3 |
| │ └ DATA3（未纳入 plan） | 2（2 焊盘） | 2（2 焊盘） | 0 |
| └ 电源网未连接点（GND 37 / +VLED 22 / +5V 15） | 74 | 74 | 0（按铁律不碰） |
| **Clearance Error** | **0** | **0** | 0 |
| 其他规则违规 | 0 | 0 | 0 |

- 三块目标网（MEM_D6 / MEM_NOE_INT / NCS_LUT0_LO）在基线中即**无焊盘级未连接报错**，其误差项全部是 teardrop 对象；应用后焊盘级仍全部连通，新增的 14 项均为 `objType=Teardrop` 的孤立泪滴（`e7xx/e8xx` 新对象 ID），属替换铜后旧/新泪滴残留的 DRC 伪连通项，不是目标网焊盘断线。
- DRC exit 1 由残余 Connection Error 所致，属预期；Clearance 始终为 0，**未触发铁律 4**。

## 5. 固定对象核对（铁律 4）

- 元件：前后均 **92** 个，`primitiveId` 集合一致，逐对象全字段（designator / device / layer / x / y / rotation / bbox / pads / locked）**0 处变化**，含排针 J20203 及全部 LED/Q/R/RP。
- 板框 `outline`（bbox 近似）前后**完全一致**；copperLayers 前后均为 6；layer 11 前后均 **0 个对象**，无任何走线/过孔变动。
- pours / poured / regions / fills 前后均为 0（未铺铜、未 pour-rebuild）。
- 离线逐对象对账：**除 4 个目标网外的全部网络铜对象逐项完全一致（0 处差异）**，与 plan-apply 的 `otherNetsIntact=true` 一致。
- 结论：**无排针 J / 板框(layer 11) / LED/Q/R/RP 被改动，无需回滚**。

## 6. 异常与说明

1. **终版信号未连接点数上升 18→32**：新增 14 项均为孤立 teardrop 对象（泪滴残留），非焊盘断线；目标网焊盘级未连接点已全部清零（FC2_ADDR10 3→0，其余三网基线即 0）。泪滴碎片的清理需另行授权，本代理按「最后一次尝试、不再追加操作」的指令未做额外改动。
2. 正式应用 stderr 出现 4 条 `staleRisk`（pcb.route.delete / pcb.via.create 后未 reload），为 plan-apply 写入过程的预期提示；已按手册 save → doc reload → fresh dump 取得权威回读，风险已消除。
3. 板框仍以 AABB 近似返回（非致命告警），与基线相同；本板未新增任何板框间距类违规，Clearance=0。
4. 全程 EDA 心跳正常、无断连/卡死，未启用铁律 5；未追加任何其他 PCB；未修改 config.inf。
5. 本次为 B03-3_MEMORY 的最后一次尝试，**无论上述泪滴伪连通项如何，均不再重试、不再回滚**（回滚条件 Clearance>0 / 固定对象变动均未触发）。

## 7. 证据路径（均在 `tools/routing_batch/applied/B03-3_MEMORY/`）

- `_selfcheck_fixed.txt`（plan_fixed 自检 RESULT: PASS）
- `_before_final_retry.json`（+ `.dump.stdout` / `.dump.err`，本轮备份，原 `_before.json` 保留）
- `_before_final_retry_drc.json` / `_before_final_retry_drc.err`（基线 DRC）
- `_dryrun_final_retry.log` / `_dryrun_final_retry.err`（dry-run 输出，exit 0）
- `_apply_final_retry.log` / `_apply_final_retry.err` / `_apply_final_retry.exit`（正式应用输出与退出码 0）
- `_save_final_retry.log` / `_save_final_retry.err`（saved=true）
- `_reload_final_retry.log` / `_reload_final_retry.err`（doc reload 成功）
- `_after_final_retry.json`（+ `.dump.stdout` / `.dump.err`，reload 后 fresh dump）
- `_final_retry_drc.json` / `_final_retry_drc.err`（终版 DRC）
- `_FINAL_RETRY_REPORT.md`（本报告；原 `_REPORT.md` 为首次失败记录，未覆盖）
