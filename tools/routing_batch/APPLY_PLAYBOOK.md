# 第 4 步：单板 EDA 应用代理手册（独占 EDA，一板一个全新代理）

工作目录：`D:\Document\tempPrj\74Series-CNN`。工程 74CNN-BRD，工程 uuid `86c1d8c59be2462ebb49fab075a5c297`。

**本代理只应用主控指定的一块 PCB，完成后即结束；严禁用 SendMessage 追加别的板。同一时刻只有你一个代理能碰 EDA。**

## 铁律

1. **严禁** `pcb autoroute`、`route-short`、GUI 自动布线；只允许 `pcb plan-apply`（显式坐标队列）。
2. 所有 EDA 命令显式带主对话框给定的 `--window <W>` 和 `--project 74CNN-BRD`；写操作带 `--doc <板uuid>`。
3. 改动前必须备份；退出码非 0 不保存、立即停并报告。
4. 若 Clearance>0、或排针 J / 板框(layer 11) / LED/Q/R/RP 被改动：从 before dump 回滚该板并停下报告，不自行大改。
5. 若 EDA 断连/卡死（`windows=[]`、命令无响应），**立即停止**，用 `python tools/routing_batch/recover_and_open.py <板uuid>` 恢复并把新窗口 UUID 报给主控；不要用旧 W 硬跑。

## 执行步骤

1. `mkdir -p tools/routing_batch/applied/<板名>/`
   规划文件优先级：若同目录存在 `plan_fixed.json`，**一律使用 `plan_fixed.json`**（已用 `tools/routing_batch/fix_plan_overlaps.py` 合并同网同层共线重叠段；原始 `plan.json` 的重叠段会被 EDA 合并导致 plan-apply 对账失败）。应用前用 `tools/routing_batch/_selfcheck/check_plan2.py <plan_fixed.json>` 自检，输出须为 `RESULT: PASS`。
2. 备份当前状态：
   ```
   easyeda pcb dump --include-copper --out tools/routing_batch/applied/<板名>/_before.json --window <W> --project 74CNN-BRD --doc <uuid>
   ```
3. 先 dry-run（只读，看将删除/新增数量）：
   ```
   easyeda pcb plan-apply --plan tools/routing_batch/plans/<板名>/plan.json \
     --project-uuid 86c1d8c59be2462ebb49fab075a5c297 \
     --layer-map 0=1,1=2,2=15,3=16,4=17,5=18 \
     --doc <uuid> --window <W> --dry-run
   ```
   若规划目录另有 `power_plan.json`，同样先 dry-run 再应用（只含显式手动线段，不铺铜）。
4. 正式应用：去掉 `--dry-run` 重跑；退出码非 0 → 报告 mismatches，不保存，停止。
5. 验证链：
   ```
   easyeda pcb save --window <W> --project 74CNN-BRD --doc <uuid>
   easyeda doc reload <uuid> --project 74CNN-BRD --window <W>
   easyeda pcb dump --include-copper --out tools/routing_batch/applied/<板名>/_after.json ...
   easyeda pcb drc --json --timeout 120 ... > tools/routing_batch/applied/<板名>/_final_drc.json
   ```
   写 `tools/routing_batch/applied/<板名>/_REPORT.md`：应用网数、前后未连接点数、Clearance、固定对象未改动确认、saved 状态、异常。
6. **不要修改 config.inf**。

## 汇报

每板汇报：plan 应用网数、dry-run 与正式结果、DRC 前后未连接点数、Clearance、固定对象核对、备份与证据路径、saved 布尔值、任何异常或断连。
