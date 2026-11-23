# B08-6_FC1 六层升级 + 信号布线最终报告

- 日期：2026-11-23
- 工程：74CNN-BRD，PCB 名 PCB115，doc uuid `6caed05b388ce0db`
- 窗口：原固定窗口 `257c78b6-998a-4daf-b7d9-58c78642e830`；EDA 崩溃恢复后重取窗口 `645f551c-89fb-4c50-a293-6e6a07d66080`
- 范围：仅本板；未动元件 / 板框 / 排针 / 丝印；电源网 GND / +5V / +VLED 未铺铜、未 power-plane、未 via-stitch、未 pour-rebuild
- 总耗时：约 25 分钟（远低于 1–1.5 小时上限）

## 1. 硬指标结果（以原始 DRC / fresh dump 为准）

| 指标 | 基线 | 最终 | 判定 |
|---|---|---|---|
| 铜层数 | 2 | **6**（1/2/15/16/17/18 全 SIGNAL） | PASS |
| 元件 / 板内 | 101 / 101 | **101 / 101** | PASS |
| 信号网未连接点 | **318**（138 个信号网） | **0** | PASS |
| 电源网未连接点 | 203 | 203（用户手动处理） | 不在本次范围 |
| Clearance Error | 0 | **0**（两份独立原生 DRC 均为 0） | PASS |
| 走线 / 过孔 | 0 / 0 | **986 / 42** | — |
| pours / poured / fills / regions | 0 | **0 / 0 / 0 / 0** | PASS |
| 走线角度 | — | **986/986 = 100% H/V/45°** | PASS |
| 元件 / 板框 / 丝印 / 规则零变动 | — | **全量逐项 diff = 0** | PASS |
| saved | — | **true** | PASS |

最终 DRC `counts = {"Connection Error": 203}`，203 条全部属于 GND / +5V / +VLED 电源网；无任何 Clearance / Physical / 其它违规。

## 2. 执行过程

1. **基线**：`pcb dump --include-copper` fresh 快照，确认 2 层、101 元件全在板内、走线/过孔/铺铜均为 0（留档 `_before.json`）。
2. **升层**：`pcb stackup set --layers 6`（不带 `--plane`，内层默认 SIGNAL）→ `pcb save` → `doc reload` → `pcb layers` 回读 `copperLayerCount=6`，1/2/15/16/17/18 均为 SIGNAL。
3. **分批布线**：按基线 DRC 提取 138 个信号网，按端点数降序分为 23 批（6 网/批）。每批执行
   `pcb autoroute --layers 1,2,15,16,17,18 --optimize completion --net <6 nets> --ignore-net GND --ignore-net +5V --ignore-net +VLED`
   → `pcb save` → `doc reload` → `pcb drc --json`，逐批 Clearance=0 门禁（22 批 rc=0，累计路由器耗时约 629 秒）。信号未连接点按批递减：318 → 289 → 265 → … → 26 → 14 → 2。
4. **异常恢复**：第 15 批 reload 后连接器断连（原生 DRC 返回 `DISPATCH_FAILED`，非真实 0 违例）。按铁律用 `tools/eda_recover.py --recover --doc 6caed05b388ce0db` 恢复，重开工程并重取窗口；恢复后 fresh dump 确认铜未丢（667 轨 / 23 过孔 / 0 铺铜）、原生 DRC 真实 Clearance=0、信号点 86。随后重跑第 15 批并继续第 16–22 批。
5. **最后一网**：`FC_MX1_15`（U9112.12 ↔ U9116.14，两 PTH 焊盘同 x=1844.4、相距 615 mil，中间夹 5 个异网焊盘）官方 router 反复失败。先尝试 L1 直连发现穿过 U9112_9/GND/+5V 焊盘产生 10 条 Clearance，**已立即按 primitiveId 删除并 reload+DRC 复位到 0**；随后改用 L1 三段折线绕行：
   `(1844.4,-2030.3)→(1900,-2030.3)→(1900,-1415.1)→(1844.4,-1415.1)`，10 mil 线宽、标准 H/V 角度。save→reload→DRC 后该网连通，信号未连接点归零、Clearance 仍为 0。
6. **最终验收**：`pcb save`（`saved:true`）→ `doc reload`（saved → closed → reopened）→ `pcb dump --include-copper` fresh dump → 原生 `pcb drc --json`（两份原始输出分别留档）。

## 3. 留待用户处理

- **电源网 GND / +5V / +VLED**：共 203 个未连接点，按禁令未铺铜 / 未 power-plane / 未 via-stitch，需用户在 EDA GUI 手动处理。
- 无未布通信号网；无 Clearance 违规；无难网跳过。

## 4. 交付文件（均在本目录）

| 文件 | 内容 |
|---|---|
| `B08-6_FC1_before.json` | 布线前 fresh dump（2 层、101 元件在板内、零走线） |
| `B08-6_FC1_final.json` | 最终 save→reload 后 fresh dump（6 层、986 轨、42 过孔、0 铺铜） |
| `B08-6_FC1_final_drc.json` | 最终原生 DRC 原始输出 |
| `B08-6_FC1_final_drc_window2.json` | 独立第二次原生 DRC 原始输出（复核 Clearance=0） |
| `B08-6_FC1_ROUTE_REPORT.md` | 本报告 |
| `B08-6_FC1_signal_nets.json`、`_b08_route_driver.py`、`logs/`、`_route_progress.jsonl` | 网表、分批驱动脚本与逐批原始日志/门禁证据 |

## 5. 独立复核记录

主控侧用 `tools/route_b01/batch_verify.py` 与 `verify_board_signal.py` 直接解析原始 DRC / fresh dump，不采信代理文字：
两份 DRC 均 `Clearance=0、信号网未连接=0、电源网=203、其它=0`；fresh dump 为 `元件=101、板内=101、层数=6、走线=986、过孔=42、铺铜=0`；固定对象 83 个差异 0；全量 101 元件（含焊盘/net）、板框 bbox、303 条丝印、规则配置与基线逐项完全一致。
