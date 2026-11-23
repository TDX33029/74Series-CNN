# B12-3_HOSTIO（PCB102）6 层信号布线报告

- 工程：74CNN-BRD（projectUuid `86c1d8c59be2462ebb49fab075a5c297`）
- 目标 PCB：`19fcdf94ef2e226b`（工程内名 PCB102，任务代号 B12-3_HOSTIO）
- 固定窗口：`19c8db19-dcc5-464d-9543-434a51e36e2d`（全程未变，0 次 EDA 卡死/恢复；所有写入命令均带 `--window` + `--doc`，网名含 `/` 时置 `MSYS_NO_PATHCONV=1`）
- 完成时间：2026-11-23；全流程约 956 s（约 16 min），远低于 1–1.5 h 上限
- 改动前备份：基线 fresh dump `B12-3_HOSTIO_before.json` + 原始诊断快照 `tools/route_b01/diag_dumps2/B12-3_HOSTIO.json`

## 1. 基线（fresh dump + 原生 DRC）

| 项 | 值 |
|---|---|
| dump | `B12-3_HOSTIO_before.json`（原生 fresh dump，含 copper） |
| 铜层数 | 2 |
| 元件 | 101，全部在板框内（101/101，outside=[]） |
| 原有走线/过孔/铺铜 | 0 / 0 / 0 |
| 丝印 | 303 |
| 板框 bbox | min(-5, -3233.3465) → max(3942.0079, 5) |
| DRC counts | `{"Connection Error": 320}`，Clearance Error 未出现 = 0 |
| 未连接点拆分 | 信号 227 点 / 94 网；电源 93 点（GND 64、+5V 7、+VLED 22） |

## 2. 升 6 层

- `pcb stackup set --layers 6`（不指定 `--plane`，内层默认 SIGNAL）返回 `ok:true`。
- save → doc reload 后回读：`copperLayerCount=6`，SIGNAL 层为 1/2/15/16/17/18，无电源平面；`pcb layers` 原始输出留档 `B12-3_HOSTIO_layers_after6.txt`。

## 3. 分批布线

- 复用 `tools/route_b01/route_b03/route_board.py`，以 `_b12_config.json`（新增 B12-3_HOSTIO 条目）配置 doc/uuid；`resilient_route_b123.py` 负责串行窗口、阶段化执行与卡死自动恢复（本次未触发）。
- 6 层全开：`--layers 1,2,15,16,17,18`；`--optimize completion`（route-short 禁用）；`--corner 45` 为官方路由器默认。
- 每批显式 `--ignore-net GND --ignore-net +5V --ignore-net +VLED`，6 网/批，共 16 批覆盖 94 个信号网。
- 每批 save → reload → DRC 门禁，**16/16 批 Clearance=0，无需当批修复**（fix_attempts 全为 0）；Connection Error 由 320 单调降至 93（= 电源网点数）。逐批原始 DRC 留档 `B12-3_HOSTIO_batch_00_drc.json` … `batch_15_drc.json`。
- 未布通信号网：0（`B12-3_HOSTIO_leave_to_user.json = {}`），无需留待用户。
- 全程未使用 route-short、未铺铜、未做 power-plane / via-stitch / pour-rebuild。

## 4. 最终验收

最终动作：save → doc reload → fresh dump → 原生 DRC → 再 reload + 第二遍原生 DRC。

| 硬指标 | 结果 |
|---|---|
| Clearance Error（原生 DRC） | **0**（`counts` 无该键，clearance_violation_rows=0） |
| 原生 DRC 留档 | `B12-3_HOSTIO_final_drc.json`（原始 CLI 输出，未改写）；`counts={"Connection Error":93}` |
| 第二次 DRC 留档 | `B12-3_HOSTIO_final_drc_window2.json`，Clearance=0、`counts={"Connection Error":93}` |
| 未连接点 | 93，全部为电源网 GND/+5V/+VLED（按任务不计验收） |
| 信号网布线 | 94/94 网、227/227 点全部布通 |
| 铜层使用 | 1、2、15、16、17、18（6 层） |
| 铜线/过孔 | 664 段走线 / 53 过孔 / 0 弧 |
| 走线角度 | H 217、V 130、45° 317，非 H/V/45 为 0 |
| pours / poured / regions / fills | 0 / 0 / 0 / 0 |
| 元件 | 101，primitiveId/位号/坐标/旋转/层逐项深度 diff=0 |
| 板框 | bbox 与基线完全相同；排针未动 |
| 丝印 | 303 → 303，逐项一致零变动 |
| 保存 | `B12-3_HOSTIO_save.txt` 内 `"saved": true`；final_summary `saved:true` |

`pcb drc` 的 `passed:false` 仅由 93 个电源网 Connection Error 引起（本任务明令电源网不布、不铺铜）；Clearance Error 为 0。`pcb check --strict` 的 silkscreenFlipped / silkOverPad / acuteAngles 等为基线既有的丝印与布局问题，本任务未改元件与丝印；其 clearance=0、danglingEnds=0，不影响本次硬指标。基线 dump 的 `partial` 提示板框为 AABB 近似（连接器报告 outline 格式 `unexpected-start:R`），该限制在前后两版一致，不影响零变动判定。

## 5. 交付文件（tools/route_b01/route_b12/）

- `B12-3_HOSTIO_before.json` — 基线 fresh dump（原生）
- `B12-3_HOSTIO_final.json` — 最终 fresh dump（原生）
- `B12-3_HOSTIO_final_drc.json` — 最终原生 DRC（未改写）
- `B12-3_HOSTIO_final_drc_window2.json` — reload 后第二遍原生 DRC
- `B12-3_HOSTIO_ROUTE_REPORT.md` — 本报告

辅助证据：`B12-3_HOSTIO_baseline_drc.json`、`B12-3_HOSTIO_baseline_nets.json`、`B12-3_HOSTIO_baseline_summary.json`、`B12-3_HOSTIO_final_summary.json`、`B12-3_HOSTIO_batch_00..15*.json/txt`、`B12-3_HOSTIO_stackup6_set.txt`、`B12-3_HOSTIO_layers_after6.txt`、`B12-3_HOSTIO_route_full.log`、`B12-3_HOSTIO_save.txt`、`B12-3_HOSTIO_leave_to_user.json`、`_b12_config.json`、`resilient_route_b123.py`。
