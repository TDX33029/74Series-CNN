# B09-6_FC2 六层升级 + 信号布线最终报告

- 日期：2026-11-23
- 工程：74CNN-BRD，PCB 名 PCB120，doc uuid `dc4f2f8110611757`
- 窗口：原固定窗口 `645f551c-89fb-4c50-a293-6e6a07d66080`；第 13 批后连接器断连，按铁律恢复并重取窗口 `df24e3d9-5469-4660-b86a-87d218947270`
- 范围：仅本板；未动元件 / 板框 / 排针 / 丝印 / 规则；电源网 GND / +5V / +VLED 未铺铜、未 power-plane、未 via-stitch、未 pour-rebuild
- 总耗时：约 25 分钟（15:51–16:16，远低于 1–1.5 小时上限）

## 1. 硬指标结果（以原始 DRC / fresh dump 为准）

| 指标 | 基线 | 最终 | 判定 |
|---|---|---|---|
| 铜层数 | 2 | **6**（1/2/15/16/17/18 全 SIGNAL，`copperLayerCount=6`） | PASS |
| 元件 / 板内 | 104 / 104 | **104 / 104** | PASS |
| 信号网未连接点 | **371**（168 个信号网） | **0** | PASS |
| 电源网未连接点 | 214 | 214（用户手动处理） | 不在本次范围 |
| Clearance Error | 0 | **0**（两份独立原生 DRC 均为 0） | PASS |
| 其它 DRC 违规 | 0 | **0**（两份 DRC counts 仅 `Connection Error: 214`，全为电源网） | PASS |
| 走线 / 过孔 | 0 / 0 | **1353 / 70** | — |
| pours / poured / fills / regions | 0 | **0 / 0 / 0 / 0** | PASS |
| 走线角度 | — | **1353/1353 = 100% H/V/45°**（H=384, V=255, D45=714, OTHER=0） | PASS |
| 元件 / 板框 / 丝印 / 规则零变动 | — | **全量逐项 diff = 0**（104 元件全字段含焊盘/net；outline；silk；rules） | PASS |
| saved | — | **true** | PASS |

两份最终原生 DRC 均为 `counts = {"Connection Error": 214}`，214 条全部属于 GND / +5V / +VLED 电源网；无任何 Clearance / Physical / 其它违规。按电源网禁令未做任何铺铜动作，故这些点留待用户。

## 2. 执行过程

1. **基线**：`pcb dump --include-copper` fresh 快照，确认 2 层、104 元件全在板内 bbox、走线/过孔/铺铜均为 0（留档 `B09-6_FC2_before.json`，另存备份副本）。原生 DRC 基线为 585 个未连接点，其中信号 371、电源 214。
2. **升层**：`pcb stackup set --layers 6`（不带 `--plane`，内层默认 SIGNAL）→ `pcb save` → `doc reload` → `pcb layers` 回读 `copperLayerCount=6`，1/2/15/16/17/18 均为 SIGNAL。升层后 DRC 仍为 585 点、Clearance=0。
3. **分批布线**：按基线 DRC 提取 168 个信号网，按端点数降序分为 28 批（6 网/批）。每批执行
   `pcb autoroute --layers 1,2,15,16,17,18 --optimize completion --net <6 nets> --ignore-net GND --ignore-net +5V --ignore-net +VLED`
   → `pcb save` → `doc reload` → `pcb drc --json`，逐批 Clearance=0 门禁。信号未连接点按批递减：371 → 345 → 326 → … → 24 → 12 → **0**；每批 saved=true、reloaded=true、rc=0。未使用 `route-short`。
4. **异常恢复**：第 13 批保存后 reload 触发连接器断连（原生 DRC 返回 `DISPATCH_FAILED`，非真实违例）。按铁律用 `tools/eda_recover.py --recover --doc dc4f2f8110611757` 恢复，重开工程并重取窗口；恢复后 fresh dump 确认铜未丢（686 轨 / 25 过孔 / 0 铺铜）、原生 DRC 真实 Clearance=0、信号点 168（该批实际已布通 12 点）。随后从第 14 批继续至第 28 批。
5. **难网/跳过**：本次无难网跳过，所有 168 个信号网全部布通。
6. **最终验收**：`pcb save`（`saved:true`）→ `doc reload`（saved → closed → reopened）→ `pcb dump --include-copper` fresh dump → 两次原生 `pcb drc --json`（原始输出分别留档）。

## 3. 留待用户处理

- **电源网 GND / +5V / +VLED**：共 214 个未连接点，按禁令未铺铜 / 未 power-plane / 未 via-stitch，需用户在 EDA GUI 手动处理。
- 无未布通信号网；无 Clearance 违规；无难网跳过。

## 4. 交付文件（均在本目录）

| 文件 | 内容 |
|---|---|
| `B09-6_FC2_before.json` | 布线前 fresh dump（2 层、104 元件在板内、零走线） |
| `B09-6_FC2_final.json` | 最终 save→reload 后 fresh dump（6 层、1353 轨、70 过孔、0 铺铜） |
| `B09-6_FC2_final_drc.json` | 最终原生 DRC 原始输出 |
| `B09-6_FC2_final_drc_window2.json` | 独立第二次原生 DRC 原始输出（复核 Clearance=0） |
| `B09-6_FC2_ROUTE_REPORT.md` | 本报告 |
| `B09-6_FC2_signal_nets.json`、`_b09_route_driver.py`、`logs/`、`_route_progress.jsonl`、`_verify_nochange.py` | 网表、分批驱动脚本与逐批原始日志/门禁证据、零变动复核脚本 |

## 5. 独立复核记录

主控侧用 `tools/route_b01/batch_verify.py`、`verify_board_signal.py` 与本目录 `_verify_nochange.py` 直接解析原始 DRC / fresh dump，不采信代理文字：

- 两份 DRC 均 `Clearance=0、信号网未连接=0、电源网=214、其它=0`；
- fresh dump 为 `元件=104、板内=104、层数=6、走线=1353、过孔=70、铺铜=0`；
- 104 元件（含每个焊盘的 primitiveId / net / 坐标）、板框 bbox、全部丝印、规则配置与基线逐项完全一致，差异 0；固定对象 83 个差异 0；
- 走线角度 100% H/V/45°，无非标准角度；
- 最终 `saved:true`。
