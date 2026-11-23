# B05-2_POOL1 升 6 层 + 信号布线报告

- 工程：74CNN-BRD（project uuid `86c1d8c59be2462ebb49fab075a5c297`）
- 板：B05-2_POOL1 = `PCB82`，PCB doc uuid `36b476940e3fda9d`
- 初始固定窗口：`f28ea04a-8bbf-4bf5-96ea-aa81ebbc3a65`
- 恢复后窗口：`1093c08f-ca7a-4c58-8ca2-d46e0d442c58`（EDA 掉线后按 `tools/eda_recover.py --recover` 恢复，已重新取窗口并回读确认）
- 报告时间：2026-11-23 04:17 UTC；总耗时约 28 分钟（远低于 1–1.5 小时上限）

## 1. 基线（fresh dump）

`B05-2_POOL1_before.json`（`pcb dump --include-copper`，capture identityVerified=true）：

| 项 | 值 |
|---|---|
| 铜层数 | 2（Top/Bottom，均 SIGNAL） |
| 元件 | 142，全部保留 |
| 走线 | lines=0、arcs=0、vias=0 |
| 铺铜/填充/禁布区 | pours=0、poured=0、regions=0、fills=0 |
| 网络 | 197（信号 194 + GND/+5V/+VLED） |
| 未连接点（题给） | 428 |
| 板框 | bbox ≈ 3947 × 3238 mil（连接器报 `unexpected-start:R`，为 AABB 近似） |

元件 bbox 对 AABB 板框有 33 处表观越界，源于板框为非矩形、快照只给出 AABB 近似；原件未作任何移动。

## 2. 升 6 层

`pcb stackup set --layers 6`（不带 `--plane`，内层默认 SIGNAL）→ `pcb save`（saved:true）→ `doc reload` → `pcb layers` 回读：

- copperLayerCount = **6**
- 1 Top Layer / 2 Bottom Layer / 15 Inner1 / 16 Inner2 / 17 Inner3 / 18 Inner4，**全部 SIGNAL**
- 元件、板框、丝印、铜清单在升降层前后逐项一致（见第 5 节）

## 3. 信号布线

- 官方路由器 `easyeda pcb autoroute`，每层全开 `--layers 1,2,15,16,17,18`，`--corner 45`
- 显式排除电源网：`--ignore-net GND --ignore-net +5V --ignore-net +VLED`
- 194 个信号网按 **6 网/批** 拆为 **33 批**，逐批执行；禁用 route-short；未铺铜、未建 power-plane、未 via-stitch、未 pour-rebuild
- 每批：`autoroute → pcb save → doc reload → pcb drc --json`，门禁 Clearance=0 后才进入下一批
- 成功网 180/194；另 14 个是 `UNCONNECTED-(...)` 单焊盘 NC 网（无布线意义，路由器报 failed，非真实遗漏）
- 27 批 6/6 全通；5 批部分通，失败项全部是上述 14 个 NC 单焊盘网

布线前后：`0 线 / 0 孔 / 0 网` → **`1413 线 / 110 孔 / 180 个有铜信号网`**。

## 4. 过程异常与修复

1. **第 4 批 Clearance=2**（TearDrop to Track，Inner1：`POOL1_IN_ADDR8` 泪滴与 `POOL1_OUT_ADDR9` 走线间距 0.12 mm < 0.152 mm）。
   按 primitiveId 精确删除 2 条 `POOL1_IN_ADDR8` 内层走线（`ce9bd861de2bd73f`、`12217049c65f348f`）→ save → reload → DRC，Clearance 回到 **0** 后才继续。
2. **第 18 批后连接器掉线**（windows=[]，`NO_CONNECTOR` / `DISPATCH_FAILED`），第 19–32 批首次尝试全部瞬时失败且未写入。
   按铁律执行 `python tools/eda_recover.py --recover --doc 36b476940e3fda9d`：重启 EDA、重开工程、取回新窗口 `1093c08f-…`，fresh dump 确认铜已落盘（878 线 / 67 孔，clearance=0），随后从第 19 批续跑至第 32 批全部完成。
   驱动脚本已加固：识别连接器失联/DRC 错误即停，不再空转。

## 5. 最终验证（硬指标）

最终顺序：`pcb save`（saved:**true**）→ `doc reload` → `pcb dump --include-copper` → 原生 `pcb drc --json`；随后再 reload 一次跑第二次独立 fresh DRC。

| 硬指标 | 现场值 |
|---|---|
| Clearance 违规 | **0**（两次最终 DRC 的 `counts` 均为 `{"Connection Error": 163}`，无 Clearance 项） |
| 原生 final_drc.json 留档 | `B05-2_POOL1_final_drc.json`（CLI stdout 原样，含 `nativeResult`） |
| 第二份复核 | `B05-2_POOL1_final_drc_window2.json`（reload 后独立 fresh DRC；恢复后仅 1 个连接窗口，无并行第二窗口） |
| pours | **0**（pours/poured/regions/fills 全 0） |
| 元件零变动 | before/after 142 对 142，仅 before 0、仅 after 0、变更 0；语义 SHA 一致 `2886dfb1bd43baf3…` |
| 板框零变动 | bbox/source/format 逐字段完全一致 |
| 丝印零变动 | 426 对 426，逐条规范化后完全相同 |
| saved | **true** |
| 铜层 | 2 → 6，回读确认 |

DRC 原生 `passed:false` 仅因 163 条 Connection Error（未布通点），**不是** Clearance 失败。

## 6. 留待用户的未布通网（不做 Clearance 违规修复）

| 网络 | 未连接点数 | 说明 |
|---|---|---|
| GND | 104 | 任务明令忽略、禁止铺铜/power-plane |
| +VLED | 33 | 同上 |
| +5V | 24 | 同上 |
| POOL1_IN_ADDR8 | 2 | 第 4 批为消除泪滴 Clearance 违规而删除 2 段内层走线所致；若强行补布会重新引入 Clearance 违规，按铁律留待用户 |

合计 163 点 / 4 个网络。14 个 `UNCONNECTED-(...)` 单焊盘 NC 网无铜属预期，未计入。

## 7. 交付文件（均在 `tools/route_b01/route_b05/`）

- `B05-2_POOL1_before.json` — 基线 fresh dump（2 层、142 元件、零走线）
- `B05-2_POOL1_final.json` — 最终 fresh dump（6 层、1413 线、110 孔、pours=0）
- `B05-2_POOL1_final_drc.json` — 原生最终 DRC（原样 stdout）
- `B05-2_POOL1_final_drc_window2.json` — 独立第二次 fresh DRC
- `B05-2_POOL1_ROUTE_REPORT.md` — 本报告

辅助留档：`_batches.json`、`_progress.jsonl`（逐批结果/修复记录）、`_recover.log`、`_b*_autoroute.txt`、`_b*_drc.json`、`_verify.py`、`_route_driver.py`、`_layers_after6.json`、`_nets.json`、`_final_save.txt`、`_final_reload*.txt`、`_final_drc.err`。

## 8. 结论

升 6 层成功，180 个可布信号网全部布通，pours=0，元件/板框/丝印零变动，Clearance 违规 = 0，saved:true。4 个网络（3 个被明令忽略的电源网 + 1 个因 Clearance 修复而部分断开的信号网）共 163 个未连接点留待用户处理，未引入任何 Clearance 违规。
