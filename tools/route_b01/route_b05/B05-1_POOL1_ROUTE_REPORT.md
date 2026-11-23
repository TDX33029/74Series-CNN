# B05-1_POOL1 升 6 层 + 信号布线报告

- 工程：74CNN-BRD（project uuid `86c1d8c59be2462ebb49fab075a5c297`）
- 板：B05-1_POOL1 = PCB23，PCB doc uuid `dac4249e06312b35`
- 初始固定窗口：`df24e3d9-5469-4660-b86a-87d218947270`
- 恢复后窗口：`f8898ff2-6bc2-49de-b8a0-5047e8bcb389`（第 19 批后连接器掉线，按 `tools/eda_recover.py --recover` 恢复，重开工程/文档并重取窗口）
- 报告时间：2026-11-23 17:50 CST；总耗时约 89 分钟（16:20 基线 → 17:49 最终 DRC），在 1–1.5 小时上限内

## 1. 基线（fresh dump）

`B05-1_POOL1_before.json`（`pcb dump --include-copper`，capture identityVerified=true，窗口/文档 UUID 均核对）：

| 项 | 值 |
|---|---|
| 铜层数 | 2（Top/Bottom，均 SIGNAL） |
| 元件 | 158，全部在板内、全部保留 |
| 走线 | lines=0、arcs=0、vias=0 |
| 铺铜/填充/禁布区 | pours=0、poured=0、regions=0、fills=0 |
| 网络 | 259（信号 256 + GND/+5V/+VLED） |
| 未连接点（题给） | 584 |
| 板框 | bbox ≈ 3947 × 3238 mil（连接器报 `unexpected-start:R`，AABB 近似） |
| 丝印 | 475 条 |

## 2. 升 6 层

`pcb stackup set --layers 6`（不带 `--plane`，内层默认 SIGNAL）→ `pcb save`（saved:**true**）→ `doc reload` → `pcb layers` 回读：

- copperLayerCount = **6**
- 1 Top Layer / 2 Bottom Layer / 15 Inner1 / 16 Inner2 / 17 Inner3 / 18 Inner4，**全部 SIGNAL**
- 元件、板框、丝印、铜清单在升降层前后逐项一致（见第 6 节）

## 3. 信号布线

- 官方路由器 `easyeda pcb autoroute`，6 层全开 `--layers 1,2,15,16,17,18`，`--corner 45`（H/V/45°），`--optimize completion`
- 显式排除电源网：`--ignore-net GND --ignore-net +5V --ignore-net +VLED`
- 256 个信号网按 **6 网/批** 拆为 **43 批**，逐批执行；禁用 route-short；未铺铜、未建 power-plane、未 via-stitch、未 pour-rebuild
- 每批：`autoroute → pcb save → doc reload → pcb drc --json`，Clearance=0 才进入下一批
- 结果：40 批路由器成功（31 批 6/6 全通，9 批部分通），3 批因路由器超时标记留待用户；每批 DRC 门禁均 Clearance=0
- 布线前后：**0 线 / 0 孔 / 0 网** → **2431 线 / 173 孔 / 227 个有铜网**（其中 3 个被忽略的电源网铜为 0）

## 4. 过程异常与修复

1. **解析器缺陷（启动时）**：首版驱动误判 autoroute 回包结构，把成功的第 0 批标成 `router not ok`。原始回包证实 6/6 成功（126 线/6 孔），已修正解析器并把该批进度记录校正为真实值；该批 DRC 始终 Clearance=0。
2. **第 19 批后连接器掉线**（windows=[]，`NO_CONNECTOR` / `DISPATCH_FAILED`），第 19 批铜已落盘且保存。按铁律执行 `python tools/eda_recover.py --recover --doc dac4249e06312b35`：重启 EDA、重开工程与文档、取回新窗口 `f8898ff2-…`，fresh dump 确认铜完整（1197 线 / 76 孔 / clearance=0），随后续跑。
3. **第 20/34/36 批路由器超时**（`pcb.route.auto` 598s 无应答，写状态未知）。每批均先 fresh readback 确认无铜落盘、EDA 正常，再标记 left-to-user 并跳过；后续批次把单次路由器预算收敛到 5 分钟，避免单批复死整体进度。
4. **第 41 批 Clearance=2**（TearDrop to Track，Inner1：`/B05_S05_POOL1/NMEM_DONE` 两条内层走线 `f2c45d655b530402`、`ed249b4336a82042` 的泪滴距 `/B05_S05_POOL1/S_WT` 0.138mm < 0.152mm）。按 primitiveId 精确删除这 2 条内层走线 → save → reload → DRC，Clearance 回到 **0** 后才继续；`NMEM_DONE` 因此剩余 2 点未连通，按铁律留待用户，不强行补布引入违规。

## 5. 最终验证（硬指标）

最终顺序：`pcb save`（saved:**true**）→ `doc reload` → `pcb dump --include-copper` → 原生 `pcb drc --json`；再 reload 一次跑第二份独立 fresh DRC。

| 硬指标 | 现场值 |
|---|---|
| Clearance 违规 | **0**（两份最终 DRC `counts` 均为 `{"Connection Error": 261}`，无 Clearance 项） |
| 原生 final_drc.json 留档 | `B05-1_POOL1_final_drc.json`（CLI stdout 原样，含完整 violations） |
| 第二份复核 | `B05-1_POOL1_final_drc_window2.json`（reload 后独立 fresh DRC，结果一致） |
| pours | **0**（pours/poured/regions/fills 全 0） |
| 元件零变动 | before/after 158 对 158，仅 before 0、仅 after 0、变更 0；语义 SHA 一致 `5f3e84fe140a1534` |
| 板框零变动 | bbox/source/format 逐字段完全一致 |
| 丝印零变动 | 475 对 475，逐条规范化后完全相同 |
| saved | **true** |
| 铜层 | 2 → 6，回读确认 |

DRC 原生 `passed:false` 仅因 261 条 Connection Error（未布通点），**不是** Clearance 失败。

## 6. 留待用户的未布通网（不做 Clearance 违规修复）

| 网络 | 未连接点数 | 说明 |
|---|---|---|
| GND | 155 | 任务明令忽略、禁止铺铜/power-plane |
| +VLED | 33 | 同上 |
| +5V | 43 | 同上 |
| /B05_S05_POOL1/S_RD | 5 | 第 36 批路由器超时跳过 |
| /B05_S05_POOL1/RUN | 4 | 同上 |
| /B05_S05_POOL1/D_INIT | 3 | 同上 |
| $2N899 / $2N905 / $2N911 / $2N947 / $2N953 / $2N965 | 各 2 | 第 20 批路由器超时跳过 |
| $2N986 | 2 | 第 14 批部分通，余点未布 |
| /B05_S05_POOL1/D_RUN | 2 | 第 36 批路由器超时跳过 |
| /B05_S05_POOL1/NMEM_DONE | 2 | 第 41 批为消除泪滴 Clearance 违规删除 2 段内层走线所致 |

合计 261 点 / 15 个网络（3 个电源网 231 点 + 12 个信号网 30 点）。`UNCONNECTED-(...)` 单焊盘 NC 网无铜属预期，未计入。

## 7. 交付文件（均在 `tools/route_b01/route_b05/`）

- `B05-1_POOL1_before.json` — 基线 fresh dump（2 层、158 元件、零走线）
- `B05-1_POOL1_final.json` — 最终 fresh dump（6 层、2431 线、173 孔、pours=0）
- `B05-1_POOL1_final_drc.json` — 原生最终 DRC（原样 stdout）
- `B05-1_POOL1_final_drc_window2.json` — 独立第二次 fresh DRC
- `B05-1_POOL1_ROUTE_REPORT.md` — 本报告

辅助留档：`_b051_progress.jsonl`（逐批结果/超时/修复记录）、`_b051_driver.log`、`_b051_driver2.log`、`_b051_driver3.log`、`_b051_driver4.log`、`_b051_driver5.log`、`_b051_recover.log`、`_b051_b*_autoroute.txt`、`_b051_b*_drc.json`、`_b051_batches.json`、`_b051_nets.json`、`_verify_b051.py`、`_route_driver_b051.py`、`_b051_layers_after6.json`、`_b051_final_save.txt`、`_b051_final_reload*.txt`、`_b051_final_drc.err`。

## 8. 结论

升 6 层成功，信号网大规模布通（227 个网有铜、2431 线、173 孔），pours=0，元件/板框/丝印零变动，Clearance 违规 = 0，saved:true。3 个被明令忽略的电源网与 12 个硬/部分信号网共 261 个未连接点留待用户处理，全程未引入任何 Clearance 违规。
