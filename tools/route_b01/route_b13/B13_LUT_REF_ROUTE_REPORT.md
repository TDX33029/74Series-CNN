# B13_LUT_REF 升 6 层 + 信号布线报告

## 一、对象与窗口

- 工程：74CNN-BRD（projectUuid `86c1d8c59be2462ebb49fab075a5c297`）
- 板：B13_LUT_REF，PCB docUuid `af41eacfd0e7736e`
- 初始固定窗口：`0873864c-2ef0-46af-ad1d-6b153c0f476b`
- batch16 的 `doc reload` 触发连接器掉线，按铁律执行 `tools/eda_recover.py --recover --doc af41eacfd0e7736e`；恢复后重新取窗口为 `f28ea04a-8bbf-4bf5-96ea-aa81ebbc3a65`，后续所有命令均使用该新窗口。
- 全程 EDA 串行独占，网名含 `/` 的命令均加 `MSYS_NO_PATHCONV=1`。
- 改动前原始源码备份：`_B13_source_backup_before.json`（sourceSha256 `e84f497337d34ebd78e29498c37ec624eac824261bbfe84df683f09a58206236`）。

## 二、基线（B13_LUT_REF_before.json）

- 2 铜层；104 元件；`routedLines=0`，lines/arcs/vias/pours/poured/fills/regions 全为 0。
- 身份回读 `identityVerified:true`，documentUuid=`af41eacfd0e7736e`。
- 板框为 AABB 近似（outline format `unexpected-start:R`），属于连接器已知限制；元件/板框/丝印全程未被改动。
- DRC 基线：330 条 Connection Error，Clearance Error=0。

## 三、升层

- `pcb stackup set --layers 6`（未加 `--plane`，内层默认 SIGNAL）→ `pcb save`（saved:true）→ `doc reload` → `pcb layers` 回读。
- 回读：copperLayerCount=6；实际铜层 1/2（TOP/BOTTOM）+ 15/16/17/18（Inner1–4）全部 SIGNAL。

## 四、分批自动布线

- 命令形态：`pcb autoroute --layers 1,2,15,16,17,18 --ignore-net GND --ignore-net +5V --ignore-net +VLED --net <6 网>`。
- `--ignore-net GND/+5V/+VLED` 每批显式传入；**未使用** `route-short`；未铺铜、未建 power-plane、未 via-stitch、未 pour-rebuild。
- 信号网口径：≥2 焊盘且非电源网，共 115 网（16 条 `/LUT_A*`（4 脚）、16 条 `/ROM_*`、6 条 `A0–A5`、2 条 LATCH、CE_N/OE_N、72 条 `$1N*`）。
- 共 20 批（batch01 试跑 + batch02–20），每批 6 网（末批 1 网）；路由器 114/115 网成功，`LUT_OE_N` 在 batch04 失败。
- 每批均 `save → doc reload → DRC` 门禁：Clearance Error 全程为 0，Short 为 0；Connection Error 由 330 逐步降到 68。
- batch16 保存成功（saved:true）但 reload 时连接器掉线，DRC 未能解析；按恢复流程重启后 fresh dump 证实 batch16 铜已持久化（558 tracks/42 vias），继续 batch17–20。

## 五、难网修复

- `LUT_OE_N`（U11001.22 @ (92.9,-870) ↔ U11002.22 @ (92.9,-2400)）官方路由器二次重试仍失败。
- 现场读取确认 TOP/BOTTOM 在该走廊无铜，且 x≈140、x≈215 两条竖直通道无通孔/过孔冲突；在 TOP（layer 1）手工布三段正交线：
  (92.9,-870)→(215,-870)→(215,-2400)→(92.9,-2400)，宽 10 mil。
- 修复后 `save → doc reload → DRC`：LUT_OE_N 2 条 Connection Error 清零，未引入 Clearance 违规。

## 六、最终验收

最终序列：`pcb save`（saved:true）→ `doc reload`（status=passed，saved=true）→ fresh dump → 原生 DRC ×2。

| 硬指标 | 现场值 |
|---|---|
| Clearance Error | **0**（两份最终 DRC 均为 0） |
| pours / poured / fills / regions | **0 / 0 / 0 / 0** |
| 铜层 | 6（1,2,15,16,17,18 全 SIGNAL） |
| 元件 | 104，与基线逐件坐标/旋转/层/焊盘完全一致（零变动） |
| 板框 | 与基线完全一致（零变动） |
| 丝印 | 312 项，与基线完全一致（零变动） |
| saved | **true** |
| 走线 | 614 tracks + 42 vias；角度审计 614/614 全为 H/V/45° |
| 信号网 | 115/115 全部有铜 |

- 最终 DRC 剩余 66 条 Connection Error，全部来自禁令电源网：GND 35、+VLED 24、+5V 7。这三网按铁律不布、不铺铜，留给用户在后续电源方案中处理。
- 上述 Connection Error 不影响 Clearance=0 硬指标；`passed:false` 仅因电源网未连通。

## 七、证据文件（tools/route_b01/route_b13/）

- `B13_LUT_REF_before.json` — fresh dump 基线（2 层/104 元件/零走线）
- `B13_LUT_REF_final.json` — 最终 fresh dump（6 层/614 tracks/42 vias/pours=0）
- `B13_LUT_REF_final_drc.json` — 原生原始最终 DRC（未经改写）
- `B13_LUT_REF_final_drc_window2.json` — 恢复后新窗口的独立复核 DRC（原生原始）
- `B13_LUT_REF_ROUTE_REPORT.md` — 本报告
- 辅助证据：`_route_log.jsonl`（逐批 save/reload/DRC 门禁记录）、`_B13_source_backup_before.json`（改动前源码备份）、各批 `_*_drc*.tmp` 与 `_*_autoroute.tmp`。
