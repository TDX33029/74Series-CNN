# B04-3_CONV1 第 4 步 EDA 应用报告 —— 正式 plan-apply 退出码非 0，已停止、未保存

- 板名：B04-3_CONV1（uuid `63e51bbf27830514`）
- 工程：74CNN-BRD（uuid `86c1d8c59be2462ebb49fab075a5c297`）
- 工作目录：`D:\Document\tempPrj\74Series-CNN`
- EDA 窗口：`f388944b-704a-43f8-8993-9f9c5edbb216`（全程在线，`--doc` 已切到本板；未断连、未卡死；未调用 recover_and_open.py）
- 执行时间：2026-11-24
- 结论：**dry-run 成功（exit 0）；正式 plan-apply 经 3 passes 后仍剩 1 个 mismatch，`ok=false`、`reconciled=false`、退出码 1。按 APPLY_PLAYBOOK 铁律 3 及主控指令「退出码非 0 → 不保存、停止并报告」，未执行 save / doc reload / 终版 DRC，未做有界重试。当前板上留有本次 plan-apply 写入的未保存铜对象（见第 6 节），需主控裁决后续处置。saved = false。**

## 1. 执行链与退出码

| 步骤 | 命令要点 | 结果 |
|---|---|---|
| 备份 | `pcb dump --include-copper --out _before.json --doc 63e51bbf...` | exit 0，111 元件，copper 1168 线 / 46 过孔；告警：outline=AABB 近似（`unexpected-start:R`），与 B04-1 同类 |
| 基线 DRC | `pcb drc --json --timeout 120` → `_before_drc.json` | exit 1（预期：存在违规）；**398 Connection Error / Clearance 0**（260 信号 + 138 电源） |
| dry-run | `plan-apply --plan ... --project-uuid 86c1d8c... --layer-map 0=1,1=2,2=15,3=16,4=17,5=18 --dry-run` | **exit 0**，`ok=true`、`dryRun=true`、`linesCreated=1935`、`viasCreated=293`、`linesDeleted=14`、`otherNetsIntact=true`；mismatches 为应用前预期差异（via-missing / length） |
| 正式应用 | 同上去掉 `--dry-run` | **exit 1**，`ok=false`、`reconciled=false`、`passes=3`、`linesDeleted=115`、`viasDeleted=4`、`linesCreated=2043`、`viasCreated=295`、`leftoverSweeps=0`、`otherNetsIntact=true`；剩 1 mismatch → 停止 |
| 保存 | — | **未执行**（退出码非 0，按铁律 3 禁止） |
| 重载 / fresh dump / 终版 DRC | — | **未执行验证链**；仅另做一次只读 fresh dump 用于过孔对账（`_after.json`），exit 0 |

> 所有 EDA 命令均显式带 `--window f388944b-...`、`--project 74CNN-BRD`，写操作带 `--doc 63e51bbf27830514`。未使用 autoroute / route-short / GUI 自动布线；未修改 config.inf；未铺铜、未运行 pour-rebuild。

## 2. 应用网数

- plan.json 目标网 **65**（与规划 report 一致）；`replaceNets` 65 项全部进入正式应用。
- 实际应用：**65 网全部写入了铜，但 plan-apply 自检未通过（1 mismatch），按规则本次应用判为失败、不予验收**。
- 规划 report 中标记「留待用户处理」的 34 网未纳入 plan.json，未触碰。

## 3. 唯一 mismatch 及原因分析（决定不做有界重试的依据）

```json
{"net": "/B04_S07_CONV1/C1_B3_1", "layer": 1, "kind": "length",
 "expectedMil": 1234.7, "actualMil": 1149.3}
```

- mismatch 的 `layer:1` 是 EDA 层 id，对应 plan Layer 0（Top Layer）。该网 plan Layer 0 共 21 段、总长恰为 1234.7 mil，与 expectedMil 一致；EDA 读回为 1149.3 mil，差 **85.4 mil**。
- 原因：离线规划在该层存在**共线重叠段**（已检出同 x 上 35 mil + 15 mil 两处重叠，U/ELLIPSE 焊盘接入处），EDA 落铜时把重叠共线段合并，读回总长因而缩短。这是 plan 几何固有、确定性的差异。
- 因此一次「拆单网小批次」有界重试会复用同一坐标，必然复现同一 mismatch；且主控指令对退出码非 0 的首要要求是停止并报告。故**未做重试**（`--passes` 已用默认 3，内部已重写 3 轮）。

## 4. DRC 未连接点数

| 项目 | 应用前（基线） | 应用后 |
|---|---|---|
| Connection Error | **398** | **未执行**（退出码非 0，验证链停止） |
| ├ 信号网未连接点 | 260（与 board_index 的 `signal_unconnected=260` 一致） | 未执行 |
| └ 电源网未连接点（GND 85 / +5V 29 / +VLED 24） | 138（按铁律不碰） | 未执行 |
| **Clearance Error** | **0** | 未执行（无证据表明有 Clearance 违规；但按要求停止，不宣称通过） |

## 5. 固定对象核对

- `otherNetsIntact=true`（正式应用输出）：除 65 个目标网外其余网络铜对象未被改动。
- plan.json 仅含目标网走线/过孔坐标，不含排针 J、板框(layer 11)、LED/Q/R/RP 的坐标/层/连线改动。
- 未做终版逐对象 diff（未进入验证链）；无证据表明固定对象被改动。

## 6. 过孔对账（主控补充核实项）

### 6.1 实际铜对象数（fresh dump，只读）

| 快照 | copper.lines | copper.vias |
|---|---:|---:|
| `_before.json`（基线） | 1168 | 46 |
| `_after.json`（本轮应用后当前状态，未保存） | 3090 | 339 |
| **本轮净增** | **+1922** | **+293** |

说明：apply 日志中的 `linesCreated=2043 / viasCreated=295 / linesDeleted=115 / viasDeleted=4` 是 3 个 pass 的**累计**写入计数，不等于净增；净增以 fresh dump 为准。走线净增 1922 比 plan 的 1935 少 13，与第 3 节所述 EDA 合并重叠共线段一致。过孔净增 293 与 plan 的 293 个过孔完全一致。

### 6.2 plan.json 逐网「跨层 vs 过孔」核对

- 65 网中：**单层网 4 个**（`$2N2795`、`$2N2799`、`$2N2804` 均为 Layer 1；`/B04_S07_CONV1/C1_A2_3` 为 Layer 0；均 0 过孔，合理）。
- **跨多层网 61 个，全部带 ≥1 个 via**（合计 293 via）。
- **「跨层但 0 过孔」网名清单：空（0 个）**。

逐网明细（Layer 为 plan 索引 0..5，映射 EDA 层 [1,2,15,16,17,18]）：

| 网络 | Layer 集合 | via 数 | 网络 | Layer 集合 | via 数 |
|---|---|---:|---|---|---:|
| $2N2797 | 0,1 | 2 | /B04_S07_CONV1/C1_P3_4 | 0,1,2,3,5 | 7 |
| $2N2802 | 0,1 | 2 | /B04_S07_CONV1/C1_P3_5 | 0,1,4 | 4 |
| /B04_S07_CONV1/C1_A2_4 | 0,1 | 1 | /B04_S07_CONV1/C1_P3_6 | 0,1,3,4 | 4 |
| /B04_S07_CONV1/C1_A2_5 | 0,1 | 3 | /B04_S07_CONV1/C1_P3_7 | 0,1,4 | 3 |
| /B04_S07_CONV1/C1_A2_6 | 0,1,4 | 6 | /B04_S07_CONV1/C1_P4_4 | 0,3,4 | 3 |
| /B04_S07_CONV1/C1_A2_7 | 0,1 | 3 | /B04_S07_CONV1/C1_P4_5 | 0,1,2,4 | 4 |
| /B04_S07_CONV1/C1_ACCSUM_C0 | 0,1,2 | 3 | /B04_S07_CONV1/C1_P4_6 | 0,1,3,4 | 6 |
| /B04_S07_CONV1/C1_ACCSUM_C1 | 0,1 | 5 | /B04_S07_CONV1/C1_P4_7 | 0,2,3,4,5 | 6 |
| /B04_S07_CONV1/C1_ACC_LD | 0,3,4 | 3 | /B04_S07_CONV1/C1_P4_8 | 0,1,3,4 | 5 |
| /B04_S07_CONV1/C1_ACC_MR_N | 0,1 | 7 | /B04_S07_CONV1/C1_P4_9 | 0,1,4 | 4 |
| /B04_S07_CONV1/C1_B1_0 | 0,1 | 2 | /B04_S07_CONV1/C1_PSUM0 | 0,1,2,5 | 4 |
| /B04_S07_CONV1/C1_B1_1 | 0,1,3 | 5 | /B04_S07_CONV1/C1_PSUM3 | 0,1,2,4 | 5 |
| /B04_S07_CONV1/C1_B1_2 | 0,1,3 | 5 | /B04_S07_CONV1/C1_PSUM_C0 | 0,1,3 | 2 |
| /B04_S07_CONV1/C1_B1_4 | 0,1,3 | 6 | /B04_S07_CONV1/C1_PSUM_C1 | 0,4 | 2 |
| /B04_S07_CONV1/C1_B1_6 | 0,1,3 | 5 | /B04_S07_CONV1/C1_S12_0 | 0,1,2,3,4,5 | 8 |
| /B04_S07_CONV1/C1_B1_7 | 0,1 | 5 | /B04_S07_CONV1/C1_S12_1 | 0,1,2,4 | 7 |
| /B04_S07_CONV1/C1_B2_D0 | 0,1,4 | 4 | /B04_S07_CONV1/C1_S12_2 | 0,1,3,4,5 | 8 |
| /B04_S07_CONV1/C1_B2_D1 | 0,1 | 4 | /B04_S07_CONV1/C1_S12_3 | 0,1,2,3,4 | 8 |
| /B04_S07_CONV1/C1_B2_D2 | 0,1,3,4 | 4 | /B04_S07_CONV1/C1_S12_5 | 0,1,2,3,4,5 | 7 |
| /B04_S07_CONV1/C1_B2_D3 | 0,1,4 | 4 | /B04_S07_CONV1/C1_S12_6 | 0,1,2,3,4 | 8 |
| /B04_S07_CONV1/C1_B2_D4 | 0,1,4 | 5 | /B04_S07_CONV1/C1_S12_7 | 0,1,2,3,4 | 10 |
| /B04_S07_CONV1/C1_B2_D5 | 0,1,3 | 3 | /B04_S07_CONV1/C1_S34_0 | 0,1,2,4,5 | 4 |
| /B04_S07_CONV1/C1_B2_D6 | 0,1,4 | 4 | /B04_S07_CONV1/C1_S34_1 | 0,3 | 3 |
| /B04_S07_CONV1/C1_B2_D7 | 0,1,2 | 6 | /B04_S07_CONV1/C1_S34_3 | 0,2,3 | 3 |
| /B04_S07_CONV1/C1_B3_0 | 0,1,3,4 | 3 | /B04_S07_CONV1/C1_S34_4 | 0,2,4 | 2 |
| /B04_S07_CONV1/C1_B3_1 | 0,1,4,5 | 4 | /B04_S07_CONV1/C1_S34_5 | 0,2,5 | 2 |
| /B04_S07_CONV1/C1_P3_3 | 0,1,4 | 3 | /B04_S07_CONV1/C1_S34_6 | 0,5 | 1 |
| /B04_S07_CONV1/C1_SUM2 | 0,1,2,3 | 9 | /B04_S07_CONV1/C1_SUM3 | 0,1,2,3,4,5 | 8 |
| /B04_S07_CONV1/C1_SUM4 | 0,1,2,4 | 4 | /B04_S07_CONV1/C1_SUM5 | 0,1,2,3,4,5 | 6 |
| /B04_S07_CONV1/C1_SUM6 | 0,1,3,4,5 | 9 | C1_ACC4 | 0,2,3,4,5 | 9 |
| C1_ACC5 | 0,1,3,4 | 11 |  |  |  |

### 6.3 是否可能经 DIP 通孔焊盘跨层而不需要 via 对象

- **数据可以证明机制存在**：`_before.json` 的元件焊盘中包含 `hole` 非空、`metallization=true`、`layer=12`（贯穿层）的通孔焊盘，例如 J20303 的 1..64 脚，以及 U7074/U7081/U7082/U7083/U7093/U7094 等的 DIP 引脚。这类焊盘本身贯穿多层，理论上可在不使用 via 对象的情况下完成层间转接。
- **逐点核对结果**：plan 中共有 305 处「不同层线段端点重合」的换层结点，其中 293 处恰有 plan via；其余 12 处无同坐标 via：
  - 其中 **10 处** 落在同名网络的**金属化通孔焊盘**上（距焊盘中心 0.21–2.58 mil，padLayer=12、hole=true、metallization=true，见 U7081/U7082/U7074/U7104/U7083/U7093/U7094），可确认为**经通孔焊盘跨层，无需 via 对象**。
  - 另 **2 处**（`C1_SUM3` @ (2430,-973.35)、`C1_ACC5` @ (60,-1318.35)）距同网 via 仅 35 mil，且同网 via 处存在两层重复覆盖段，换层实际由该 via 承担；这 2 处属几何上的额外重合点，不构成「缺过孔」。
- 结论：**本板不存在「跨层却没有任何过孔」的网络**；用户观察到的「走线跨层却看不到过孔」，就本板数据而言，主要由两类原因解释：(a) 10 处换层发生在 DIP 金属化通孔焊盘上（该处本就不需要 via 对象）；(b) 其余跨层均有 via，只是可能在 EDA 视图中被遮挡/未显示。对 (b) 的显示层原因**无法从现有数据证明，故不作推断**。

## 7. 异常与待主控决策事项

1. **正式 plan-apply 耗时约 40 分钟**（big board，1935 线 / 293 过孔，3 passes、每轮 read-back 比对）；期间 EDA 心跳持续、lceda-pro CPU 持续占用，非断连/卡死，故未启用铁律 5 的恢复流程。
2. **退出码 1 的唯一原因**是上述 C1_B3_1 长度 mismatch（plan 几何重叠导致 EDA 合并线段），非 Clearance、非固定对象变动；未触发铁律 4，也未取得 Clearance 证据。
3. **未保存、未重载、未做终版 DRC**：严格按退出码非 0 的停止规则执行。因此本板**未达到验收**（saved=true、Clearance=0、未连接数下降均无终版证据）。
4. **板子当前状态**：EDA 文档中保留了本次 plan-apply 写入的铜对象（3090 线 / 339 过孔，含 65 网走线），**尚未保存**。请主控裁决：回滚到 `_before.json` 基线、或修正 plan 几何后重跑、或保留现状人工核查。本代理未自行回滚（手册对退出码非 0 只要求停止并报告，回滚仅强制用于 Clearance/固定对象变动）。
5. 未发生 EDA 断连/卡死；未修改 config.inf；未追加任何其他 PCB。

## 8. 证据路径（均在 `tools/routing_batch/applied/B04-3_CONV1/`）

- `_before.json`（应用前备份）、`_before_drc.json` / `_before_drc.err`（基线 DRC）
- `_dryrun.log`（dry-run 输出）、`_apply.log`（正式应用输出，含 mismatch）
- `_after.json`（应用后当前状态只读 dump）、`_after_dump.log`
- `_REPORT.md`（本报告）
- 规划与留待用户处理的 34 网原始证据：`tools/routing_batch/plans/B04-3_CONV1/report.md`
