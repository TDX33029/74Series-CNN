# B06-6_CONV2 升 6 层 + 信号布线报告

- 工程：74CNN-BRD（project uuid `86c1d8c59be2462ebb49fab075a5c297`）
- 板：B06-6_CONV2 = `PCB89`，PCB doc uuid `55d63dec0f1ca079`
- 固定窗口：`c87d1f31-c20b-4ea7-af11-1dcd9af2a14d`（全程未更换）
- 开始：2026-11-23 13:19（本地）；完成：14:18（本地），约 59 分钟，在 1–1.5 小时上限内
- 所有 `easyeda` 命令均带 `--window`，网名含 `/` 的命令链设 `MSYS_NO_PATHCONV=1`；EDA 串行独占，无并发写入

## 1. 基线（fresh dump）

`B06-6_CONV2_before.json`（`pcb dump --include-copper`，`identityVerified=true`，doc uuid 匹配）：

| 项 | 现场值 |
|---|---|
| 铜层数 | 2（1 Top / 2 Bottom，均 SIGNAL） |
| 元件 | 96，全部在板内 |
| 丝印 | 288 项 |
| 走线/过孔 | lines=0、arcs=0、vias=0 |
| 铺铜/填充/禁布区 | pours=0、poured=0、regions=0、fills=0 |
| 网络 | 146（GND/+5V/+VLED 3 个电源网 + 132 个信号网 + 11 个单焊盘 NC 网） |
| 信号未连接点 | 298（132 信号网的 298 个焊盘，与题给 298 一致） |
| 板框 | bbox ≈ 3947 × 3238 mil（连接器报 `unexpected-start:R`，AABB 近似） |

改动前以该 fresh dump 作为现场快照备份；后续修复前另存 `_b6_b19_before_fix_dump.json`。

## 2. 升 6 层

`pcb stackup set --layers 6`（**未带 `--plane`**，内层默认 SIGNAL）→ `pcb save`（`saved:true`）→ `doc reload` → `pcb layers` 回读：

- `copperLayerCount = 6`
- 1 Top / 2 Bottom / 15 Inner1 / 16 Inner2 / 17 Inner3 / 18 Inner4，**全部 SIGNAL**
- 未动元件、板框、排针、丝印；升级前后 dump 逐项一致（见第 6 节）

## 3. 信号布线

- 官方路由器 `easyeda pcb autoroute`；六层全开 `--layers 1,2,15,16,17,18`；`--corner 45`；`--optimize completion`
- 显式排除电源网：`--ignore-net GND --ignore-net +5V --ignore-net +VLED`
- 132 个信号网按 **6 网/批** 拆为 **22 批**（`UNCONNECTED-(...)` 单焊盘 NC 网不入批）
- 未铺铜、未建 power-plane、未 via-stitch、未 pour-rebuild；未启用 route-short
- 每批固定门禁：`autoroute → pcb save → doc reload → pcb drc --json`，Clearance=0 才进下一批
- 结果：22 批全部执行；路由器累计报成功 124 网；最终 **1215 线 / 128 孔 / 129 个信号网有铜**（起点为 0/0/0）

## 4. 过程异常与处置

1. **第 17 批路由器两次未成功**：第一次 10 分钟超时，fresh readback 证明未落铜（仍 934 线/97 孔）；缩短超时到 4 分钟重试，路由器报 `successNetsCount=0`、6 网全 failed，CLI 因 "autoRouting changed nothing" 返回 rc=1。其中 5 网最终经现场核实在后续批次/引擎中已有铜，仅 `$5N8080` 未布通。按铁律不再强行补布，标记留待用户。
2. **两次连接器瞬时掉线**（`health windows=[]`）：第 17 批超时后、第 20 批 reload 时各一次。均先 fresh readback 确认铜已落盘/写入状态，`tools/eda_recover.py --check` 判定窗口已自行恢复（无需 `--recover`），未重启 EDA；窗口 ID 全程未变。第 20 批铜已落盘但 reload 失败导致 stale 状态，随后手工 `pcb save`（saved:true）→ `doc reload` → DRC 补上门禁，Clearance=0、Connection Error 167。
3. **第 19 批 Clearance=2**（TearDrop to Track，Inner1）：`/B06_S08_CONV2/C2_OY3` 的两条内层走线（`0c80a4ab75bd49cd`、`41044b1b76d8b9eb`）泪滴与 `/B06_S08_CONV2/C2_OX_PE_N` 走线间距 0.143 mm < 0.152 mm。先备份 `_b6_b19_before_fix_dump.json`，按 primitiveId 精确删除这 2 条线 → save → reload → DRC，Clearance 回到 **0**（Connection Error 183）后才继续。该网因此部分断开，按铁律留待用户。

## 5. 最终验证（硬指标）

最终顺序：`pcb save`（**saved:true**）→ `doc reload` → `pcb dump --include-copper` → 原生 `pcb drc --json` → 再 `doc reload` → 第二次独立原生 DRC。

| 硬指标 | 现场值 |
|---|---|
| Clearance 违规 | **0**（两份最终 DRC 的 `counts` 均为 `{"Connection Error":151}`，无 Clearance 项） |
| 原生 final_drc.json 留档 | `B06-6_CONV2_final_drc.json`（CLI stdout 原样，`nativeResult` 完整） |
| 第二份复核 | `B06-6_CONV2_final_drc_window2.json`（reload 后独立 fresh DRC，内容一致） |
| pours | **0**（pours/poured/regions/fills 全 0） |
| 元件零变动 | before/after 96 对 96，仅 before 0、仅 after 0、变更 0，语义 SHA 一致 `8f5ac990f6708bb8` |
| 板框零变动 | bbox/source/format 逐字段完全一致 |
| 丝印零变动 | 288 对 288，逐条规范化后完全相同 |
| saved | **true** |
| 铜层 | 2 → 6，回读确认 |

原生 `passed:false` 仅因 151 条 Connection Error（未布通点），**不是** Clearance 失败。

## 6. 留待用户的未布通网

| 网络 | 未连接点数 | 说明 |
|---|---|---|
| GND | 98 | 任务明令忽略，禁止铺铜/power-plane |
| +VLED | 22 | 同上 |
| +5V | 23 | 同上 |
| `$5N8047` | 2 | 路由器失败（第 16 批），无铜 |
| `$5N8080` | 2 | 第 17 批路由器失败，无铜 |
| `$5N8090` | 2 | 路由器失败（第 13 批），无铜 |
| `/B06_S08_CONV2/C2_OY3` | 2 | 第 19 批为消除泪滴 Clearance 违规删除 2 段内层走线所致；强行补布会重新引入违规 |

合计 151 点 / 7 个网络。11 个 `UNCONNECTED-(...)` 单焊盘 NC 网无铜属预期，未计入。

## 7. 交付文件（均在 `tools/route_b01/route_b06/`）

- `B06-6_CONV2_before.json` — 基线 fresh dump（2 层、96 元件、零走线）
- `B06-6_CONV2_final.json` — 最终 fresh dump（6 层、1215 线、128 孔、pours=0）
- `B06-6_CONV2_final_drc.json` — 原生最终 DRC（原样 stdout）
- `B06-6_CONV2_final_drc_window2.json` — reload 后独立第二次 fresh DRC
- `B06-6_CONV2_ROUTE_REPORT.md` — 本报告

辅助留档：`_b6_progress.jsonl`（逐批结果/修复记录）、`_b6_b*_autoroute.txt`、`_b6_b*_drc.json`、`_b6_b19_before_fix_dump.json`（修复前备份）、`_b6_b19_fix_drc.json`、`_b6_b20_state_dump.json`、`_b6_b20_drc2.json`、`_layers_before6.json`、`_layers_after6.json`、`_nets_raw.txt`、`_signal_nets_b6.json`、`_batches_b6.json`、`_route_driver_b6.py`、`_verify_b6.py`、`_final_save_b6.txt`、`_final_reload_b6*.txt`。

## 8. 结论

升 6 层成功，129 个信号网有铜（其中 128 个完全布通），pours=0，元件/板框/丝印零变动，Clearance 违规 = 0，saved:true。3 个被明令忽略的电源网加 4 个信号网共 151 个未连接点留待用户处理，未引入任何 Clearance 违规。
