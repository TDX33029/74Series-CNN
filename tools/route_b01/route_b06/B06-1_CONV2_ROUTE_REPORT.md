# B06-1_CONV2 升 6 层 + 信号布线报告

- 工程：74CNN-BRD（project uuid `86c1d8c59be2462ebb49fab075a5c297`）
- 板：B06-1_CONV2 = `PCB83`，PCB doc uuid `1065a48992fe514e`
- 固定窗口：`f8898ff2-6bc2-49de-b8a0-5047e8bcb389`（全程使用；第 18 批后 EDA 卡死，按铁律用 `tools/eda_recover.py --recover` 恢复，恢复后重新取窗口 `ef42dd01-a669-4fed-9927-cdeaa6c70a36` 并沿用至结束）
- 所有 `easyeda` 命令均带 `--window`，网名含 `/` 的链路设 `MSYS_NO_PATHCONV=1`；EDA 串行独占，无并发写入
- 开始：2026-11-23 17:53（本地）；最终验证完成：19:41（本地），约 108 分钟，在 2 小时上限内

## 1. 基线（fresh dump）

`B06-1_CONV2_before.json`（`pcb dump --include-copper`，capture `identityVerified=true`，doc uuid 匹配）：

| 项 | 现场值 |
|---|---|
| 铜层数 | 2（1 Top / 2 Bottom，均 SIGNAL） |
| 元件 | 109，全部在板内 |
| 丝印 | 327 项 |
| 走线/过孔 | lines=0、arcs=0、vias=0 |
| 铺铜/填充/禁布区 | pours=0、poured=0、regions=0、fills=0 |
| 网络 | 239（GND/+5V/+VLED 3 个电源网 + 231 个信号网 + 5 个单焊盘 NC 网） |
| 未连接点 | DRC 基线 `Connection Error=716`，Clearance=0 |
| 板框 | bbox ≈ 3947 × 3238 mil（连接器报 `unexpected-start:R`，AABB 近似） |

改动前以该 fresh dump 作为现场快照备份；第 26 批 Clearance 修复前另存 `_b061_b26_before_fix_dump.json`。

## 2. 升 6 层

`pcb stackup set --layers 6`（**未带 `--plane`**，内层默认 SIGNAL）→ `pcb save`（`saved:true`）→ `doc reload` → `pcb layers` 回读：

- `copperLayerCount = 6`
- 1 Top / 2 Bottom / 15 Inner1 / 16 Inner2 / 17 Inner3 / 18 Inner4，**全部 SIGNAL**
- 未动元件、板框、排针、丝印；升级前后 dump 逐项一致（见第 6 节）
- 回读留档：`_b061_layers_before6.json`、`_b061_layers_after6.json`、`_b061_stackup_set.txt`

## 3. 信号布线

- 官方路由器 `easyeda pcb autoroute`；六层全开 `--layers 1,2,15,16,17,18`；`--corner 45`；`--optimize completion`（默认）
- 显式排除电源网：`--ignore-net GND --ignore-net +5V --ignore-net +VLED`
- 231 个信号网按 **6 网/批** 拆为 **39 批**（5 个 `UNCONNECTED-(...)` 单焊盘 NC 网不入批）
- 未铺铜、未建 power-plane、未 via-stitch、未 pour-rebuild；未启用 route-short
- 每批固定门禁：`autoroute → pcb save → doc reload → pcb drc --json`，Clearance=0 才进下一批
- 结果：39 批中 **34 批完成**（第 0–34 批，第 34 批铜已落盘）；**204/231 个信号网有铜**，2588 线 / 202 孔（起点 0/0/0）
- 未连接点由 716 降至 204（其中电源网 138 点、信号网 66 点）

## 4. 过程异常与处置

1. **第 18 批 doc reload 失败、EDA 卡死**：该批路由器已成功（6/6，18 线）；`tools/eda_recover.py --check` 判定卡死（windows=[]），执行 `--recover` 重启宿主并取得新窗口 `ef42dd01-...`。恢复后 fresh dump 证实 1144 线/58 孔已落盘、DRC Clearance=0（Connection Error 458），随后从第 19 批续跑。原固定窗口随宿主重启失效，按铁律重新取窗口。
2. **第 23 批路由器超时**（约 10 分钟，`pcb.route.auto got no answer within 598000ms`）：`created={}`、Connection Error 未下降，fresh 门禁证实无铜落地；按铁律标记该批 6 网留待用户，不强行补布。
3. **第 26 批 Clearance=1**（TearDrop to Via，Top Layer）：`/B06_S08_CONV2/C2_A3_1` 的泪滴与 `/B06_S08_CONV2/C2_A3_3` 的过孔 `a8906066b6296232` 间距 0.057 mm < 0.152 mm。先备份 `_b061_b26_before_fix_dump.json`，按 primitiveId 精确删除该过孔 → `pcb save`（saved:true）→ `doc reload` → DRC，Clearance 回到 **0**（Connection Error 322）后续跑。该过渡孔所连的两段内层线因此断开，按铁律留待用户。
4. **第 34 批 doc reload 失败**：该批路由器已成功（6/6，88 线/10 孔），`eda_recover --check` 判定 EDA 正常（窗口未变）。铜已落盘；**停止继续布线**，直接进入最终验证，剩余批次按 2 小时上限留待用户。

## 5. 最终验证（硬指标）

最终顺序：`pcb save`（**saved:true**）→ `doc reload` → `pcb dump --include-copper` → 原生 `pcb drc --json` → 再 `doc reload` → 第二次独立原生 DRC。

| 硬指标 | 现场值 |
|---|---|
| Clearance 违规 | **0**（两份最终 DRC 的 `counts` 均为 `{"Connection Error":204}`，无 Clearance 项） |
| 原生 final_drc.json 留档 | `B06-1_CONV2_final_drc.json`（CLI stdout 原样，`nativeResult` 完整） |
| 第二份复核 | `B06-1_CONV2_final_drc_window2.json`（reload 后独立 fresh DRC，内容一致） |
| pours | **0**（pours/poured/regions/fills 全 0） |
| 元件零变动 | before/after 109 对 109，仅 before 0、仅 after 0、变更 0，语义 SHA 一致 `77ecea101c2cf920` |
| 板框零变动 | bbox/source/format 逐字段完全一致 |
| 丝印零变动 | 327 对 327，逐条规范化后完全相同 |
| saved | **true** |
| 铜层 | 2 → 6，回读确认 |
| 走线/过孔 | 0/0 → 2588 线 / 202 孔 |

原生 `passed:false` 仅因 204 条 Connection Error（未布通点），**不是** Clearance 失败。

## 6. 留待用户的未布通网

- **明令忽略的电源网（禁止铺铜/power-plane）**：GND 79 点、+5V 37 点、+VLED 22 点，合计 138 点。
- **信号网 66 点 / 27 个无铜网 + 1 个断通过渡**：
  - 第 23 批超时：`/B06_S08_CONV2/C2_B2_2`、`C2_B2_D3`、`C2_B2_3`、`C2_B2_D4`、`C2_B2_4`、`C2_B2_D5`（6 网，无铜）。
  - 第 35–38 批未到点执行：`C2_P4_8/9/10` 及 `C2_S34_*`（21 网，无铜）。
  - `/B06_S08_CONV2/C2_A3_3`：第 26 批为消除泪滴 Clearance 违规删除过渡孔所致（2 点）。
- 5 个 `UNCONNECTED-(...)` 单焊盘 NC 网无铜属预期，未计入。

以上均未引入任何 Clearance 违规。

## 7. 交付文件（均在 `tools/route_b01/route_b06/`）

- `B06-1_CONV2_before.json` — 基线 fresh dump（2 层、109 元件、零走线）
- `B06-1_CONV2_final.json` — 最终 fresh dump（6 层、2588 线、202 孔、pours=0）
- `B06-1_CONV2_final_drc.json` — 原生最终 DRC（原样 stdout）
- `B06-1_CONV2_final_drc_window2.json` — reload 后独立第二次 fresh DRC
- `B06-1_CONV2_ROUTE_REPORT.md` — 本报告

辅助留档：`_b061_progress.jsonl`（逐批结果/异常/修复记录）、`_b061_b*_autoroute.txt`、`_b061_b*_drc.json`、`_b061_driver_run.log`、`_b061_driver_resume.log`、`_b061_driver_resume2.log`、`_b061_b26_before_fix_dump.json`（修复前备份）、`_b061_b26_fix_delete.txt`、`_b061_b26_fix_drc.json`、`_b061_state_after_recover.json`、`_b061_layers_before6.json`、`_b061_layers_after6.json`、`_b061_nets_raw.txt`、`_b061_signal_nets.json`、`_b061_batches.json`、`_b061_route_driver.py`、`_b061_verify.py`、`_b061_final_save.txt`、`_b061_final_reload*.txt`。

## 8. 结论

升 6 层成功，204 个信号网有铜（2588 线/202 孔），pours=0，元件/板框/丝印零变动，Clearance 违规 = 0，saved:true。3 个被明令忽略的电源网加 27 个无铜信号网及 1 个断通过渡网共 204 个未连接点留待用户处理，未引入任何 Clearance 违规。
