# B05-1_POOL1 第 4 步 EDA 应用报告

- 板名：B05-1_POOL1，板 uuid `dac4249e06312b35`
- 工程：74CNN-BRD，工程 uuid `86c1d8c59be2462ebb49fab075a5c297`
- EDA 窗口 W：`f388944b-704a-43f8-8993-9f9c5edbb216`
- 执行时间：2026-11-24（daemon lastSeen 2026-11-24T03:49Z 起，save 于 03:56Z）
- 手册：`tools/routing_batch/APPLY_PLAYBOOK.md`

## 一、输入与自检

- 使用规划文件：**`tools/routing_batch/plans/B05-1_POOL1/plan_fixed.json`**（按要求强制使用，非 `plan.json`）。
- 应用前自检 `python -I tools/routing_batch/_selfcheck/check_plan2.py tools/routing_batch/plans/B05-1_POOL1/plan_fixed.json`：
  - 网数 9，共线重叠段 **0**，`RESULT: PASS`。
- 计划网（9）：`$2N905`、`$2N953`、`$2N965`、`$2N986`、`/B05_S05_POOL1/D_INIT`、`/B05_S05_POOL1/D_RUN`、`/B05_S05_POOL1/NMEM_DONE`、`/B05_S05_POOL1/RUN`、`/B05_S05_POOL1/S_RD`。
- 规划 report 中标记「留待用户处理」的 3 网：`$2N899`、`$2N911`、`$2N947`（另 3 个电源网 GND/+5V/+VLED 亦交用户手动处理，`power_plan.json` 不存在）。

## 二、执行链与退出码

| 步骤 | 命令要点 | 退出码 | 结果 |
|---|---|---|---|
| 备份 before dump | `pcb dump --include-copper --out _before.json --doc dac4249e06312b35` | 0 | 158 components，outline=bbox |
| 基线 DRC（只读，用于前后对比） | `pcb drc --json --timeout 120` | 1（仅表示存在 violation） | 261 violations |
| dry-run | `pcb plan-apply --plan plan_fixed.json --project-uuid 86c1... --layer-map 0=1,1=2,2=15,3=16,4=17,5=18 --dry-run` | 0 | ok:true, replaceNets=9, linesCreated=148, viasCreated=11, linesDeleted=4, otherNetsIntact:true |
| 正式 plan-apply | 同上去掉 `--dry-run` | 0 | ok:true, **reconciled:true**, passes=1, linesDeleted=4, viasDeleted=0, linesCreated=148, viasCreated=11, leftoverSweeps=0, otherNetsIntact:true，**无 mismatches** |
| save | `pcb save --doc dac4249e06312b35` | 0 | **saved:true**，context documentUuid=dac4249e06312b35 |
| doc reload | `doc reload dac4249e06312b35` | 0 | saved → closed → reopened 成功 |
| fresh dump | `pcb dump --include-copper --out _after.json` | 0 | 158 components，outline=bbox |
| 最终 DRC | `pcb drc --json --timeout 120` | 1（仅表示存在 violation） | 237 violations |

- `plan-apply --layer-map` 显式传入 `0=1,1=2,2=15,3=16,4=17,5=18`。
- 全程未运行 `pcb autoroute` / `route-short` / GUI 自动布线，未修改 `config.inf`。
- 无 EDA 断连或卡死；窗口 W 在全程可路由，无需 `recover_and_open.py`。
- 正式 plan-apply 一次成功（退出码 0、reconciled:true），未触发重试/回滚。

## 三、DRC 前后对比

| 指标 | 应用前 | 应用后 | 变化 |
|---|---:|---:|---:|
| 未连接点（Connection Error） | **261** | **237** | **-24** |
| Clearance 类违规 | **0** | **0** | 0 |
| 其它违规类型 | 0 | 0 | 0 |

- 9 个应用网的未连接点全部归零：S_RD 5→0、RUN 4→0、D_INIT 3→0、$2N905/$2N953/$2N965/$2N986/D_RUN/NMEM_DONE 各 2→0（合计 -24）。
- 剩余 6 个未连接网：
  - `$2N899`、`$2N911`、`$2N947`（各 2 点）—— 已在规划 `plans/B05-1_POOL1/report.md` 第三节明确标记「留待用户处理」（焊盘被封闭连通域隔离，Clearance 约束下无合法通路）。
  - `GND` 155、`+5V` 43、`+VLED` 33 —— 电源网，规划 report 第四节明确交用户在 GUI 手动处理（未布线、未铺铜）。
- 前后 DRC `counts` 均只含 `Connection Error`，无 Board Outline to Track 或任何 Clearance 违规，未触发回滚条件。

## 四、固定对象零变动核对

对 `_before.json` 与 `_after.json` 做规范化（sort_keys）SHA-256 比对：

| 对象 | before SHA256(前16) | after SHA256(前16) | 数量 | 一致 |
|---|---|---|---|---|
| components（器件，含 J/LED/Q/R/RP） | 6bb4c737a018e95f | 6bb4c737a018e95f | 158 | 是 |
| outline（板框 layer 11） | 64ae964a10db9dc0 | 64ae964a10db9dc0 | 1 | 是 |
| silk | 98be55289915db55 | 98be55289915db55 | 475 | 是 |

- 逐 primitiveId 比对：component id 集合相同，**变更器件数 = 0**。
- 板框 bbox 前后完全一致：`minX=-5, minY=-3233.3465, maxX=3942.0079, maxY=5`。
- 铜箔变化仅限目标网：`copper.lines` 2431 → 2578，`copper.vias` 173 → 184（新增 11 via 与规划一致）；plan-apply 自报 `otherNetsIntact:true`。

## 五、验收结论

- ✅ 应用网数：**9**（plan_fixed.json 全部网）
- ✅ 信号网未连接点数下降：261 → 237（-24），9 个应用网全部连通
- ✅ 剩余未连接网均已在规划 report 标记「留待用户处理」
- ✅ Clearance = **0**（含 Board Outline to Track 为 0）
- ✅ 固定对象零变动（J / board outline / LED / Q / R / RP 全部未改）
- ✅ saved = **true**
- ✅ 无异常、无断连、无回滚

## 六、证据路径（相对工作目录 `D:\Document\tempPrj\74Series-CNN`）

- `tools/routing_batch/applied/B05-1_POOL1/_before.json`（备份，含 `.capture.json`）
- `tools/routing_batch/applied/B05-1_POOL1/_before_drc.json`（基线 DRC）
- `tools/routing_batch/applied/B05-1_POOL1/_dryrun.log`
- `tools/routing_batch/applied/B05-1_POOL1/_apply.log`（正式 apply 输出）
- `tools/routing_batch/applied/B05-1_POOL1/_save.log`
- `tools/routing_batch/applied/B05-1_POOL1/_reload.log`
- `tools/routing_batch/applied/B05-1_POOL1/_after.json`（fresh dump，含 `.capture.json`）
- `tools/routing_batch/applied/B05-1_POOL1/_after_dump.log`
- `tools/routing_batch/applied/B05-1_POOL1/_final_drc.json`（最终 DRC）
- `tools/routing_batch/applied/B05-1_POOL1/_REPORT.md`（本文件）
