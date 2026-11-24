# B07-2_POOL2 plan-apply 应用报告

- 板名：B07-2_POOL2（EDA 文档名 PCB33），板 uuid：`000c8f570cc54920`
- 工程：74CNN-BRD，工程 uuid：`86c1d8c59be2462ebb49fab075a5c297`
- EDA 窗口：`279a74cc-15c7-4567-a465-2e3e2fbbbbb3`（全程有效，无断连/卡死）
- 规划文件：`tools/routing_batch/plans/B07-2_POOL2/plan_fixed.json`（未使用 plan.json）
- 应用前自检：`python -I tools/routing_batch/_selfcheck/check_plan2.py ...` -> `RESULT: PASS`（2 网，0 共线重叠）
- 铁律遵守：仅使用 `pcb plan-apply`，未使用 autoroute / route-short / GUI 自动布线；未修改 config.inf

## 应用网数
2 网：`LEDPWR_A`（4 条显式线段，Layer 0→EDA 1，width 10.0，0 过孔）、`RESET_N`（26 条显式线段，Layer 0/1→EDA 1/2，width 10.0，2 过孔）。dump 复核：LEDPWR_A 走线 0→4，RESET_N 走线 0→26、过孔 0→2；其余网铜箔计数零变化。

## dry-run 与正式结果
- dry-run：退出码 0，`ok=true, dryRun=true, reconciled=false`，删除线/过孔 0，新增线 30、过孔 2，`leftoverSweeps=0, otherNetsIntact=true`。mismatches 为 dry-run 下预期的 length/via-missing 提示（尚未改动铜箔），只读。
- 正式应用：退出码 0，`ok=true, dryRun=false, reconciled=true, passes=1`，删除线/过孔 0，新增线 30、过孔 2，`leftoverSweeps=0, otherNetsIntact=true`，无 mismatches 阻断。
- 应用后 stderr 出现 `staleRisk`（via.create 后引擎状态陈旧）提示，已通过后续 save + doc reload 消除，不影响结果。

## DRC 前后未连接点数与 Clearance
- 应用前：165 项，全部 `Connection Error`；信号未连接点 4（LEDPWR_A=2、RESET_N=2），电源网 +5V=24、+VLED=33、GND=104。Clearance 类 0。
- 应用后：161 项，全部 `Connection Error`；信号未连接点 0（两个目标网均清零），残余 161 项全部为预存电源网 +5V(24)/+VLED(33)/GND(104)。Clearance 类 0。
- 信号未连接点：4 → 0（delta -4）。残余项 objType 仅 `TH Pad`(98)、`SMD Pad`(63)，无 Teardrop/Via 特例需说明。
- Clearance：前后均为 0；无 Board Outline to Track/Via 违规，无需按 bbox 近似规则回退任何网。

## 固定对象核对（独立脚本）
`python -I tools/routing_batch/_selfcheck/verify_applied.py tools/routing_batch/applied/B07-2_POOL2 --applied-nets LEDPWR_A,RESET_N`
- 元件：142 → 142，hash `f32cd9f5557a892d` → `f32cd9f5557a892d` MATCH。
- 板框（outline）：3 → 3，hash `785f2eecddfcdf2c` → `785f2eecddfcdf2c` MATCH。
- 丝印：426 → 426，hash `becfef81bee02a80` → `becfef81bee02a80` MATCH。
- 目标网最终均归零；`RESULT: PASS`。
- 排针 J / 板框 layer 11 / LED/Q/R/RP 等固定对象均未改动。

## saved 与验证链
`saved=true`：`easyeda pcb save` 返回 ok=true（documentUuid=000c8f570cc54920），随后 `easyeda doc reload` 成功（saved → closed → reopened）；再 dump _after.json、DRC _final_drc.json。全程 W 未变、health 显示窗口在线。

## 异常
无。无 EDA 断连/卡死，无需 recover_and_open.py。无 Clearance 违规、无回滚、无重试。

## 备份与证据路径
- 应用前 dump：`tools/routing_batch/applied/B07-2_POOL2/_before.json`
- 基线 DRC：`tools/routing_batch/applied/B07-2_POOL2/_before_drc.json`
- dry-run 结果：`tools/routing_batch/applied/B07-2_POOL2/_dryrun_result.json`
- 正式应用结果：`tools/routing_batch/applied/B07-2_POOL2/_apply_result.json`
- 应用后 dump：`tools/routing_batch/applied/B07-2_POOL2/_after.json`
- 最终 DRC：`tools/routing_batch/applied/B07-2_POOL2/_final_drc.json`
- 独立复核日志：`tools/routing_batch/applied/B07-2_POOL2/_verify_applied.log`
