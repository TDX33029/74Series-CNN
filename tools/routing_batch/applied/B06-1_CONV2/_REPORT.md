# B06-1_CONV2 布线应用报告

- 板：B06-1_CONV2，uuid `1065a48992fe514e`
- 工程：74CNN-BRD，uuid `86c1d8c59be2462ebb49fab075a5c297`
- 窗口：`f388944b-704a-43f8-8993-9f9c5edbb216`（全程显式 `--window` / `--project`；写操作带 `--doc`）
- 规划文件：`tools/routing_batch/plans/B06-1_CONV2/plan_fixed.json`（未使用 plan.json）

## 自检
```
python -I tools/routing_batch/_selfcheck/check_plan2.py tools/routing_batch/plans/B06-1_CONV2/plan_fixed.json
```
`RESULT: PASS`；25 网，0 共线重叠对。

## 应用网数
**25 网**（全部来自 plan_fixed.json）：C2_A3_3、C2_B2_3、C2_B2_4、C2_B2_D3、C2_B2_D4、C2_B2_D5、C2_P4_8、C2_P4_9、C2_S34_4/5/6/7/8/9/10/11/12/13/15/16、C2_S34_C0/C1/C2/C4、C2_S34_X1。
规划目录内无 `power_plan.json`，故无额外电源规划应用。

## dry-run 与正式结果
- dry-run（只读）：退出码 0，`ok:true`, `dryRun:true`。删除 18 线 / 2 过孔；新增 838 线 / 88 过孔。输出含 `mismatches`（via-extra/via-missing/length），这是尚未写入时的预期差值。
- 正式应用（去掉 `--dry-run`）：**退出码 0**，`ok:true`, `dryRun:false`, `reconciled:true`, `passes:1`, `otherNetsIntact:true`, `leftoverSweeps:0`；同样为删除 18 线 / 2 过孔、新增 838 线 / 88 过孔。无 mismatches。
- 未使用 autoroute / route-short / GUI 自动布线；仅用 `pcb plan-apply` 显式坐标队列。

## DRC 对比（原生 `pcb drc --json --timeout 120`，退出码 1 = 存在违例，输出有效 JSON）
| 项 | 应用前 | 应用后 |
|---|---|---|
| 总违例数 | 204 | 155 |
| Connection Error | 204 | 155 |
| **信号未连接点（排除 GND/+5V/+VLED）** | **66** | **17** |
| GND | 79 | 79（未变） |
| +5V | 37 | 37（未变） |
| +VLED | 22 | 22（未变） |
| **Clearance** | **0** | **0** |

应用网归零核对：25 个应用网中 **24 个信号未连接点归零**。
- 未归零项 `/B06_S08_CONV2/C2_A3_3`：2 → **8**。新增的 8 项全部是 Teardrop(7) + Via(1)（`e726/e728/e204/e723/e718/e720/e719/e1063`），**没有任何焊盘（TH/SMD Pad）未连接**。几何复核：该网 74 线 + 8 过孔 + 4 焊盘经端点连通性检查构成 **1 个连通分量**，所有过孔两侧层均有走线接入，电气上完整连接；判定为 EDA 泪滴/过孔对象的 DRC 计数假象，非断线。已如实记录，未擅自改线。
- 剩余信号未连接点属于规划外的 3 个网，保持原状（不在 plan_fixed.json 的 25 网内，预期保留）：C2_B2_2=5、C2_P4_10=2、C2_S34_14=2（合计 9）。17 = 8 + 9。

## 固定对象核对（before/after dump，sort_keys SHA-256）
| 对象 | before | after | 结果 |
|---|---|---|---|
| components | `a47894b9e462007a4ab1afbfcc8f2ac1d5c6d69238b3c826d2b3828c449b9e92` | 同 | 完全一致 |
| outline（layer 11 板框） | `64ae964a10db9dc005b93fc21b5024440cd36b1f529305b59ebff1185d4222ae` | 同 | 完全一致 |
| silk | `e54889226f215ac9d137a67cea6238ac998075caa30c616e6f5b5975b95f1224` | 同 | 完全一致 |

components 内位号统计前后一致：J=1、LED=20、LEDP=1、Q=20、R=40、RP=1、U=26（109 个器件）。
**排针 J / 板框(layer 11) / LED/Q/R/RP 均未被改动；Clearance=0。铁律 3 的回滚条件未触发。**

## 保存与重载
- `pcb save`：`saved: **true**`（req_18994，ok:true）。
- `doc reload 1065a48992fe514e`：✓ reloaded pcb（saved → closed → reopened），退出码 0。
- 保存/重载后重新 dump 与 DRC，读数均为新鲜回读。

## 证据路径（相对工作目录 D:\Document\tempPrj\74Series-CNN）
备份与 DRC：
- `tools/routing_batch/applied/B06-1_CONV2/_before.json`
- `tools/routing_batch/applied/B06-1_CONV2/_before_drc.json`、`_before_drc.err`
应用日志：
- `tools/routing_batch/applied/B06-1_CONV2/_dryrun.log`
- `tools/routing_batch/applied/B06-1_CONV2/_apply.log`
验证：
- `tools/routing_batch/applied/B06-1_CONV2/_save.log`
- `tools/routing_batch/applied/B06-1_CONV2/_reload.log`
- `tools/routing_batch/applied/B06-1_CONV2/_after.json`、`_after_dump.log`
- `tools/routing_batch/applied/B06-1_CONV2/_final_drc.json`、`_final_drc.err`

## 异常与断连
- **无 EDA 断连/卡死**：health 全程可查到该窗口；未触发 recover_and_open.py；未使用旧窗口硬跑。
- 正式应用因 838 线 + 88 过孔为逐对象写入，耗时约 17 分钟（12:04→12:21），后台任务最终退出码 0；期间无窗口丢失。
- 应用/回读过程中出现 `staleRisk` 提示（route.delete / via.create 后 engine 状态可能 stale）；已按规范执行 save → doc reload → 重新 dump/DRC，读取为新鲜状态。
- DRC 命令退出码 1 是"存在违例"的正常语义，输出 JSON 有效，已据此统计。
- 未修改 `config.inf`；未执行任何自动布线。
