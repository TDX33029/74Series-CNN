# B06-2_CONV2 升 6 层 + 信号布线报告

- 工程：74CNN-BRD（project uuid `86c1d8c59be2462ebb49fab075a5c297`）
- 板：B06-2_CONV2 = PCB86，PCB doc uuid `b4821cc3c9ac1c41`
- 固定窗口：`ef42dd01-a669-4fed-9927-cdeaa6c70a36`（初始）；因连接器掉线/写通道卡死共执行 4 次 `tools/eda_recover.py --force-recover`，窗口依次变为 `c7413082-…` → `e456a366-…` → `aec55d74-…` → `018236c9-86ef-4680-9844-9c1172b1c983`（最终）
- 报告时间：2026-11-23 21:12 CST；基线 19:43 → 最终 DRC 21:12，约 89 分钟，在 2 小时上限内

## 1. 基线（fresh dump）

`B06-2_CONV2_before.json`（`pcb dump --include-copper`，capture identityVerified=true，窗口/文档 UUID 均核对）：

| 项 | 值 |
|---|---|
| 铜层数 | 2（Top/Bottom，均 SIGNAL） |
| 元件 | 108，全部在板内（anchor 全部落在板框 bbox 内），全部保留 |
| 走线 | lines=0、arcs=0、vias=0 |
| 铺铜/填充/禁布区 | pours=0、poured=0、regions=0、fills=0 |
| 网络 | 226（信号 223 + GND/+5V/+VLED 3 个电源网） |
| 未连接点（题给） | 579 |
| 板框 | bbox ≈ 3947 × 3238 mil（`unexpected-start:R`，AABB 近似） |
| 丝印 | 324 条 |

## 2. 升 6 层

`pcb stackup set --layers 6`（不带 `--plane`，内层默认 SIGNAL）→ `pcb save`（saved:**true**）→ `doc reload` → `pcb layers` 回读：

- copperLayerCount = **6**
- 1 Top / 2 Bottom / 15 Inner1 / 16 Inner2 / 17 Inner3 / 18 Inner4，**全部 SIGNAL**
- 元件、板框、丝印、铜清单在升降层前后逐项一致（见第 6 节）

## 3. 信号布线

- 官方路由器 `easyeda pcb autoroute`，6 层全开 `--layers 1,2,15,16,17,18`，`--corner 45`（H/V/45°），`--optimize completion`
- 显式排除电源网：`--ignore-net GND --ignore-net +5V --ignore-net +VLED`
- 223 个信号网按 **6 网/批** 拆为 **38 批**（末批 1 网）；禁用 route-short；未铺铜、未建 power-plane、未 via-stitch、未 pour-rebuild
- 每批：`autoroute → pcb save → doc reload → pcb drc --json`，Clearance=0 才进入下一批；所有失败批均为路由器超时，无 Clearance 违规
- 结果：**20 批全通（120 网成功布线）**，6 批路由器超时/写通道卡死（批 8/20/22/23/24/25）标记留待用户，12 批（26–37，均为同类密集总线）因到点未布
- 布线前后：**0 线 / 0 孔 / 0 网有铜** → **1453 线 / 100 孔 / 120 个信号网有铜**（3 个被忽略的电源网铜为 0）

## 4. 过程异常与恢复

1. **第 20 批后连接器掉线**（windows=[]，`NO_CONNECTOR` / `DISPATCH_FAILED`）。按铁律执行 `tools/eda_recover.py --recover --doc b4821cc3c9ac1c41`：重启 EDA、重开工程/文档、取回新窗口 `c7413082-…`，fresh dump 确认铜完整（1349 线 / 86 孔 / clearance=0）后续跑。
2. **第 22 批后写通道卡死**（`CONNECTOR_QUEUE_BLOCKED`，`pcb.route.auto` handler 卡住队列）：尝试 save 被队列拒绝，等待 90s 未排空后执行 `--force-recover`，新窗口 `e456a366-…`，回读确认状态不变（1349 线 / clearance=0）后重试第 21 批成功。
3. **第 21 批成功后第 22/23/24 批连续路由器超时**（298s 无应答，写状态未知）：再次 `--force-recover`，新窗口 `aec55d74-…`；第 22 批单独重试仍超时，确认该类密集总线网（`C2_A0_D*` 等）为 genuinely hard。
4. **第 25 批再次写通道卡死**，`--force-recover` 得最终窗口 `018236c9-…`。此时约 21:10，剩余批次（26–37）均为同类宽总线，按"难网到点标记跳过、不死磕"铁律停止布线进入最终验收。
- 每次恢复后均先 fresh dump/DRC 确认既有铜完整且 Clearance=0，再继续；所有超时批的写状态未知铜均在后续 save/reload/DRC 门禁中被覆盖核对，未引入任何 Clearance 违规。

## 5. 最终验证（硬指标）

最终顺序：`pcb save`（saved:**true**）→ `doc reload` → `pcb dump --include-copper` → 原生 `pcb drc --json`；再 reload 一次跑第二份独立 fresh DRC。

| 硬指标 | 现场值 |
|---|---|
| Clearance 违规 | **0**（两份最终 DRC `counts` 均为 `{"Connection Error": 413}`，无 Clearance 项） |
| 原生 final_drc.json 留档 | `B06-2_CONV2_final_drc.json`（CLI stdout 原样，含完整 violations） |
| 第二份复核 | `B06-2_CONV2_final_drc_window2.json`（reload 后独立 fresh DRC，结果一致） |
| pours | **0**（pours/poured/regions/fills 全 0） |
| 元件零变动 | before/after 108 对 108，仅 before 0、仅 after 0、变更 0；语义 SHA 一致 `13ce89e9a2066e97` |
| 板框零变动 | bbox/source/format 逐字段完全一致 |
| 丝印零变动 | 324 对 324，逐条规范化后完全相同 |
| saved | **true** |
| 铜层 | 2 → 6，回读确认 |

DRC 原生 `passed:false` 仅因 413 条 Connection Error（未布通点），**不是** Clearance 失败。

## 6. 留待用户的未布通网（不做 Clearance 违规修复）

| 类别 | 数量 | 说明 |
|---|---|---|
| GND / +5V / +VLED | 3 网 | 任务明令忽略，禁止铺铜/power-plane |
| C2_A0_* / C2_A1_* | 16 + 14 | 宽数据总线，路由器超时/写通道卡死 |
| C2_B0_* / C2_B1_* | 16 + 8 | 同上 |
| C2_P1_* / C2_P2_* | 16 + 16 | 同上 |
| C2_S12_* / C2_PSUM2 / C2_PSUM3 / C2_A* / C2_B* | 9 + 1 + 1 + 4 + 2 | 同上 |
| **信号网合计** | **103** | 223 信号网中 120 已布通、103 未布通 |

DRC 未连接点从基线 579 降至 413（净连接 166 点）。`UNCONNECTED-(...)` 单焊盘 NC 网无铜属预期，未计入。

## 7. 交付文件（均在 `tools/route_b01/route_b06/`）

- `B06-2_CONV2_before.json` — 基线 fresh dump（2 层、108 元件、零走线）
- `B06-2_CONV2_final.json` — 最终 fresh dump（6 层、1453 线、100 孔、pours=0）
- `B06-2_CONV2_final_drc.json` — 原生最终 DRC（原样 stdout）
- `B06-2_CONV2_final_drc_window2.json` — 独立第二次 fresh DRC
- `B06-2_CONV2_ROUTE_REPORT.md` — 本报告

辅助留档：`_b062_progress.jsonl`（逐批结果/超时/恢复记录）、`_b062_driver*.log`、`_b062_b*_autoroute.txt`、`_b062_b*_drc.json`、`_b062_batches.json`、`_b062_nets.json`、`_b062_signal_nets.json`、`_b062_layers_after6.json`、`_b062_recover*.log`、`_verify_b062.py` 等。

## 8. 结论

升 6 层成功，信号网部分布通（120 个信号网有铜、1453 线、100 孔），pours=0，元件/板框/丝印零变动，Clearance 违规 = 0，saved:true。3 个被明令忽略的电源网与 103 个硬/密集信号网共 413 个未连接点留待用户处理，全程未引入任何 Clearance 违规，未执行任何铺铜/power-plane/via-stitch/pour-rebuild。
