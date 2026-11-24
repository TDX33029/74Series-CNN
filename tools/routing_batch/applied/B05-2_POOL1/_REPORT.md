# B05-2_POOL1 plan-apply 报告

- 板：B05-2_POOL1，doc uuid `36b476940e3fda9d`
- 工程：74CNN-BRD，uuid `86c1d8c59be2462ebb49fab075a5c297`
- 窗口：`f388944b-704a-43f8-8993-9f9c5edbb216`（执行前后均在线、健康；无断连）
- 规划文件：`tools/routing_batch/plans/B05-2_POOL1/plan_fixed.json`（未使用 plan.json；本目录无 power_plan.json）
- layer-map：`0=1,1=2,2=15,3=16,4=17,5=18`

## 结果摘要

| 项目 | 结果 |
|---|---|
| plan 应用网数 | 1（POOL1_IN_ADDR8） |
| 自检 | `RESULT: PASS`（1 网，0 共线重叠，退出 0） |
| dry-run | ok=true，退出 0；删 5 线 / 建 9 线 + 1 过孔；otherNetsIntact=true |
| 正式应用 | ok=true，reconciled=true，passes=1，退出 0；删 5 线 / 建 9 线 + 1 过孔；otherNetsIntact=true |
| saved | **true**（easyeda pcb save 返回 `saved:true`，退出 0） |
| 固定对象核对 | 全部未改动（见下） |
| Clearance | before 0 / after 0 |
| 信号未连接点（排除 GND/+5V/+VLED） | before 2 → after 0 |
| 应用网 POOL1_IN_ADDR8 未连接点 | before 2 → after 0 |
| 异常/断连 | 无断连；详见“异常与说明” |

## 验证链执行记录

1. 备份目录已建立；`_before.json` 备份成功（142 器件，outline=bbox，退出 0）。
2. 基线 DRC：`_before_drc.json`，passed=false，total=163（全部 Connection Error）；退出 1 为 passed:false 的预期行为，非执行失败。
3. dry-run：退出 0，`ok:true`；mismatches（via-missing / layer 长度差异）为应用前预期差异。目录内无 power_plan.json，故无第二次应用。
4. 正式应用：退出 0，`ok:true`、`reconciled:true`、`otherNetsIntact:true`、`leftoverSweeps=0`。
5. 验证：`pcb save`（saved=true，seq 6721）→ `doc reload`（saved→closed→reopened，退出 0）→ `_after.json`（142 器件）→ 最终 DRC（`_final_drc.json`，passed=false，total=161，退出 1 为预期）。

## DRC 独立复核

按 net 统计（排除 GND/+5V/+VLED 后即为信号网）：

| net | before | after |
|---|---|---|
| GND | 104 | 104 |
| +VLED | 33 | 33 |
| +5V | 24 | 24 |
| POOL1_IN_ADDR8 | 2 | 0 |
| **合计** | **163** | **161** |

- 信号未连接点（排除 GND/+5V/+VLED）：2 → 0
- 应用网 POOL1_IN_ADDR8：2 → 0（已归零）
- Clearance 违规：0 → 0
- 规则集合仅 `Connection Error`，无 Clearance 类规则触发。

## 固定对象核对（sort_keys SHA-256，before vs after）

| 对象 | before | after | 一致 |
|---|---|---|---|
| components | d4a1560ed599638f12db5d86a52fb857b615e7fad0d1b44732112a0317b13b5d | 同左 | 是 |
| outline | 785f2eecddfcdf2cbf0a0d8ce8fc551fffc6fa8611bf2d27c373954e8b099bc5 | 同左 | 是 |
| silk | ce6dd5b062d3445c27cea4c0b6d652734478f179c50caa5d202bc55b381db1b4 | 同左 | 是 |

- 器件前缀计数 before/after 完全一致：J=1、LED=31、LEDP=1、Q=31、R=62、RP=1、U=15（共 142）。
- 逐器件 ref 集合一致，变更器件数 = 0。排针 J、LED/Q/R/RP、板框均零改动。
- DRC 规则表（clearanceMil=5.98 等）before/after 完全一致。
- 铜箔独立复核：仅 POOL1_IN_ADDR8 变更（lines 5→9，vias 0→1）；其余网铜箔零变动；routedLines 1413→1417，vias 110→111；pours/poured/regions/fills 均为 0 且未变。

## 异常与说明

- EDA 全程连接正常，窗口 `f388944b-704a-43f8-8993-9f9c5edbb216` 未断连，未触发恢复流程。
- 正式应用时出现 4 条 `staleRisk` 警告（因本轮 pcb.route.delete / pcb.via.create 后尚未 reload）；已按手册在应用后执行 save + doc reload，readback 一致，非错误。
- 两次 DRC 退出码为 1、passed=false，原因是板上仍有 161 处 GND/+VLED/+5V 电源网未连接点（本板为分板流程的中间状态），与本应用网无关；应用网未连接点已归零，无 Clearance 违规。
- 板框 dump 为 AABB 近似（connector 报告 `outline format unexpected-start:R`），此为应用前既有的只读降级，before/after 完全一致，非本轮引入。
- 未修改 config.inf；未使用 autoroute / route-short / GUI 自动布线。

## 证据路径（均相对工程根 D:\Document\tempPrj\74Series-CNN）

- 备份：`tools/routing_batch/applied/B05-2_POOL1/_before.json`
- 基线 DRC：`tools/routing_batch/applied/B05-2_POOL1/_before_drc.json`
- dry-run 日志：`tools/routing_batch/applied/B05-2_POOL1/_dryrun.log`
- 应用日志：`tools/routing_batch/applied/B05-2_POOL1/_apply.log`
- 保存日志：`tools/routing_batch/applied/B05-2_POOL1/_save.log`
- 重载日志：`tools/routing_batch/applied/B05-2_POOL1/_reload.log`
- 读回 dump：`tools/routing_batch/applied/B05-2_POOL1/_after.json`
- 最终 DRC：`tools/routing_batch/applied/B05-2_POOL1/_final_drc.json`
- 核对日志：`_integrity_check.log`、`_copper_check.log`（同目录）
- 本报告：`tools/routing_batch/applied/B05-2_POOL1/_REPORT.md`
