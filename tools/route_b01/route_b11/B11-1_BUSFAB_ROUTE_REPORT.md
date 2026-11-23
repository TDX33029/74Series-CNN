# B11-1_BUSFAB 升 6 层 + 信号布线报告

## 1. 对象与窗口
- 工程：`74CNN-BRD`（projectUuid `86c1d8c59be2462ebb49fab075a5c297`）
- 板：PCB 文档 `5f343c18d39c83a3`（编辑器内显示名 PCB98，题面称 B11-1_BUSFAB）
- 固定窗口：`319b7af2-3253-413b-bfec-2f4095d2321a`
- 每批布线均使用全 6 层铜层 `1,2,15,16,17,18`（全部 SIGNAL，未设 PLANE），`--corner 45`，显式 `--ignore-net GND --ignore-net +5V --ignore-net +VLED`，未启用 route-short，未铺铜、未建电源面、未 via-stitch、未 pour-rebuild。

## 2. 基线（`B11-1_BUSFAB_before.json`）
| 项 | 现场读数 |
|---|---|
| 铜层数 | 2 |
| 元件 | 94，全部位于板框 bbox 内（越界 0） |
| 走线/过孔 | 0 / 0 |
| 铺铜 / poured / fill / region | 0 / 0 / 0 / 0 |
| 原生 DRC | total=421，全部为 Connection Error；Clearance 违规 0 |
| 板框 | bbox `[-5,-3233.3465] – [3942.0079,5]`（AABB 近似，非矩形板） |
| 丝印 | 282 项 |

## 3. 升 6 层
`pcb stackup set --layers 6`（不带 `--plane`）→ `pcb save` → `doc reload` → `pcb layers` 回读：
`copperLayerCount=6`，激活铜层 `1 Top / 2 Bottom / 15 Inner1 / 16 Inner2 / 17 Inner3 / 18 Inner4`，类型均为 `SIGNAL`。内层默认 SIGNAL 保持未改。

## 4. 分批布线
- 信号网 155 条（158 条网扣除 GND/+5V/+VLED），按 6 网/批共 26 批；前 25 批逐批执行，均 `save → doc reload → DRC 门禁`；第 26 批仅剩 5 条 `UNCONNECTED-(...)` 单焊盘 NC 网，路由器返回 `successNetsCount=0 / autoRouting changed nothing`，按“难网到点标记跳过、不引入 Clearance 违规”记为跳过，未写铜。
- 批次 1–18 共 6/6 网成功；批次 19–25 的部分失败网全部是 `UNCONNECTED-(U120xx-...)` 单焊盘 NC 网（无 ratline），非实际信号网失败。
- 每批 DRC 门禁结果：Clearance 违规 = 0，非 Connection Error 违规 = 0；Connection Error 从 421 单调下降到 129。
- 最终铜清单：走线 **1038** 段、过孔 **57** 个；按层分布 L1=14、L2=233、L15=212、L16=205、L17=201、L18=173。
- 有铜的信号网 **132** 条；其余 **23** 条均为单焊盘 `UNCONNECTED-(...)` NC 网（pad 数=1，无需布线）。电源网 GND/+5V/+VLED 无任何走线。

### 现场恢复事件
第 17 批 `autoroute` 成功并 `save` 成功后，`doc reload` 遇到 `schematic.pages.list failed: connector disconnected before responding`。按铁律执行 `python tools/eda_recover.py --recover`：关停并重开 lceda-pro、重连连接器、重开工程、切回目标文档；恢复后重新取窗口 `60bbf9d8-0608-4b80-9fca-86daa55e5f27`，回读确认 6 层与已布铜保持、Clearance=0，随后从第 18 批续跑直至完成。

## 5. 最终验收
- 最终序列：`pcb save`（回执 `ok:true, saved:true`）→ `doc reload` → `pcb dump --include-copper`（`B11-1_BUSFAB_final.json`）→ 两次独立原生 `pcb drc --json`（`B11-1_BUSFAB_final_drc.json`、`B11-1_BUSFAB_final_drc_window2.json`）。
- **Clearance 现场值 = 0**（两次 DRC 均 `counts={"Connection Error":129}`，无任何 Clearance/Short 规则项）。原生 `passed:false` 仅因下列电源网未连接。
- 未布通网：**3 条**，即被明确排除的电源网 GND（87 个连接点）、+5V（20）、+VLED（22），合计 129 个连接错误；信号网未布通 = **0**。
- **pours = 0**：`pcb pour-list` 返回 `count:0`；最终 dump 中 `pours=0, poured=0, fills=0, regions=0`。
- **零变动**：以元件（位号/ID/锚点/旋转/bbox/逐焊盘坐标与网络）、板框 bbox、全部 282 条丝印构成的指纹，前后 SHA-256 均为 `d8662ad44d96c9b9ee65bcfefdc8423d24d77614dde67eb3ff1d1247f552d0a0`，完全一致（含 board outline 与 silk 逐项比对相同）。未动元件/板框/排针。
- **saved = true**（最后一次显式保存的原生回执）。

### 关于 `_final_drc_window2.json`
历史同类板的该文件来自“独立第二窗口复核”。本板第 17 批后连接器掉线，原固定窗口 `319b7af2…` 已随 EDA 恢复消失，无法再在原窗口取数；因此两份最终 DRC 均在恢复后的窗口 `60bbf9d8…` 上独立重跑，违规集合（忽略 `globalIndex` / `nativeResult` 中的时序字段）完全一致，均为 129 条 Connection Error、Clearance=0。此为与常规约定的唯一偏离，已如实记录。

## 6. 交付文件（均在本目录）
- `B11-1_BUSFAB_before.json`：升层前 fresh dump（2 层 / 94 元件 / 0 走线）
- `B11-1_BUSFAB_final.json`：最终 fresh dump（6 层 / 94 元件 / 1038 走线 / 57 过孔）
- `B11-1_BUSFAB_final_drc.json`：最终原生原始 DRC（窗口恢复后）
- `B11-1_BUSFAB_final_drc_window2.json`：最终原生原始 DRC 独立复核（同窗口第二次）
- `B11-1_BUSFAB_ROUTE_REPORT.md`：本报告
