# B12-2_HOSTIO（PCB101）6 层信号布线报告

- 工程：74CNN-BRD（projectUuid `86c1d8c59be2462ebb49fab075a5c297`）
- 目标 PCB：`0a492c0aa955e7cc`（工程内名 PCB101，任务代号 B12-2_HOSTIO）
- 基线窗口：`bf2585e4-c303-4232-b98f-c1dfd9e293dd`；两次 EDA 卡死后按授权用 `tools/eda_recover.py --recover` 恢复，后续窗口依次为 `2f6b5ebd-3286-4fff-9c20-2c0bc8ee9792`、`19c8db19-dcc5-464d-9543-434a51e36e2d`。所有写入命令均带 `--window` + `--doc`，网名含 `/` 时置 `MSYS_NO_PATHCONV=1`。
- 报告时间：2026-11-23（本地）

## 1. 基线（fresh dump + 原生 DRC）

| 项 | 值 |
|---|---|
| dump | `B12-2_HOSTIO_before.json`（首次另存 diag 快照 `B12-2_HOSTIO_diag_snapshot.json`） |
| 铜层数 | 2 |
| 元件 | 93，全部在板框内（93/93，outside=[]） |
| 原有走线/过孔/铺铜 | 0 / 0 / 0（routedLines=0） |
| 丝印 | 279 |
| 板框 bbox | min(-5, -3233.3465) → max(3942.0079, 5) |
| DRC counts | `{"Connection Error": 304}`，Clearance Error 未出现 = 0 |
| 未连接点拆分 | 信号 222 点 / 99 网；电源 82 点（GND +5V +VLED） |

## 2. 升 6 层

- `pcb stackup set --layers 6`（不指定 `--plane`，内层默认 SIGNAL）返回 `ok:true`。
- save → doc reload 后回读：copperLayerCount=6，SIGNAL 层为 1/2/15/16/17/18（无电源平面）。
- 首次 save+reload 后 EDA 卡死（windows=[]）；按授权恢复，重开工程后再次回读仍为 6 层，且元件/板框/丝印与基线逐项一致（93/93，diff=0，bbox 相同，279/279）。

## 3. 分批布线

- 复用 `tools/route_b01/route_b03/route_board.py`，以 `_b12_config.json` 配置本板 doc/uuid；`resilient_route.py` 负责卡死自动恢复续跑。
- 6 层全开：`--layers 1,2,15,16,17,18`；`--optimize completion`；`--corner 45`；每批显式 `--ignore-net GND --ignore-net +5V --ignore-net +VLED`。
- 99 个信号网按 6 网/批共 17 批；每批 save → reload → DRC 门禁，17/17 批 Clearance=0（无违规当批修复需求），Connection Error 由 304 单调降至 82。
- 第 8 批前后第二次 EDA 卡死（该批 autoroute 已落铜）；恢复后重跑该批，DRC 复核 Connection 208→196、Clearance=0，未产生重复铜或 Clearance 违规。
- 全程未使用 route-short、未铺铜、未做 power-plane / via-stitch / pour-rebuild。
- 未布通信号网：0（`leave_to_user.json = {}`），无需留待用户。

## 4. 最终验收

最终动作：save → doc reload → fresh dump → 原生 DRC → 再 reload + 第二次 DRC。

| 硬指标 | 结果 |
|---|---|
| Clearance Error（原生 DRC） | **0**（`counts` 无该键，clearance_violation_rows=0） |
| 原生 DRC 留档 | `B12-2_HOSTIO_final_drc.json`（原始 CLI 输出） |
| 第二次 DRC 留档 | `B12-2_HOSTIO_final_drc_window2.json`，Clearance=0 |
| 未连接点 | 82，全部为电源网 GND/+5V/+VLED（按任务不计验收） |
| 信号网布线 | 99/99 网、222/222 点全部布通 |
| 铜层使用 | 1、2、15、16、17、18（6 层） |
| 铜线/过孔 | 554 段走线 / 32 过孔 |
| 走线角度 | H 162、V 112、45° 280，非 H/V/45 为 0 |
| pours / poured / regions / fills | 0 / 0 / 0 / 0 |
| 元件 | 93，primitiveId/位号/坐标/旋转/层逐项 diff=0 |
| 板框 | bbox 与基线完全相同；排针未动 |
| 丝印 | 279 → 279，零变动 |
| 保存 | `B12-2_HOSTIO_save.txt` 内 `"saved": true`；final_summary `saved:true` |

`pcb check --strict` 中的 silkscreenFlipped / silkOverPad / acuteAngles 等项为基线既有的丝印与布局问题，本任务未改元件与丝印；其 clearance=0、danglingEnds=0，不影响本次硬指标。

## 5. 交付文件（tools/route_b01/route_b12/）

- `B12-2_HOSTIO_before.json` — 基线 fresh dump（原生）
- `B12-2_HOSTIO_final.json` — 最终 fresh dump（原生）
- `B12-2_HOSTIO_final_drc.json` — 最终原生 DRC（未改写）
- `B12-2_HOSTIO_final_drc_window2.json` — reload 后第二遍原生 DRC
- `B12-2_HOSTIO_ROUTE_REPORT.md` — 本报告

辅助证据：`B12-2_HOSTIO_baseline_drc.json`、`B12-2_HOSTIO_baseline_nets.json`、`B12-2_HOSTIO_baseline_summary.json`、`B12-2_HOSTIO_final_summary.json`、`B12-2_HOSTIO_batch_00..16*.json/txt`、`B12-2_HOSTIO_route*.log`、`B12-2_HOSTIO_retry_final_drc.json`、`B12-2_HOSTIO_leave_to_user.json`、`B12-2_HOSTIO_save.txt`、`_b12_config.json`、`B12-2_HOSTIO_diag_snapshot.json`。
