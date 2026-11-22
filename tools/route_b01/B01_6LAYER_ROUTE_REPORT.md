# B01_SUPERVISOR 完全清除 → 升 6 层 → 整板重布线 交付报告

- 工程/文档：`74CNN-BRD` / B01 PCB `uuid=564310954c577de3`
- 工具：easyeda CLI v1.19.0 / 连接器 1.19.0 / EasyEDA Pro 4.1.105
- 纪律：所有写操作带 `--project 74CNN-BRD --doc 564310954c577de3`，串行，写后 save+reload+回读；连接器 degraded 时先轻读验证再决定是否重试；不动其他板/元件布局/固定对象
- 结论：**成功**。Clearance Error = 0（硬指标达成）、6 层结构稳定、saved:true、199 多脚网布通 190（95.5%）、泪滴归零、99 固定对象与板框零变化。

---

## 0. 清除前当前状态（现场复核）

| 项目 | 值 |
|---|---|
| 铜层 | 4（Top1/Bottom2/Inner1=15/Inner2=16，Inner3/4=17/18 未启用） |
| tracks / vias | 1069 / 70 |
| DRC | `{"Connection Error":591}`，Clearance Error=0 |
| 其中 Teardrop 类 Connection Error | 140 / 591 |
| 元件 | 125；固定对象 LED/Q/R/RP/J 共 99；板框 bbox `(-5,-3233.3465)-(3942.0079,5)` |

## 1. 任务1：完全清除走线 + 铜 + 泪滴

### 1.1 dry-run（`pcb clear --only routing,copper --dry-run`）
- `deleted = {tracks:1069, vias:70}`，`total=1139`，`scopes=["routing","copper"]`，`preserveOutline=true`，`includeLocked=false`。

### 1.2 实际执行（`pcb clear --only routing,copper`，默认 verify pass）
- `pass1`: 删除 tracks=1069、vias=70
- `pass2`（reload 后重清）: 删除 0（**无 reload 后 materialize 残留**）
- `remainingAfterVerify`: `total=0`；`verified=true`
- 回读 `pcb track-list count=0`、`pcb via-list count=0`

### 1.3 清除后 DRC（save+reload 后）
- `{"Connection Error":438}`（591 → 438），**Teardrop 类 Connection Error 140 → 0**，Clearance Error=0。
- 说明：CLI clear 删除了 enumerate 得到的 1139 个对象；原生 TEARDROP 属 DRC 引擎内部对象，CLI 无法枚举/删除。随后**用户经 EDA 界面「工具 → 泪滴 → 移除并应用」手动完全清除全部残留泪滴**（方法见 `TEARDROP_CLEAR_METHOD.md`），再次回读确认 Teardrop=0。
- 元件/固定对象/板框零变化（clear 范围仅 routing,copper，未含 components，保留板框）。

## 2. 任务2：升级为 6 层板

- `pcb stackup set --layers 6` → `ok:true`，`before.copperLayerCount=4`，`after=6`；`countVerified/layersVerified/verified=true`，`partial=false`，`modified=[]`。
- 启用的 6 个铜层：`1 Top Layer`、`2 Bottom Layer`、`15 Inner1`、`16 Inner2`、`17 Inner3`、`18 Inner4`，**全部 SIGNAL 类型**（未使用 PLANE，规避 Web 4.1.x 内电层 reload 回退问题）。
- `doc reload` 后回读 `copperLayerCount=6`，6 层仍全部启用且为 SIGNAL，层数稳定。
- 升层后 dump 对比干净基线：125 元件、99 固定对象、板框 bbox、376 条丝印均**零差异**（仅 copperLayers 4→6）。

## 3. 任务3：6 层分批整板布线

### 3.1 网络准备
- 全板 227 网；剔除 25 个单脚伪网（`UNCONNECTED-*`、`MCR0..4/15`、`$1N*` 等，天然无 ratline）；忽略电源网 `GND/+5V/+VLED`（后续铺铜处理）→ **199 个真正多脚网**。

### 3.2 主批次（`route6_driver.py`）
- 15 网/批，共 14 批；`--layers 1,2,15,16,17,18`（6 信号层全开）、`--optimize completion`、`--ignore-net GND/+5V/+VLED`、`--timeout 15m`。
- 成功 10 批（批次 0–5、9、10、12、13）→ **139 网**；失败 4 批（批次 6、7、8、11，共 60 网，路由器报 `autoRouting changed nothing`）。逐批明细见 `_route6_progress.jsonl` / `_route6_batch_*.txt`。

### 3.3 重试（`route6_retry.py`，3 网/批 + 单网回退）
- 60 个失败网按 3 网/批重试，整组失败则拆为单网 → **49/60 布通**。明细见 `_route6_retry_progress.jsonl`。

### 3.4 终试（`route6_final_retry.py`）
- 剩余 11 网逐个重试 → **2/11**（`TC6`、`TC17`）。明细见 `_route6_final_retry.log`。

### 3.5 布线汇总
| 阶段 | 布通网 |
|---|---|
| 主批次 | 139 |
| 小批重试 | 49 |
| 单网终试 | 2 |
| **合计** | **190 / 199（95.5%）** |

- 仍不可布 9 网：`DONE`、`RESULT_VALID`、`ERROR`、`START`、`RESULT_VALID_CLEAR_N`、`TC4`、`TC11`、`TC_CARRY3`、`$1N2388`（多为跨板长线/已被先布铜围困，官方路由器在 6 层全开下仍判不可布）。
- 布线铜层分布（tracks）：Top=38、Bottom=376、Inner1=377、Inner2=375、Inner3=345、Inner4=387 —— 6 层均被使用。

## 4. Clearance 处理

- 布线完成 `doc reload` 后 DRC：**`{"Connection Error":260}`，Clearance Error = 0，Teardrop=0**。
- 因用户在 GUI 中已彻底清除泪滴，上一轮 4 层布线中「新铜压在孤立泪滴上」导致的 55 条 Clearance 违例**未再出现**，**无需执行 track-delete / via-delete 外科删除**。硬指标 Clearance=0 一次达成。
- 若后续出现非泪滴型真实短路，标准处置：DRC → `analyze_clearance.py` 映射可见铜对象 → `pcb track-delete` / `pcb via-delete` typed 外科删除 → reload → DRC 归零（历史做法见 `B01_ROUTE_ATTACK_REPORT.md` §4）。

## 5. 任务4：最终验收（最后一次 save + reload + 新鲜回读）

| 指标 | 结果 |
|---|---|
| DRC Clearance Error | **0**（硬指标达成） |
| DRC Connection Error | 260（清除前 591；未布通 9 网 + 3 电源网未铺铜属正常）；`passed:false` 仅由此产生 |
| Teardrop 类 Connection Error | **0** |
| tracks / vias | 1898 / 97（reload 前后一致） |
| 有铜多脚网 | **190 / 199（95.5%）**；占全部 227 网 83.7% |
| 铜层结构 | 6 层（1/2/15/16/17/18，全 SIGNAL），reload 后稳定 |
| 元件 | 125 个；其中 **99 固定对象（LED/Q/R/RP/J）零变化**；板框 bbox 零变化 |
| 非固定对象偏差 | **U1001 y −2169.19→−2229.19（−60 mil）、U1002 y −700.5→−745.5（−45 mil）**，对应 2 条位号丝印同步位移。发生时段：我的「清除+升6层」快照之后、用户手动 GUI 清泪滴之后的快照之前 —— 由用户 GUI 会话产生，**非本次 CLI 写操作所致**；其余 123 个元件零变化。布线基于当前（位移后）布局完成。 |
| save / reload | `pcb save` → `{"saved": true}`；`doc reload` 显示 `saved → closed → reopened`；最终回读 1898/97、DRC Clearance=0 |

## 6. 关键证据文件（均在 `tools/route_b01/`）

| 文件 | 内容 |
|---|---|
| `_B01_clear_dryrun.txt` / `_B01_clear_run.json` | 清除 dry-run 与 verify pass 实测 |
| `_B01_after_clear_drc_json.txt` / `_B01_resume_drc.json` | 清除后与用户清泪滴后 DRC（Teardrop=0） |
| `B01_after_teardrop_clear.json` | 用户手动清泪滴后现场快照 |
| `_B01_stackup6_set.txt` / `_B01_layers_after6.json` | 升 6 层与 reload 回读 |
| `_route6_progress.jsonl` / `_route6_batch_*.txt` | 主批次 14 批逐批复据 |
| `_route6_retry_progress.jsonl` / `_route6_retry_*.txt` | 60 失败网小批重试回执 |
| `_route6_final_retry.log` / `_route6_final_retry_*.txt` | 11 网终试回执 |
| `_B01_routed6_drc.json` / `_B01_final_drc.json` | 布线后与最终 DRC（Clearance=0） |
| `B01_6layer_routed.json` / `.capture.json` | 最终 dump（含铜）与持久化 SHA256 |
| `route6_driver.py` / `route6_retry.py` / `route6_final_retry.py` | 本次分批布线与重试脚本 |

## 7. 遗留与建议

- 9 个未布通多脚网与 3 个电源网需在后续铺铜/人工绕线阶段处理；电源网 GND/+5V/+VLED 尚未铺铜，Connection Error=260 中相当部分来自此。
- U1001/U1002 的位移来自用户 GUI 会话；如需恢复到干净基线位置，应由用户确认后单独执行（本次代理未改元件布局）。
- 多轮 reload 后 tracks/vias 稳定在 1898/97，网名集合稳定，建议不再反复 reload。
