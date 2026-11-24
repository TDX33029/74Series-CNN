# B06-7_CONV2 plan-apply 应用报告

- 板名：B06-7_CONV2，板 uuid：`a2e6de1206f77143`
- 工程：74CNN-BRD，工程 uuid：`86c1d8c59be2462ebb49fab075a5c297`
- EDA 窗口：`279a74cc-15c7-4567-a465-2e3e2fbbbbb3`（全程有效，无断连/卡死）
- 规划文件：`tools/routing_batch/plans/B06-7_CONV2/plan_fixed.json`（未使用 plan.json）
- 项目自检：`check_plan2.py` -> `RESULT: PASS`（1 网，0 共线重叠）

## 应用网数
1 网：`/B06_S08_CONV2/C2_MX1_15`，12 条显式线段（Layer 0 -> EDA layer 1，width 10.0），0 过孔。

## dry-run 与正式结果
- dry-run：退出码 0，`ok=true, dryRun=true, reconciled=false`，删除 15 线、新增 12 线、删除/新增过孔均 0，`otherNetsIntact=true`。提示信息性 length mismatch（layer 1 expectedMil 1606.8；layer 17 actualMil 2110.7）。只读，未做改动。
- 正式应用：退出码 0，`ok=true, dryRun=false, reconciled=true, passes=1`，删除 15 线、新增 12 线、删除/新增过孔均 0，`leftoverSweeps=0`，`otherNetsIntact=true`。
- 应用后出现预期 staleRisk 提示（route.delete / line.create 后引擎状态陈旧），已通过 save + doc reload 消除；无 mismatches 阻断。

## DRC 前后未连接点数与 Clearance
- 应用前：136 项，全部为 `Connection Error`；Clearance 类 0；`clearance_like=0`。
- 应用后：134 项，全部为 `Connection Error`；Clearance 类 0；`clearance_like=0`。
- 目标网 `/B06_S08_CONV2/C2_MX1_15` 残余违规：0。
- 信号未连接点：2 -> 0（delta -2）。残余项 objType 仅 `TH Pad`、`SMD Pad`，无 Teardrop/Via 特例需说明。

## 固定对象核对
- 元件：96 -> 96，hash `43b4e78cb377e0b6` -> `43b4e78cb377e0b6` MATCH。
- 其中 J/Q/R/LED/RP 设计器 83 个，逐对象比对变更数 0。
- 板框（outline）：3 -> 3，hash `785f2eecddfcdf2c` -> `785f2eecddfcdf2c` MATCH；layer 11 对象 0 -> 0 完全一致。
- 丝印：288 -> 288，hash `390048db34dca241` -> `390048db34dca241` MATCH。
- 独立复核 `verify_applied.py` -> `RESULT: PASS`。

## 备份与证据路径
- 备份：applied/B06-7_CONV2/_before.json
- 基线 DRC：applied/B06-7_CONV2/_before_drc.json
- 应用后 dump：applied/B06-7_CONV2/_after.json
- 最终 DRC：applied/B06-7_CONV2/_final_drc.json
- 独立复核：python -I tools/routing_batch/_selfcheck/verify_applied.py tools/routing_batch/applied/B06-7_CONV2 -> RESULT: PASS

## saved
`saved=true`（easyeda pcb save 返回 ok=true，documentUuid=a2e6de1206f77143）；随后 `doc reload` 成功（saved → closed → reopened）。未修改 config.inf。

## 异常
无。无 EDA 断连/卡死，无需 recover_and_open.py。无 Clearance 违规，固定对象（排针 J / 板框 layer 11 / LED/Q/R/RP）均未被改动，无需回滚。
