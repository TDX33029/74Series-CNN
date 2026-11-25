# B12-1_HOSTIO 布线应用报告

- 工程：74CNN-BRD (uuid `86c1d8c59be2462ebb49fab075a5c297`)
- 板：B12-1_HOSTIO (uuid `82016c92d0eb15b6`)
- 窗口：`c2ad79aa-a451-4c37-977b-97402420e222`
- 规划文件：`tools/routing_batch/plans/B12-1_HOSTIO/plan_fixed.json`

## 执行结果

1. `check_plan2.py plan_fixed.json`：**RESULT: PASS**（3 网，0 组共线重叠；H_MEM_SEL4 25 线/2 过孔，LOAD_EN 32 线/4 过孔，MEM_SEL3 26 线/0 过孔）。
2. 备份：`_before.json` (`_before.json.capture.json`)、`_before_drc.json`。
3. dry-run：`ok=true, dryRun=true, reconciled=false`；将删 23 线/3 过孔，建 83 线/6 过孔，`otherNetsIntact=true`（预期 mismatch 仅为当前铜与目标差异）。
4. 正式应用：`ok=true, dryRun=false, reconciled=true, passes=1`；实测删 23 线/3 过孔、建 83 线/6 过孔、`leftoverSweeps=0`、`otherNetsIntact=true`，退出码 0。仅 `pcb plan-apply`，未使用 autoroute / route-short / GUI。
5. 验证链：`pcb save` 返回 `saved: true`（布尔）；`doc reload 82016c92d0eb15b6` 成功（saved → closed → reopened）；`_after.json`、`_final_drc.json` 已生成。

## DRC 对比

| 项目 | before | final |
|---|---|---|
| DRC total / passed | 139 / false | 136 / false |
| Connection Error | 139 | 136 |
| Clearance 类违规 | 0 | 0 |
| copperLayers | 6 | 6 |

信号网未连接点（排除 GND/+5V/+VLED）：**20 → 17（delta -3）**。

| 信号网 | before | final |
|---|---|---|
| /B12_S10_TOP_IO/H_MEM_SEL4 | 9 | 4 |
| LOAD_EN | 8 | 2 |
| MEM_SEL3 | 3 | 11 |

电源网未连接点未变化：GND 74、+5V 23、+VLED 22。

Clearance = 0，无 Clearance message（无需回退）。残余项全部为 Connection Error；全部 17 条 final message：

- `/B12_S10_TOP_IO/H_MEM_SEL4`：`e172`、`e223`、`e171`、`e518` is disconnected from other objects of the same network
- `LOAD_EN`：`e466`、`e544` is disconnected from other objects of the same network
- `MEM_SEL3`：`e398`、`e404`、`e406`、`e405`、`e531`、`e397`、`e410`、`e354`、`e412`、`e409`、`e399` is disconnected from other objects of the same network

DRC 的 counts 仅有 `Connection Error`，无 Teardrop / Via / Clearance 类违规；残余为焊盘未接入，不作特例重试声明，按异常上报主控。

## 固定对象核对

独立复核：`python -I tools/routing_batch/_selfcheck/verify_applied.py tools/routing_batch/applied/B12-1_HOSTIO` → **RESULT: PASS**

- components：125 → 125，SHA256(16) `37999914d052941a` → `37999914d052941a` MATCH（含全部 J / LED / Q / R / RP 器件，位号与几何未变）
- outline（板框 layer 11）：3 → 3，SHA256(16) `785f2eecddfcdf2c` → `785f2eecddfcdf2c` MATCH
- silk：375 → 375，SHA256(16) `60142a85e6bf92d1` → `60142a85e6bf92d1` MATCH

`pcb plan-apply` 报告 `otherNetsIntact: true`，非计划网铜保持不变。未修改 `config.inf`。

## 回读铜对账

after dump：plan 三网共 82 条线（H_MEM_SEL4 25、LOAD_EN 31、MEM_SEL3 26）+ 6 个过孔（H_MEM_SEL4 2、LOAD_EN 4）；LOAD_EN 少 1 条线为编辑器合并同网共线线段所致，应用时已由 plan-apply 对账通过（`reconciled=true`）。总铜线 798 → 857，过孔 60 → 63；铜层 6 不变。

## 异常与证据

- 应用期间出现 `staleRisk` 提示（route.delete / via.create 后未 reload 的常规提示）；按流程 save → reload → fresh dump → DRC 后证据有效，未发生断连、18s 超时、CLI 被杀或 100% 降级。
- 未发生非超时 `reconciled=false`，未使用 force-recover。
- saved：true。
- 证据路径：`tools/routing_batch/applied/B12-1_HOSTIO/` 下 `_before.json`、`_before.json.capture.json`、`_before_drc.json`、`_dryrun.log`、`_apply.log`、`_save.log`、`_reload.log`、`_after_dump.stdout`、`_after.json`、`_after.json.capture.json`、`_final_drc.json`、`_final_drc.stderr`、`_verify.log`、`_REPORT.md`。
