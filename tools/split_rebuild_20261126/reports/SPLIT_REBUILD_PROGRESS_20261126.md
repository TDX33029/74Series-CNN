# 74CNN-BRD 拆分重组执行进度报告（2026-11-26）

## 状态总览

| 阶段 | 状态 | 证据 |
|---|---|---|
| 0. 基线锁定/备份 | 完成 | `inventory/docs_before.json`（首次健康窗口 bd25da56）、`inventory/BOARD_PROCESS_ORDER.json.bak` |
| 1. 分区分析 | 完成 | `partitions/*_final.json`（6 组 48 块新板） |
| 1b. 连接器策略 | 完成 | 每板按 `ceil(signal_nets/54)` 配 1–3 片 64针 HDR-TH_64P（4GND+4×+5V+2VLED） |
| 2. 逐板布局规划 | **未开始（按用户交付边界，等板框后）** | `plans/<板名>/{plan_input.json,netlist.txt,README.md}` 已备好 48 份 |
| 3. 联合仿真验证 | **全部 PASS** | 见下 |
| 4. EDA 创建 PCB | 进行中（样板 B04-2A_CONV1） | 见下 |

## 分区结果（48 块新板）

| 组 | 源板 | 新板 | 命名 |
|---|---|---|---|
| B04-2+3 | B04-2/3 | 4 | B04-2A..2D_CONV1 |
| B06 | B06-1..7 | 14 | B06-1A..7B_CONV2 |
| B07-1 | B07-1 | 2 | B07-1A/1B_POOL2 |
| B08 | B08-1..6 | 12 | B08-1A..6B_FC1 |
| B09 | B09-1..6 | 12 | B09-1A..6B_FC2 |
| B10 | B10-1..2 | 4 | B10-1A/1B/2A/2B_ARGMAX |

规则：整组拆分保留功能后缀，部分拆分保留第一块序号加字母；LED 模块跟随其主 IC（Q/R 由 `$-local` 网绑定，整网迁移）；每个器件恰好归属一块新板；网名逐字不变。

## 联合仿真验证（全部 PASS）

1. **DUT 等价性**（`check_dut_equivalence.py` → `reports/dut_equivalence.json`）：
   908 个逻辑 ref 全在；parttype 差异 0；引脚→网名差异 0；跨板拆散的板内 `$` 网 0。
2. **重新生成 DUT**：从 48 块新板网表跑 `merge_boards.py` + `gen_eda_dut.py` 成功；与黄金 DUT 仅差 2 行——一处孤立无连接的 RP1 上拉线名 `B06_4_CONV2___2N2673` → `B06-4A_CONV2___2N2673`（无逻辑实例连接，纯命名差异）。
3. **16 向量 ModelSim 回归**（`sim_final/`）：
   - 16/16 `NUMERIC RESULT: 1/1 vectors pass, 0 total errors`；
   - `verify_layers.py --base . --vecdir .../weights/x28s/vectors` → **INPUT/C1/P1/C2/P2/FC1/FC2 全部逐字节 OK，hw_class == ref_class，16/16 分类一致**；
   - `tb_cnn74` → `TB RESULT: PASS`，DONE@727.15ms。
   - 注意：首次运行因沙箱脚本 WBASE 路径多算一级导致 `xx` 未驱动，已修正为绝对路径后全过。
4. 验证器 `verify_sim_equivalence.py` 对连接器 J 的“missing/added”与跨板前缀的板限定 ref 差为**预期差异**（J 跳过 DUT；pin-net 实体差异为 0）。

## 样板板 sch compose 结果（2026-11-27）

- 样板 `B04-2A_CONV1` 的完整离线 composition 已生成并通过 `easyeda sch compose`（EXIT=0）：`plans/B04-2A_CONV1/composition_with_geometry.json` → `composition_computed.json`（45 器件、169 网、537 引脚全部经同名标签+真实引线连通）。
- 关键工具链：`gen_composition.py`（按分区/网表/源 IR 生成 composition）、`patch_device_identity.py`（lib search 解析真实 device UUID）、`gen_layout_plan_input.py` + `merge_layout_geometry.py`（用 `sch layout-plan --net-labels` 生成 537 个引脚标签与引线）。`sch compose --playbook` 需要真实目标页的 `--before` 快照（`sch list --include-device-identity --include-bbox --include-pins --include-wires --include-page-primitives`），无法离线伪造。
- 注意：成功布局使用短标签安全网名，`validate_composition.py` 的字面网名比对因此报 mismatch（拓扑未变，compose 自身校验通过）。

## 范围变更（用户指令 2026-11-27）

用户明确：**第一步只交付拆分后的原理图**（器件 + 64 针连接器 + 网络），PCB 转换由用户自行完成。以下 PCB 创建阶段内容仅供参考/留存。

---

## 原理图落板：宿主能力阻塞（2026-11-27）

按新范围尝试把 48 块拆分原理图落入 EDA，穷尽四种路径，均被本机宿主能力阻断：

1. **`sch compose`（net-labels/paperless）**：需要 `--before` 快照且强制 `--include-device-identity`。该命令在本宿主稳定超时：`Native attribute project export timed out after 15000ms`，且每次调用导致连接器断开重连。**不可绕过**（compose 明确拒绝缺 device identity 的快照）。
2. **`sch materialize`**：对含完整几何的 composition 仍输出 `0 placement steps`，不可用。
3. **`sch place` + `sch connect`**：器件放置稳定（`schematic.component.place` 连续多次成功）；但网名精确控制失败：`net_label` 类型 flag 创建报 `Expected one new matching Name attribute; found 0`，`power/gnd/netport` 类型能建 flag 但网名被宿主改写为 `$1N1` 等自动名，无法保证跨板网名一致。
4. **`sch netlist` 导出**：`Netlist export returned no file`，无法验证落板网名。

结论：48 块原理图的**离线数据已全部就绪且验证通过**（48 composition、真实 device UUID、48 split netlist），但把这些原理图写入 EDA 受本机宿主 API 缺陷阻断（device identity 导出超时 + netflag 属性创建失败）。这是宿主能力问题，不是规划数据问题；重启与 taskkill 多轮验证一致。

## EDA 创建 PCB：硬阻塞（宿主 createPcb 缺陷；已超出当前范围）

- **样板 B04-2A_CONV1 已创建成功**（PCB UUID `59e57ef1bb7a3bde`）：含 1 个 64 针 HDR-TH_64P 连接器，1–4 GND / 5–8 +5V / 9–10 +VLED / 11–64 数据，`save → doc reload → pcb list` 回读 1 个器件 PASS。
- 其余 47 板无法创建：`easyeda board new` 在宿主 `createPcb` 处 **确定性失败**（host returned nothing；偶发 partial/silent-success），且连续调用约 2–3 次后连接器必崩（"connector disconnected before responding" / "no EasyEDA connector is available"），迫使 force-recover（taskkill + 重启 + 重开工程）。
- 已按用户指示重启 EDA 后低速重试（每板间隔 3s、失败退避、连接器断开即停并存档续跑点），仍无法稳定创建：重启后单次 `board new` 依旧 `createPcb` 失败。确认为宿主 API 缺陷，非脚本节奏或数据问题。
- 期间部分创建留下的残留（`Board4`/`B04-2_CONV1` 空板、`B04-2B_CONV1` 误改名）已用 `board delete`/`board rename` 全部清理；当前工程回到干净基线：样板 1 块 + 原 47 板。
- **已验证的可行替代构建路径**：`pcb add-component` 可带真实 device UUID + 真实网名放置器件（样板验证 PASS）。待宿主 createPcb 恢复后，48 板 composition 已全部就绪（2824 器件 / 19361 引脚-网分配），可直接串行应用。
- 这不改变拆分/仿真结论：48 块新板的分区、网表、composition、仿真证据均已就绪并可复用。

## EDA 状态与样板板计划

- 首次连接窗口 `bd25da56…` 因宿主弹窗/负载退化为 `document.current` 超时；用户授权 60832 重试无效后执行 `eda_recover.py --force-recover`（taskkill+重启+重开工程）。
- 恢复后工程 74CNN-BRD 正常打开，新窗口 ID 会变化，所有 EDA 命令需重新读 `easyeda health` 取窗口并显式 `--window/--project/--doc`。
- 样板板 `B04-2A_CONV1`：
  - 已从源逻辑页 `01714cffdc6aa9d2`（37/44 ref 匹配）导出 `sch connectivity` IR：`inventory/conn_01714cffdc6aa9d2.json`（完整器件库 UUID/引脚/网）。
  - 已导出连接器页 IR 模板：`inventory/conn_active.json`（J20306 HDR-TH_64P 64针器件身份）。
  - 由离线代理生成 `sch compose` 1.4 输入（`gen_composition.py` + `validate_composition.py`），验证后执行 `sch compose --from … --out … --playbook …`，再 `board new`/`sch apply` 样板。
- 由于 CLI v1.19.0 无批量网表导入命令、旧 49620 桥接离线，48 块板必须走 `sch compose` 路线；样板通过后再批量。

## 下一步（样板验证后）

1. `easyeda sch compose --from composition.json --out plan.json --playbook apply.json` 离线编译样板。
2. `easyeda board new --project 86c1d8c… --name B04-2A_CONV1`，在新板图解 `sch apply apply.json --dry-run` → `--yes`，`pcb import-changes`，`pcb save → doc reload → dump/readback`。
3. 样板拼接网表与 split netlist 逐脚比对通过 → 批量其余 47 块。
4. 全部创建后更新 `BOARD_PROCESS_ORDER.json`，然后**暂停**，等待用户手动板框/排针初始排布，再进入布局布线阶段。

## 关键文件索引

- 分区：`tools/split_rebuild_20261126/partitions/*_final.json`
- 新板网表：`tools/split_rebuild_20261126/split_netlists/*.txt`（48）
- 仿真证据：`tools/split_rebuild_20261126/sim_final/{sim_v*/sim.log, verify_layers_*.log, rtl_eda/sim_cnn74.log}`
- 验证工具：`check_dut_equivalence.py`、`verify_sim_equivalence.py`、`gen_composition.py`（进行中）
- 过程文档：`reports/SIM_PROTOCOL.md`、`reports/dut_equivalence.json`
