# B06-7_CONV2 升 6 层 + 信号布线报告

- 工程：74CNN-BRD（project uuid `86c1d8c59be2462ebb49fab075a5c297`）
- 板：B06-7_CONV2 = `PCB90`，PCB doc uuid `a2e6de1206f77143`
- 初始固定窗口：`60bbf9d8-0608-4b80-9fca-86daa55e5f27`
- 恢复后窗口：`c87d1f31-c20b-4ea7-af11-1dcd9af2a14d`（第 20 批后 EDA 掉线，按 `tools/eda_recover.py --recover` 恢复并重新取窗口）
- 报告时间：2026-11-23 05:17 UTC；总耗时约 19 分钟（远低于 1–1.5 小时上限）

## 1. 基线（fresh dump）

`B06-7_CONV2_before.json`（`pcb dump --include-copper`，capture `identityVerified=true`，窗口/文档身份正确）：

| 项 | 值 |
|---|---|
| 铜层数 | 2（Top/Bottom，均 SIGNAL） |
| 元件 | 96，全部在板内 |
| 走线 | lines=0、arcs=0、vias=0 |
| 铺铜/填充/禁布区 | pours=0、poured=0、regions=0、fills=0 |
| 网络 | 158（信号 155 + GND/+5V/+VLED） |
| 未连接点（题给） | 331（信号侧 334 焊盘 − 3 个单焊盘 NC 网） |
| 板框 | bbox ≈ 3947 × 3238 mil（连接器报 `unexpected-start:R`，为 AABB 近似） |

## 2. 升 6 层

`pcb stackup set --layers 6`（不带 `--plane`，内层默认 SIGNAL）→ `pcb save`（saved:true）→ `doc reload` → `pcb layers` 回读：

- copperLayerCount = **6**
- 1 Top Layer / 2 Bottom Layer / 15 Inner1 / 16 Inner2 / 17 Inner3 / 18 Inner4，**全部 SIGNAL**
- 元件、板框、丝印、铜清单在升降层前后逐项一致（见第 5 节）

## 3. 信号布线

- 官方路由器 `easyeda pcb autoroute`，每层全开 `--layers 1,2,15,16,17,18`，`--corner 45`，`--optimize completion`（未启用 route-short）
- 显式排除电源网：`--ignore-net GND --ignore-net +5V --ignore-net +VLED`
- 155 个信号网按 **6 网/批** 拆为 **26 批**，逐批执行；未铺铜、未建 power-plane、未 via-stitch、未 pour-rebuild
- 每批：`autoroute → pcb save → doc reload → pcb drc --json`，门禁 Clearance=0 后才进入下一批
- 网名含 `/` 的 72 条网在整条命令链中设置 `MSYS_NO_PATHCONV=1`，参数以 argv 数组传递，未被 shell 改写
- 成功网 152/155；另 3 个是 `UNCONNECTED-(...)` 单焊盘 NC 网（无布线意义，路由器报 failed，非真实遗漏）
- 布线前后：`0 线 / 0 孔 / 0 有铜信号网` → **`977 线 / 47 孔 / 152 个有铜信号网`**

## 4. 过程异常与修复

1. **第 20 批后连接器掉线**（`health windows=[]`，`NO_CONNECTOR` / reload 失败）。按铁律执行 `python tools/eda_recover.py --recover --doc a2e6de1206f77143`：重启 EDA、重开工程、取回新窗口 `c87d1f31-…`。fresh dump 确认铜已落盘（802 线 / 41 孔，恰为第 0–20 批累计值），新窗口下 DRC 复核 Clearance=0（Connection Error 186），随后从第 21 批续跑至第 25 批。
2. **第 24 批 Clearance=2**（TearDrop to Track，Inner3：`/B06_S08_CONV2/C2_MX1_15` 泪滴与 `/B06_S08_CONV2/C2_KY3_0` 走线间距 0.121 mm < 0.152 mm）。改动前有 `_b24_after_dump.json` 备份。按 primitiveId 精确删除 2 条 C2_MX1_15 内层走线（`a07d02fc30537d34`、`ff5d26eedc6beef9`）→ save → reload → DRC，Clearance 回到 **0**（Connection Error 146）后才继续。该网因此部分断开，按铁律留待用户，不强行补布引入违规。

## 5. 最终验证（硬指标）

最终顺序：`pcb save`（saved:**true**）→ `doc reload` → `pcb dump --include-copper` → 原生 `pcb drc --json`；随后再 reload 一次跑第二次独立 fresh DRC。

| 硬指标 | 现场值 |
|---|---|
| Clearance 违规 | **0**（两份最终 DRC 的 `counts` 均为 `{"Connection Error": 136}`，无 Clearance 项） |
| 原生 final_drc.json 留档 | `B06-7_CONV2_final_drc.json`（CLI stdout 原样，含 `nativeResult`） |
| 第二份复核 | `B06-7_CONV2_final_drc_window2.json`（reload 后独立 fresh DRC，内容一致） |
| pours | **0**（pours/poured/regions/fills 全 0） |
| 元件零变动 | before/after 96 对 96，仅 before 0、仅 after 0、变更 0；语义 SHA 一致 `e2760ee21bd01781…` |
| 板框零变动 | bbox/source/format 逐字段完全一致 |
| 丝印零变动 | 288 对 288，逐条规范化后完全相同 |
| saved | **true** |
| 铜层 | 2 → 6，回读确认 |

DRC 原生 `passed:false` 仅因 136 条 Connection Error（未布通点），**不是** Clearance 失败。

## 6. 留待用户的未布通网（不做 Clearance 违规修复）

| 网络 | 未连接点数 | 说明 |
|---|---|---|
| GND | 93 | 任务明令忽略、禁止铺铜/power-plane |
| +VLED | 22 | 同上 |
| +5V | 19 | 同上 |
| /B06_S08_CONV2/C2_MX1_15 | 2 | 第 24 批为消除泪滴 Clearance 违规而删除 2 段内层走线所致；强行补布会重新引入 Clearance 违规，按铁律留待用户 |

合计 136 点 / 4 个网络。3 个 `UNCONNECTED-(...)` 单焊盘 NC 网无铜属预期，未计入。

## 7. 交付文件（均在 `tools/route_b01/route_b06/`）

- `B06-7_CONV2_before.json` — 基线 fresh dump（2 层、96 元件、零走线）
- `B06-7_CONV2_final.json` — 最终 fresh dump（6 层、977 线、47 孔、pours=0）
- `B06-7_CONV2_final_drc.json` — 原生最终 DRC（原样 stdout）
- `B06-7_CONV2_final_drc_window2.json` — 独立第二次 fresh DRC
- `B06-7_CONV2_ROUTE_REPORT.md` — 本报告

辅助留档：`_progress.jsonl`（逐批结果/修复记录）、`_b*_autoroute.txt`、`_b*_drc.json`、`_b24_after_dump.json`（修复前备份）、`_b24_fix_drc.json`、`_layers_before6.json`、`_layers_after6.json`、`_nets_raw.txt`、`_signal_nets.json`、`_batches.json`、`_route_driver.py`、`_verify.py`、`_final_save.txt`、`_final_reload*.txt`。

## 8. 结论

升 6 层成功，152 个可布信号网全部布通（另 3 个单焊盘 NC 网无布线意义），pours=0，元件/板框/丝印零变动，Clearance 违规 = 0，saved:true。4 个网络（3 个被明令忽略的电源网 + 1 个因 Clearance 修复而部分断开的信号网）共 136 个未连接点留待用户处理，未引入任何 Clearance 违规。
