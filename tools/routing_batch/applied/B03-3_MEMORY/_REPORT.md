# B03-3_MEMORY 第 4 步 EDA 应用报告（失败／中止，未保存）

- 板名：B03-3_MEMORY（uuid `7ce97899ea288f46`，工程中显示为 PCB13）
- 工程：74CNN-BRD（uuid `86c1d8c59be2462ebb49fab075a5c297`）
- 工作目录：`D:\Document\tempPrj\74Series-CNN`
- EDA 窗口：`36fc9ca0-bd1d-41fa-977e-35bbf7a7fe2c`（全程未变；恢复脚本判定 EDA 未卡死）
- 执行时间：2026-11-24
- 结论：**正式 plan-apply 退出码非 0，按铁律 3 立即停止、未保存、未回滚自行动作，上报主控等待指示。本板未达验收条件。**

## 1. 执行链与退出码

| 步骤 | 命令要点 | 结果 |
|---|---|---|
| 备份 | `pcb dump --include-copper --out _before.json --doc 7ce97899ea288f46` | exit 0，92 元件，copper 1268 线 / 57 过孔；板框 AABB 近似告警（非致命） |
| 基线 DRC | `pcb drc --json --timeout 120` → `_before_drc.json` | exit 1（预期：仍有违规），92 条 Connection Error，Clearance=0 |
| dry-run | `plan-apply --plan ... --layer-map 0=1,1=2,2=15,3=16,4=17,5=18 --dry-run` | ✅ exit 0，`linesCreated=152`、`viasCreated=5`、`linesDeleted=64`、`viasDeleted=5`、`otherNetsIntact=true`；length/via mismatch 为应用前预期 |
| 正式应用 | 同上去掉 `--dry-run` | ❌ **exit 1**：`ok=false`、`reconciled=false`、`passes=1`、仅 `linesCreated=33`、`viasCreated=0`，`linesDeleted=64`、`viasDeleted=5`，随后报 `pcb.line.create: --doc guard: document.current failed: connector did not respond — context deadline exceeded` |
| 保存 | `pcb save` | **未执行**（铁律 3：退出码非 0 不保存） |
| 重载 / fresh dump / 最终 DRC | — | **未执行**（链路在正式应用处中止） |

> 所有 EDA 命令均显式带 `--window 36fc9ca0-...`、`--project 74CNN-BRD`，写操作带 `--doc 7ce97899ea288f46`；plan-apply 显式传 `--project-uuid 86c1d8c...` 与完整 `--layer-map 0=1,1=2,2=15,3=16,4=17,5=18`（已覆盖 CLI 默认漏内层问题）。

## 2. 失败详情

- 正式应用开始后先按计划删除了 4 个目标网的既有铜（64 线 + 5 过孔），并开始按显式坐标重建；在建立第 34 条线时 `--doc` 守卫的 `document.current` 调用出现 `connector did not respond — context deadline exceeded`，命令以 exit 1 中止。
- 结果：`reconciled=false`、`ok=false`；仅 33/152 条规划线被写入，5 个规划过孔一个都未写入。plan 报告中的 mismatch 列表与 dry-run 一致（均为应用前预期），**真实失败原因为连接器超时，非规划几何/网表不匹配**。
- 退出 0 的 dry-run 与退出 1 的正式应用对比表明：规划文件本身有效、`otherNetsIntact=true`，失败发生在写入阶段的 EDA 连接层。

## 3. 恢复与窗口状态

- 按主控指令执行 `python tools/routing_batch/recover_and_open.py 7ce97899ea288f46`（日志 `_recovery.log`）。
- 脚本判定：`=== EDA 卡死检测 === 判定: 正常 - health ok windows=['36fc9ca0-...']`，`当前 lceda-pro 进程数: 6`，**`EDA 未卡死,不执行恢复`**。
- 因此**未产生新窗口 UUID**：`FINAL_W 36fc9ca0-bd1d-41fa-977e-35bbf7a7fe2c`（与旧 W 相同）。脚本随后执行 `project open --allow-discard-unsaved` 与 `doc open 7ce97899ea288f46`，均成功。
- 结论：本次为主控指令中的「断连/卡死」触发恢复流程，但实际未检测到卡死；窗口未变，无新 W 需上报。

## 4. 当前板状态（诊断，只读）

- 恢复后只读诊断 dump（`_diag_after_failed_apply.json`，stderr 仍持续报 `staleRisk: PCB was mutated by pcb.line.create since the last reload`）：
  - copper **1237 线 / 52 过孔**；备份基线为 **1268 线 / 57 过孔**。
  - 差值 −31 线 / −5 过孔 = 正式应用失败留下的**未完成中间态**（删 64 + 建 33 = −31；删 5 + 建 0 = −5）。
- 该中间态只存在于编辑器/连接器内存中；**未执行 `pcb save`，磁盘上的板文件未被本次写入**。
- 由于 `doc reload` 会先 save（手册所述「save + close + reopen」），会固化坏状态，故**未执行 reload**。
- 交接提示：任何后续重试前，需要以丢弃未保存改动的方式重开该板（例如新会话/强制恢复），清除该中间态后，再从 `_before.json` 基线重新开始。

## 5. 验收项核对（均未达/未测）

| 验收项 | 状态 |
|---|---|
| 应用网数 | 规划 4 网（DATA3 依 report 留待用户处理，属预期），但实际仅部分写入即中止，**未完成** |
| DRC 前后未连接点数 | 基线 18（信号 18：MEM_D6 5 / NCS_LUT0_LO 5 / MEM_NOE_INT 3 / FC2_ADDR10 3 / DATA3 2；电源 74）；应用后**未测**（未保存、未跑终版 DRC） |
| Clearance | 基线 0；终版**未测**；未触发回滚条件（失败原因为连接器超时） |
| 固定对象零变动 | 未做终版逐对象比对；dry-run `otherNetsIntact=true`，但正式应用未完成，**不予确认** |
| saved | **false（未执行 save）** |

## 6. 异常

- **连接器超时**：正式应用写入中途 `document.current` 无响应（`context deadline exceeded`），导致 plan-apply exit 1；恢复脚本判定 EDA 实际未卡死，窗口未变。
- **残留脏状态**：编辑器内铜箔为失败应用的中间态（1237 线 / 52 过孔），未保存；后续重试前必须丢弃。
- **回滚条件**：Clearance 未出现 >0、固定对象未发现变动，故未触发铁律 4 回滚；但退出码非 0 已触发铁律 3 停止。
- 未使用 autoroute / route-short / GUI 自动布线；未修改 config.inf；未铺铜。

## 7. 证据路径

- 备份：`tools/routing_batch/applied/B03-3_MEMORY/_before.json`（+ `.capture.json`）
- 基线 DRC：`tools/routing_batch/applied/B03-3_MEMORY/_before_drc.json`（stderr `_before_drc.err`）
- dry-run 日志：`tools/routing_batch/applied/B03-3_MEMORY/_dryrun.log`
- 正式应用日志（失败）：`tools/routing_batch/applied/B03-3_MEMORY/_apply.log`
- 恢复日志：`tools/routing_batch/applied/B03-3_MEMORY/_recovery.log`
- 失败后诊断 dump：`tools/routing_batch/applied/B03-3_MEMORY/_diag_after_failed_apply.json`（+ `.capture.json`）
- 规划报告：`tools/routing_batch/plans/B03-3_MEMORY/report.md`
- 本报告：`tools/routing_batch/applied/B03-3_MEMORY/_REPORT.md`
