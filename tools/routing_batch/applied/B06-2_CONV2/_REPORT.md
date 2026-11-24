# B06-2_CONV2 — plan-apply 失败报告（未保存）

- 板名：B06-2_CONV2（EDA 文档 PCB86）
- 板 uuid：`b4821cc3c9ac1c41`
- 工程：74CNN-BRD，工程 uuid `86c1d8c59be2462ebb49fab075a5c297`
- EDA 窗口 W：`f388944b-704a-43f8-8993-9f9c5edbb216`（全程未变）
- 执行时间：2026-11-24（本地 12:28 备份 → 12:29 正式应用启动 → 约 13:17 失败返回）

## 规划与自检
- 使用文件：`tools/routing_batch/plans/B06-2_CONV2/plan_fixed.json`（未使用 plan.json）
- 自检命令：`python -I tools/routing_batch/_selfcheck/check_plan2.py tools/routing_batch/plans/B06-2_CONV2/plan_fixed.json`
- 自检结果：`RESULT: PASS`，共 64 网，共线重叠 0 对
- 规划目录无 `power_plan.json`

## dry-run（只读）
- 退出码：**0**，`ok=true`, `dryRun=true`, `reconciled=false`（dry-run 不 reconcile，属预期）
- replaceNets=64；预计 linesCreated=1857、viasCreated=294；linesDeleted=0、viasDeleted=0
- `otherNetsIntact=true`；mismatches=544（应用前的 via-missing / length，属预期差异清单）

## 正式 plan-apply（失败）
- 命令：去掉 `--dry-run` 的同参数命令，单一后台进程，未中断、未重复启动
- **实际命令退出码：1**（记录在 `_apply.exit`；后台 shell 的 0 仅来自随后写退出码的 echo）
- 结果：`ok=false`, `dryRun=false`, `reconciled=false`, `passes=1`
- `linesCreated=685 / 1857`，`viasCreated=0 / 294`，`linesDeleted=0`，`viasDeleted=0`
- `otherNetsIntact=true`
- `mismatches=544`（全部 64 网）：`via-missing` 294 条、`length` 250 条
- 直接原因（日志原文）：
  - `⚠ pcb.line.create got no answer within 18000ms; write state is UNKNOWN (it may still land) — read back before any retry`
  - `pcb.line.create: DISPATCH_FAILED: connector did not respond context deadline exceeded`
- 结论：大批量逐对象写入过程中连接器单动作超时，写入状态未知，对账未通过。

## 备份与前置基线
- 备份 dump：`_before.json`（108 个器件；板框为 AABB 近似，连接器报告 outline 格式异常，属只读退化警告）
- 基线 DRC：`_before_drc.json` → total=513（全部 Connection Error）
  - 信号未连接点（排除 GND/+5V/+VLED）：**376**
  - Clearance 类违规：**0**

## 验证链（按铁律未执行）
- 正式应用退出码非 0 → **未执行** save / reload / after dump / final DRC / verify_applied
- **saved = false**（未发出任何 save 命令）
- 最终 DRC 前后未连接点数、Clearance、固定对象核对：**N/A（本次未产生有效应用结果）**
- 应用网是否归零：**否**（685/1857 线、0/294 过孔，mismatches 544 覆盖全部 64 网）
- 固定对象核对：apply 自身报告 `otherNetsIntact=true`；J / 板框(layer 11) / LED/Q/R/RP 的哈希比对未执行（无 after dump）。持久化文件未被保存；实时编辑器内可能残留部分未保存铜皮，需主控决定处置。

## 连接状态（铁律 5 判定）
- 失败后 `easyeda health`：status=found，connector ok，窗口数=1，W=`f388944b-704a-43f8-8993-9f9c5edbb216` 仍在，lastSeen=2026-11-24T05:17:16Z，前台文档=`b4821cc3c9ac1c41`
- **未断连、未出现 windows=[]，无需 recover_and_open.py，无需上报新窗口 UUID**

## 异常与建议
- 异常：连接器在 `pcb.line.create` 上 18s 单动作超时（DISPATCH_FAILED / context deadline exceeded），写入状态 UNKNOWN。
- 建议主控：不要保存当前实时状态；先决定是否从 `_before.json` 恢复/重载该板，再考虑分批或提高连接器超时后重试；本次不自行大改或回滚。
- 未修改 config.inf；未使用 autoroute / route-short / GUI 自动布线。

## 证据路径（均相对工作目录 `D:\Document\tempPrj\74Series-CNN`）
- `tools/routing_batch/applied/B06-2_CONV2/_before.json`
- `tools/routing_batch/applied/B06-2_CONV2/_before_drc.json`
- `tools/routing_batch/applied/B06-2_CONV2/_dryrun.log`
- `tools/routing_batch/applied/B06-2_CONV2/_apply.log`
- `tools/routing_batch/applied/B06-2_CONV2/_apply.exit`（内容 1）
- `tools/routing_batch/applied/B06-2_CONV2/_health_after_fail.log`
