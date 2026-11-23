# B11-2_BUSFAB 升 6 层 + 信号布线报告

## 一、对象与窗口

- 工程：74CNN-BRD（projectUuid `86c1d8c59be2462ebb49fab075a5c297`）
- 板：B11-2_BUSFAB = PCB99，PCB docUuid `2e26629e9e9ccc81`
- 任务固定窗口：`1093c08f-ca7a-4c58-8ca2-d46e0d442c58`
- 第 17 批 `doc reload` 时连接器掉线（`windows=[]`），按铁律执行 `tools/eda_recover.py --recover --doc 2e26629e9e9ccc81`，恢复后重新取窗口 `319b7af2-3253-413b-bfec-2f4095d2321a` 并回读确认；后续全部命令使用新窗口。
- 全程 EDA 串行独占；网名含 `/` 的命令均加 `MSYS_NO_PATHCONV=1`。
- 改动前原始源码备份：`_B11_source_backup_before.json`（sourceSha256 `11ad2de37b71a03e744bc39b91dd83b370361dfe0d46ca3ca8c4af8c39953153`）。
- 总耗时约 13.5 分钟（12:20→12:34），远低于 1–1.5 小时上限。

## 二、基线（B11-2_BUSFAB_before.json）

`pcb dump --include-copper` fresh 采集，`identityVerified:true`，documentUuid=`2e26629e9e9ccc81`：

| 项 | 值 |
|---|---|
| 铜层数 | 2（Top/Bottom，均 SIGNAL） |
| 元件 | 91，中心全部落在板框 AABB 内，零移动 |
| 走线 | lines=0、arcs=0、vias=0 |
| 铺铜/填充/禁布区 | pours=0、poured=0、regions=0、fills=0 |
| 网络 | 128（信号 120 + GND/+5V/+VLED） |
| 未连接点（题给） | 265（信号）；原生 DRC 基线 354 条 Connection Error，Clearance=0 |
| 板框 | bbox ≈ 3947 × 3238 mil（连接器报 `unexpected-start:R`，AABB 近似；原件未动） |
| 丝印 | 273 项 |

## 三、升 6 层

`pcb stackup set --layers 6`（**未加** `--plane`，内层默认 SIGNAL）→ `pcb save`（saved:true）→ `doc reload` → `pcb layers` 回读：

- copperLayerCount = **6**
- 1 Top / 2 Bottom / 15 Inner1 / 16 Inner2 / 17 Inner3 / 18 Inner4，**全部 SIGNAL**
- 元件、板框、丝印、铜清单在升降层前后逐项一致（见第六节）。

## 四、分批信号布线

- 官方路由器 `easyeda pcb autoroute`，全层 `--layers 1,2,15,16,17,18`，`--corner 45`。
- 每批**显式** `--ignore-net GND --ignore-net +5V --ignore-net +VLED`。
- 120 个信号网按 **6 网/批** 拆为 **20 批**：60 个具名网（多脚优先）先布，60 个 `$5N*`/`$10N*` 网后布。
- **未使用** `route-short`；未铺铜、未建 power-plane、未 via-stitch、未 pour-rebuild。
- 每批 `autoroute → pcb save → doc reload → pcb drc --json`，门禁 Clearance=0 且 Short=0 且 saved:true 后才进入下一批；20/20 批门禁全绿。
- 路由器 20/20 批 `success:true`，**120/120 网全部布通，failedNets=[]**。

布线前后：`0 线 / 0 孔 / 0 个有铜网` → **`785 线 / 42 孔 / 120 个有铜信号网`**（角度审计 785/785 全为 H/V/45°）。

## 五、过程异常与恢复

- 第 17 批（`$5N1200` 等 6 网）autoroute 成功并 `saved:true` 落盘 16 条新线，但随后的 `doc reload` 时连接器掉线，DRC 未能解析；驱动立即停机未空转。
- 按铁律运行 `tools/eda_recover.py --recover --doc 2e26629e9e9ccc81`：重启 EDA、重开工程、重新取窗口 `319b7af2-…`。fresh dump 证实铜已持久化（753 线 / 42 孔），独立原生 DRC 为 113 条 Connection Error、无 Clearance，确认第 17 批干净。
- 将该批按恢复后证据标记通过，从第 18 批续跑至第 20 批，全部 6/6 成功，无 Clearance 违规。

## 六、最终验证（硬指标）

最终序列：`pcb save`（saved:**true**）→ `doc reload` → fresh dump → 原生 DRC → 再次 `doc reload` → 第二份独立原生 DRC。

| 硬指标 | 现场值 |
|---|---|
| Clearance 违规 | **0**（两份最终 DRC `counts` 均仅 `{"Connection Error": 89}`，Short=0） |
| 原生 final_drc.json 留档 | `B11-2_BUSFAB_final_drc.json`（CLI stdout 原样，含 `nativeResult`） |
| 第二份复核 | `B11-2_BUSFAB_final_drc_window2.json`（reload 后独立 fresh DRC，同为 Clearance=0） |
| pours / poured / regions / fills | **0 / 0 / 0 / 0** |
| 元件零变动 | 91 对 91，仅 before 0、仅 after 0、变更 0；语义 SHA 一致 `dee2f32737aa1649…` |
| 板框零变动 | bbox/source/format 逐字段完全一致 |
| 丝印零变动 | 273 对 273，逐条规范化后完全相同 |
| saved | **true** |
| 铜层 | 2 → 6，回读确认 |
| 信号网 | 120/120 全部有铜；电源网有铜 0 个 |
| 走线角度 | 785/785 全为 H/V/45° |

`passed:false` 仅因 89 条 Connection Error，**不是** Clearance 失败。

## 七、留待用户的未布通网（未引入 Clearance 违规）

| 网络 | 未连接点数 | 说明 |
|---|---|---|
| GND | 53 | 任务明令忽略，禁止铺铜/power-plane/via-stitch/pour-rebuild |
| +VLED | 22 | 同上 |
| +5V | 14 | 同上 |

合计 **3 网 / 89 点**，全部为被明令禁止的电源网；信号网零遗漏。

## 八、交付文件（均在 `tools/route_b01/route_b11/`）

- `B11-2_BUSFAB_before.json` — 基线 fresh dump（2 层 / 91 元件 / 零走线）
- `B11-2_BUSFAB_final.json` — 最终 fresh dump（6 层 / 785 线 / 42 孔 / pours=0）
- `B11-2_BUSFAB_final_drc.json` — 原生原始最终 DRC（未经改写）
- `B11-2_BUSFAB_final_drc_window2.json` — 恢复后新窗口的独立复核 DRC（原生原始）
- `B11-2_BUSFAB_ROUTE_REPORT.md` — 本报告

辅助留档：`_B11_source_backup_before.json`、`_batches.json`、`_progress.jsonl`（逐批 save/reload/DRC 门禁记录）、`_recover.log`、`_b*_autoroute.txt`、`_b*_drc.json`、`_route_driver.py`、`_make_batches.py`、`_verify.py`、`_verify_out.txt`、`_layers_after6.json`、`_stackup6_*.txt`、`_final_save.txt`、`_final_reload*.txt`。

## 九、结论

升 6 层成功，120 个信号网全部布通（785 线 / 42 孔，H/V/45°），pours=0，元件/板框/丝印零变动，Clearance 违规 = 0，saved:true。3 个被明令忽略的电源网共 89 个未连接点留待用户在后续电源方案中处理，全程未引入任何 Clearance 违规。
