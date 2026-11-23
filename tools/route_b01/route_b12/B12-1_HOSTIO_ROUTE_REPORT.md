# B12-1_HOSTIO（PCB121）6 层信号布线报告

- 工程：74CNN-BRD（projectUuid `86c1d8c59be2462ebb49fab075a5c297`）
- 目标 PCB：`82016c92d0eb15b6`（工程内名 PCB121，任务代号 B12-1_HOSTIO）
- 初始固定窗口：`19c8db19-dcc5-464d-9543-434a51e36e2d`；批次 9 时宿主卡死，按授权执行 `tools/eda_recover.py --recover` 后窗口变为 `0873864c-2ef0-46af-ad1d-6b153c0f476b`，其后所有写入均带新 `--window` + `--doc`，网名含 `/` 时置 `MSYS_NO_PATHCONV=1`
- 完成时间：2026-11-23；全流程约 48 分钟，低于 1–1.5 h 上限
- 改动前备份：基线 fresh dump `B12-1_HOSTIO_before.json` + 原始诊断快照 `tools/route_b01/diag_dumps2/B12-1_HOSTIO.json`
- 未动任何元件、板框、排针、丝印；未铺铜、未做 power-plane / via-stitch / pour-rebuild；未使用 route-short

## 1. 基线（fresh dump + 原生 DRC）

| 项 | 值 |
|---|---|
| dump | `B12-1_HOSTIO_before.json`（原生 fresh dump，含 copper） |
| 铜层数 | 2 |
| 元件 | 125，全部在板框内（125/125，outside=[]） |
| 原有走线/过孔/铺铜 | 0 / 0 / 0 |
| 丝印 | 375 |
| 板框 bbox | min(-5, -3233.3465) → max(3942.0079, 5) |
| DRC counts | `{"Connection Error": 406}`，Clearance Error 未出现 = 0 |
| 未连接点拆分 | 信号 287 点 / 112 网；电源 119 点（GND 74、+5V 23、+VLED 22） |

## 2. 升 6 层

- `pcb stackup set --layers 6`（不指定 `--plane`，内层默认 SIGNAL）返回 `ok:true`。
- save → doc reload 后回读：`copperLayerCount=6`，SIGNAL 层为 1/2/15/16/17/18，无电源平面；原始输出留档 `B12-1_HOSTIO_stackup6_set.txt`、`B12-1_HOSTIO_layers_after6.txt`。

## 3. 分批布线

- 复用 `tools/route_b01/route_b03/route_board.py`，配置 `B12-1_HOSTIO` 条目（`_b12_1_config.json`）；`resilient_route_b121.py` 负责串行窗口、阶段化执行与卡死自动恢复。
- 6 层全开：`--layers 1,2,15,16,17,18`；`--optimize completion`（route-short 禁用）；`--corner 45` 为官方路由器默认。
- 每批显式 `--ignore-net GND --ignore-net +5V --ignore-net +VLED`，6 网/批，19 批覆盖 112 个信号网。
- 每批 save → reload → DRC 门禁：连接错误由 406 单调降至 150；除记录如下的 3 次事件外，各批 Clearance=0。逐批原始 DRC 留档 `B12-1_HOSTIO_batch_00_drc.json` … `batch_18_drc.json`。

| 事件 | 处理 |
|---|---|
| 批次 9 后宿主卡死（DRC 不可读、windows=[]） | 授权 `eda_recover.py --recover`，重开工程/PCB121，窗口变更，从批次 9 续跑；批次 0–8 已落盘，重开后 DRC=298 与断点一致 |
| 批次 11：`/B12_S10_TOP_IO/H_MEM_SEL4` 产生 2 条 TearDrop-Track 间距违规（0.115mm < 0.152mm），3 次自动修复无效 | 按难网规则 rip-up 该网并留待用户；Clearance 恢复 0 |
| 批次 16 autoroute rc=1（180s 超时） | save/reload/DRC 确认写入状态，Clearance=0，未盲目重放；该网交由重试阶段 |

- 重试阶段：`LOAD_EN` 首次重试引入 25 条泪滴间距违规，rip-up 后 Clearance 恢复 0；改用逐网安全重试（`safe_retry_b121.py`）：每网布线后立即 DRC，一旦引入违规即当网 rip-up 并留待用户。成功补通 `ERROR_CODE2`、`ERROR_CODE3`、`IMAGE_DONE_N`、`IMAGE_READY`、`LOAD_NOE`（各 3 点）；`MEM_SEL3` 重试未通（3 点）且 Clearance 保持 0。
- 留待用户的难网（`B12-1_HOSTIO_leave_to_user.json`）：`/B12_S10_TOP_IO/H_MEM_SEL4` 9 点、`LOAD_EN` 8 点、`MEM_SEL3` 3 点，共 3 网 20 点；均不引入 Clearance 违规。

## 4. 最终验收

最终动作：save → doc reload → fresh dump → 原生 DRC → 再 reload + 第二遍原生 DRC。

| 硬指标 | 结果 |
|---|---|
| Clearance Error（原生 DRC） | **0**（`counts` 无该键，clearance_violation_rows=0） |
| 原生 DRC 留档 | `B12-1_HOSTIO_final_drc.json`（CLI 原始输出，未改写；含 `nativeResult` 及原生 verdict 尾行）；`counts={"Connection Error":139}` |
| 第二次 DRC 留档 | `B12-1_HOSTIO_final_drc_window2.json`，Clearance=0、`counts={"Connection Error":139}` |
| 未连接点 | 139 = 电源 119（按任务不计验收）+ 信号 20（3 网，已标记留待用户） |
| 信号网布线 | 109/112 网、267/287 点布通；3 网难网留待用户 |
| 铜层使用 | 1、2、15、16、17、18（6 层） |
| 铜线/过孔/弧 | 798 段走线 / 60 过孔 / 0 弧，线宽均 10 mil |
| 走线角度 | H 253、V 147、45° 398，非 H/V/45 为 0（按 dump 的 startX/startY/endX/endY 实测） |
| pours / poured / regions / fills | 0 / 0 / 0 / 0 |
| 元件 | 125，primitiveId/位号/坐标/旋转/层/全部字段深度 diff=0 |
| 板框 | 与基线完全相同；排针未动 |
| 丝印 | 375 → 375，逐项集合 diff=0 |
| 保存 | `B12-1_HOSTIO_save.txt` 内 `"saved": true`；final_summary `saved:true` |

`pcb drc` 的 `passed:false` 仅由 139 个 Connection Error 引起（119 个电源网点按任务不布、不铺铜；20 个信号点为已标记的难网）；Clearance Error 为 0。`pcb check --strict` 的丝印/ acuteAngles 等为基线既有项，本任务未改元件与丝印，不影响硬指标。基线 dump 的 `partial` 提示板框为 AABB 近似（连接器报告 outline 格式 `unexpected-start:R`），该限制在前后两版一致，不影响零变动判定。

## 5. 交付文件（tools/route_b01/route_b12/）

- `B12-1_HOSTIO_before.json` — 基线 fresh dump（原生）
- `B12-1_HOSTIO_final.json` — 最终 fresh dump（原生）
- `B12-1_HOSTIO_final_drc.json` — 最终原生 DRC（未改写）
- `B12-1_HOSTIO_final_drc_window2.json` — reload 后第二遍原生 DRC
- `B12-1_HOSTIO_ROUTE_REPORT.md` — 本报告

辅助证据：`B12-1_HOSTIO_baseline_drc.json`、`B12-1_HOSTIO_baseline_nets.json`、`B12-1_HOSTIO_baseline_summary.json`、`B12-1_HOSTIO_final_summary.json`、`B12-1_HOSTIO_batch_00..18*.json/txt`、`B12-1_HOSTIO_stackup6_set.txt`、`B12-1_HOSTIO_layers_after6.txt`、`B12-1_HOSTIO_resilient_run.log`、`B12-1_HOSTIO_resume_run.log`、`B12-1_HOSTIO_resume2_run.log`、`B12-1_HOSTIO_safe_retry.log`、`B12-1_HOSTIO_save.txt`、`B12-1_HOSTIO_leave_to_user.json`、`_b12_1_config.json`、`resilient_route_b121.py`、`safe_retry_b121.py`。
