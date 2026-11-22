# B03-1_MEMORY 六层信号布线报告（2026-11-22）

- 工程：`74CNN-BRD`，PCB doc `d760df1fa8af5bfc`
- **固定操作窗口**：`5f9bd39e-f5b5-4f99-a343-c37a86c1dc0e`（所有 easyeda 命令均显式 `--window`，网名加 `MSYS_NO_PATHCONV=1`；另用 `8c7aab56-2ea5-4eef-b1c5-87f345097295` 做独立复核）
- 基线快照：`B03-1_before.json`（save 前 fresh dump，含 copper）
- 最终快照：`B03-1_final.json`（save → doc reload → fresh dump）

## 1. 基线（fresh dump + 原生 DRC）

- 层数：**2 层**（启用铜层 1=Top、2=Bottom）
- 元件：**98/98 在板内**，anchor x∈[95,3822.5]、y∈[-3146,-250]，全部 y<0
- 走线/过孔/铺铜：**lines=0 / vias=0 / pours=0 / poured=0 / regions=0 / fills=0**
- 板框 bbox：`(-5,-3233.3465) → (3942.0079, 5)`；丝印 295 项
- DRC：`passed:false`，`counts = {"Connection Error": 491}`（电源 91：GND 43 / +5V 26 / +VLED 22；信号 400，分布于 121 个网），**Clearance Error 0（未出现该键）**

## 2. 升 6 层

- `pcb stackup set --layers 6`（**未传 --plane**，全部内层保持 SIGNAL）
- 回执：`ok:true`、`before.copperLayerCount=2`、`copperLayerCount=6`、`countVerified/layersVerified/verified=true`
- `pcb layers` 即时回读 + **save → doc reload 后再回读**：`copperLayerCount=6`，信号铜层 id = **1, 2, 15, 16, 17, 18**（Inner1~Inner4 全 SIGNAL）
- 最终 dump 中 `copperLayers=6` ✓

## 3. 信号布线执行

- 方法：`pcb autoroute --optimize completion --layers 1,2,15,16,17,18`，显式 `--ignore-net GND --ignore-net +5V --ignore-net +VLED`；**6 层全开，不动任何元件/板框/排针**
- 主批次：121 个信号网按 8 网/批共 **16 批**；每批 `autoroute → save → doc reload → pcb drc --json` 并门禁 Clearance=0。16 批 Clearance **全部=0**（证据 `_b03_batch_00..15_drc.json`、`_b03_route_progress.jsonl`）。
  - 批 13/14 官方 router 600s 预算内未应答（写状态 UNKNOWN），save→reload→DRC 确认连接数未变且 Clearance=0，未盲目重放；改为逐网重试。
- 逐网重试：`route_b03_retry.py`，每网独立 autoroute + 每网 save→reload→DRC 门禁。
  - 第一轮（100s/网）：16 网中 15 网布通；DATA5 一次 DRC 读取失败触发 rip-up + 单网重布，复核 Clearance 回 0。仅 MEM_NWE（J20201.56 @ (45,-470) ↔ U4027.5 @ (2814.9,-1379.3)，约 2800 mil 长 TH–TH）未通。
  - 第二轮（240s/网）：MEM_NWE 布通，Clearance=0。
- 未布通网：**无**（0 个）。无「留待用户处理」网，未出现需升级处理的难网。
- 产物：**1437 条走线 / 107 个过孔**，线宽全部 10 mil，走线覆盖铜层 1,2,15,16,17,18（六层全部实际使用）。

## 4. 最终验收（save → doc reload → fresh dump → DRC）

| 指标 | 基线 | 最终 | 结论 |
|---|---|---|---|
| 铜层数 | 2 | **6** | ✓ |
| Connection Error（总） | 491 | **91** | 仅剩电源网，禁令不布，不计入验收 |
| └ 信号网未连接点 | **400**（121 网） | **0** | ✓ 全部布通 |
| └ 电源网未连接点（GND 43 / +5V 26 / +VLED 22） | 91 | 91（未动） | 电源禁令保持 |
| 未布通信号网数 | 121 | **0** | ✓ |
| **Clearance Error** | 0 | **0** | ✓ |
| 走线 / 过孔 | 0 / 0 | 1437 / 107 | — |
| pours / poured / regions / fills | 0 / 0 / 0 / 0 | **0 / 0 / 0 / 0** | ✓ 未铺铜、未 power-planes、未 via-stitch、未 pour-rebuild |
| 元件（98 件 x/y/rotation/layer/primitiveId） | 基线 | **0 处差异** | ✓ |
| 板框 bbox | (-5,-3233.3465)→(3942.0079,5) | **完全一致** | ✓ |
| J20201（排针）/ LED / Q / R / RP / U | 原位 | **全部未动** | ✓ |
| 丝印条数 | 295 | 295 | ✓ |
| 走线角度 | — | H=449 / V=223 / 45°=765 / 其它=**0** | ✓ 全部 H/V/45° |
| saved（save → doc reload → fresh readback） | — | **saved:true** | ✓ |

### Clearance=0 证据

1. **最终原生 DRC**（固定窗口 `5f9bd39e`）：`counts={"Connection Error":91}`，`total=91`，violations 中**无任何 `Clearance` 规则项**。`_final_drc.json`
2. **独立第二窗口复核**（`8c7aab56`）：`counts={"Connection Error":91}`、Clearance violations=0。`_final_drc_window2.json`
3. **`pcb check --json --strict`**：`errors:0`、`clearance:0`、`danglingEnds:0`、`nonOrthogonal:0`、`duplicateSegments:0`、`viaInPad:0`、`copperNearEdge:0`；`passed:false` 仅由 185 条 WARN 触发（silkFlipped 77 / parallelCoupling 56 / silkOverPad 28 / silkOffBoard 21 / powerNotPoured 3），均为布局/丝印类提示，**非布线 Clearance 错误**。`_final_check.json`
4. 每批布线后均当场 DRC 门禁 Clearance=0，发现异常（DATA5 读取失败）即当批 rip-up + 单网重布修复至 0 后才继续。

## 5. 异常与恢复记录

- 多窗口并存：全程 `--window` 固定单一窗口 + `--doc d760df1fa8af5bfc` 双保险，网名路径转换由 `MSYS_NO_PATHCONV=1` 关闭；两窗口指向同一文档无需关闭任一窗口。
- 批 13/14 router 超时：按铁律不盲目重放，先 save→reload→DRC 确认写状态与 Clearance，再改逐网路由恢复，未引入任何 Clearance 违规。
- DATA5 一次 DRC JSON 读取失败（counts 缺失）被重试脚本按「Clearance 异常」处理，立即 rip-up + 单网重布，复核 Clearance=0、连接正常。
- 全程未铺铜、未 power-planes、未 via-stitch、未 pour-rebuild，pours 始终为 0。

## 6. 产物清单

- `B03-1_before.json` / `.capture.json`：基线 fresh dump
- `B03-1_final.json` / `.capture.json`：最终 fresh dump
- `_final_drc.json` / `_final_drc_window2.json`：两窗口最终 DRC
- `_final_check.json`：pcb check --strict 结果
- `_b03_route_progress.jsonl`：16 批布线逐批 Clearance/Connection 门禁记录
- `_b03_batch_00..15.txt` / `_b03_batch_00..15_drc.json`：逐批 autoroute 与 DRC 原始输出
- `_b03_retry_progress.jsonl`：逐网重试记录
- `route_b03_driver.py` / `route_b03_retry.py`：可复用的批量布线驱动（固定窗口 + 每批门禁）

## 结论

**B03-1_MEMORY 完成，可继续批量。** 升 6 层成功；信号网未连接点 400→0（全部 121 个信号网布通，未布通 0 网）；Clearance 现场两窗口实测均为 **0**；pours=0；98 元件、板框、J/LED/Q/R/RP/U 零变动；最终 `saved:true`。
