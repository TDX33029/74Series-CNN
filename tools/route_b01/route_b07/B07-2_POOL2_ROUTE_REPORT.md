# B07-2_POOL2 升6层 + 信号布线报告

- 工程：74CNN-BRD（projectUuid `86c1d8c59be2462ebb49fab075a5c297`）
- 目标 PCB：PCB33，documentUuid `000c8f570cc54920`
- 执行窗口：初 `c87d1f31-c20b-4ea7-af11-1dcd9af2a14d`，EDA 卡死恢复后重取为 `257c78b6-998a-4daf-b7d9-58c78642e830`（全部命令串行独占该窗口）
- 完成时间：2026-11-23 15:18（本地时间）

## 1. 基线（fresh dump）

`B07-2_POOL2_before.json` 现场抓取确认：

| 项目 | 数值 |
|---|---|
| 铜层数 | 2 |
| 元件 | 142（doc ready 两次采样稳定） |
| 已走线 | 0（tracks 0 / arcs 0 / vias 0） |
| 铺铜 / 填充 / 区域 | 0 / 0 / 0 |
| 丝印对象 | 426 |
| 信号网（≥2 焊盘，排除 GND/+5V/+VLED） | 180 网 / 428 连接点 |
| 基线 DRC | Clearance 0；Connection Error 589 |

板框为 AABB 近似（连接器报 `unexpected-start:R`），因此板边距离为近似值；元件位置按题设保持原样，未做任何移动。

## 2. 备份与异常恢复

- 改动前保存逻辑基线备份 `B07-2_POOL2_prechange_backup.json`（含 capture 元数据）。
- `project export-source` 触发连接器断连（EDA 卡死），按铁律执行 `tools/eda_recover.py --recover`；恢复后重新取窗口、重新打开 PCB33，并确认仍为 2 层、142 元件、零走线，然后才继续改动。
- 布线过程中批量 20 遇到第二次连接器重连，同样按恢复流程处理并重开文档。

## 3. 升 6 层

`pcb stackup set --layers 6`（未传 `--plane`，内层默认 SIGNAL）→ `pcb save` → `doc reload` → `pcb stackup show` 回读：

`copperLayerCount=6`，铜层 `1 Top`、`2 Bottom`、`15 Inner1`、`16 Inner2`、`17 Inner3`、`18 Inner4`，类型全部 `SIGNAL`。

## 4. 信号布线

- 官方路由器 `pcb autoroute`，全 6 铜层 `--layers 1,2,15,16,17,18`，角 45°，`--ignore-net GND --ignore-net +5V --ignore-net +VLED`；未使用 `route-short`，未铺铜、未建 power plane、未 via-stitch、未 pour-rebuild。
- 180 网按 6 网/批分 30 批；每批 `save → doc reload → pcb drc --json` 门禁，全程 Clearance/Short 类违例恒为 0，未发生需 rip-up 修复的批次。
- 批次 20 因窗口重连未写入，批次 29 路由器 10 分钟无应答（回读确认无铜落地），两批连同失败网 `LEDPWR_A` 在后续小批/单网重试中补布。
- 最终铜统计：tracks 1645，vias 137，arcs 0；层分布 1:46 / 2:400 / 15:214 / 16:374 / 17:277 / 18:334，6 层均实际使用。

## 5. 最终验收（save → doc reload → fresh dump → 原生 DRC）

| 硬指标 | 现场值 |
|---|---|
| 铜层数 | 6（回读确认） |
| 信号网布通 | 178 / 180（基线 0） |
| 未布通网 | 2：`LEDPWR_A`、`RESET_N`（到点标记留待用户；未引入任何 Clearance 违例） |
| DRC Clearance / Short | **0**（两次原生 DRC 均只有 165 条 Connection Error，无其他类别） |
| DRC Connection Error | 589 → 165 |
| pours / poured / fills / regions | 0 / 0 / 0 / 0 |
| 元件 / 板框 / 丝印 | 与基线逐字段完全一致（零变动） |
| save | `saved: true`（显式保存回执） |

`LEDPWR_A` 的路由器报告 `successNetsCount:0 / failedNets:[LEDPWR_A]`；`RESET_N` 在 90 秒预算内无应答且回读无铜落地。二者均保持无铜状态，不构成间距风险，留待用户在 EDA 中手工完成。

## 6. 交付文件（tools/route_b01/route_b07/）

- `B07-2_POOL2_before.json`（+ `.capture.json`）：fresh 基线快照
- `B07-2_POOL2_final.json`（+ `.capture.json`）：最终 fresh dump
- `B07-2_POOL2_final_drc.json`：原生原始最终 DRC（含 `nativeResult`）
- `B07-2_POOL2_final_drc_window2.json`：恢复后窗口（window2）第二次原生 DRC 原始输出
- `B07-2_POOL2_ROUTE_REPORT.md`：本报告
- 附：`B07-2_POOL2_prechange_backup.json` 改动前逻辑备份；`_batch_log.jsonl` / `_retry_log.jsonl` / `_last_try_out.log` 逐批门禁日志。
