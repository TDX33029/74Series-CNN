# B06-2_CONV2 — 17 批 plan-apply 执行报告

- 板：B06-2_CONV2 / PCB86，板 uuid `b4821cc3c9ac1c41`
- 工程：74CNN-BRD，工程 uuid `86c1d8c59be2462ebb49fab075a5c297`
- 原 EDA 窗口 W：`f388944b-704a-43f8-8993-9f9c5edbb216`（批次执行全程有效）
- 恢复后新窗口：`279a74cc-15c7-4567-a465-2e3e2fbbbbb3`（见「异常」节）
- 执行时间：2026-11-24 13:31Z–15:43Z（本地时间日志）
- 结论：**17/17 批全部应用并逐批保存成功；但终检 DRC 出现 Clearance Error=4（基线为 0），按铁律 7 停止并上报，不做重试。**

## 1. 逐批结果

每批均执行：`check_plan2.py`（RESULT: PASS）→ `pcb plan-apply --dry-run`（只读）→ `pcb plan-apply`（正式）→ 退出码/ok/reconciled 门禁 → `pcb save` → `easyeda health`。
全部批次均显式携带 `--layer-map 0=1,1=2,2=15,3=16,4=17,5=18`、`--doc b4821cc3c9ac1c41`、`--window W`、`--project 74CNN-BRD`、`--project-uuid 86c1d8c59be2462ebb49fab075a5c297`。同一时刻仅一个 plan-apply 进程，严格按 manifest 顺序。

| 批号 | 网数 | 计划线数 | 实建过孔 | exit | ok | reconciled | saved | mismatches |
|---|---|---|---|---|---|---|---|---|
| 01 | 2 | 121 | 19 | 0 | true | true | true | 0 |
| 02 | 2 | 104 | 21 | 0 | true | true | true | 0 |
| 03 | 2 | 105 | 15 | 0 | true | true | true | 0 |
| 04 | 2 | 93 | 16 | 0 | true | true | true | 0 |
| 05 | 2 | 85 | 17 | 0 | true | true | true | 0 |
| 06 | 3 | 125 | 16 | 0 | true | true | true | 0 |
| 07 | 3 | 117 | 17 | 0 | true | true | true | 0 |
| 08 | 3 | 107 | 18 | 0 | true | true | true | 0 |
| 09 | 3 | 104 | 16 | 0 | true | true | true | 0 |
| 10 | 3 | 100 | 16 | 0 | true | true | true | 0 |
| 11 | 4 | 126 | 19 | 0 | true | true | true | 0 |
| 12 | 4 | 111 | 18 | 0 | true | true | true | 0 |
| 13 | 5 | 122 | 19 | 0 | true | true | true | 0 |
| 14 | 5 | 111 | 17 | 0 | true | true | true | 0 |
| 15 | 6 | 117 | 20 | 0 | true | true | true | 0 |
| 16 | 7 | 122 | 20 | 0 | true | true | true | 0 |
| 17 | 8 | 87 | 10 | 0 | true | true | true | 0 |
| **合计** | **64** | **1857** | **294** | 全部 0 | 全部 true | 全部 true | 全部 true | 全部 0 |

说明：chunk_02 计划 24 个过孔条目，其中 3 个坐标重复，唯一坐标 21 个，故实建 21；plan-apply 按过孔位置集合对账，`reconciled=true`、mismatches=0，属正常去重而非差异。全部 17 计划文件自检均为 `RESULT: PASS`（共线重叠 0 对）。

## 2. 最终 DRC 前后对比

权威回读：批次完成后 `doc reload`（saved=true、closed=true、ready=true，一次成功）→ `pcb dump --include-copper`（见异常节，首次因断连失败，恢复后重做成功）→ `pcb drc --json --timeout 120`。

| 项目 | 基线 `_before_drc.json` | 终检 `_final_chunks_drc.json` | 变化 |
|---|---|---|---|
| passed | false | false | 不变（native 失败） |
| total | 513 | 330 | −183 |
| Connection Error | 513 | 326 | −187 |
| Clearance Error | **0** | **4** | **+4（触发铁律 7）** |
| 信号未连接点（排除 GND/+5V/+VLED） | **376** | **189** | **−187** |
| GND / +5V / +VLED 未连接 | 81 / 34 / 22 | 81 / 34 / 22 | 无变化 |
| 64 目标网残余未连接点 | 每网 5（共 320 个中的目标部分） | **0** | 全部归零 |

残余 189 个信号未连接点分布在 73 个非目标网（objType 仅 TH Pad 276 / SMD Pad 50 两类连接错误中的一部分），无 Teardrop/Via 特例情形。
64 个目标网在最终 dump 中全部已有铜：线 1039→2915（+1876），过孔 101→395（+294 唯一坐标），每目标网铜对象数 5–71 不等。线数增量 1876 略高于计划 1857，系编辑器把部分走线拆分为多个图元所致；每批 plan-apply 均 `reconciled=true`、mismatches=0（按每网每层总长度、宽度加权长度、过孔位置集合对账），属正常图元拆分。

### Clearance 违规明细（4 项，全部位于网络 `/B06_S08_CONV2/C2_BM2`，即 chunk_07）

| objType | 层 | x (mil) | y (mil) | message |
|---|---|---|---|---|
| Board Outline to Track | Bottom Layer | 945 | −3220.85 | 到板框距离 0.254mm，应 ≥ 0.3mm |
| Board Outline to Track | Bottom Layer | 945 | −3220.85 | 到板框距离 0.254mm，应 ≥ 0.3mm |
| Board Outline to Track | Inner4 | 2125 | −3220.85 | 到板框距离 0.254mm，应 ≥ 0.3mm |
| Board Outline to Via | Top Layer | 2125 | −3226.85 | 到板框距离 0.076mm，应 ≥ 0.3mm |

均为板框到走线/过孔的间距不足，不是「Teardrop/Via 且焊盘接触网络铜箔」特例，因此**不重试、不自行修铜**，按铁律 7 上报主控决定。注意基线板框本身即为 AABB 近似（连接器报告 outline 格式异常），此退化在基线报告与恢复报告中均已记录，非本次引入；但Clearance 违规由本次 C2_BM2 走线产生，基线 Clearance=0。

## 3. 固定对象核对

规范化哈希 `sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False))` 取前 16 位（`verify_applied.py` 的 `canon`）：

| 项目 | 基线 | 终检 | 结果 |
|---|---|---|---|
| components | `31c524163c1c4e12` | `31c524163c1c4e12` | MATCH |
| outline | `785f2eecddfcdf2c` | `785f2eecddfcdf2c` | MATCH |
| silk | `ad081c8065ca4f76` | `ad081c8065ca4f76` | MATCH |
| 器件数 | 108 | 108 | MATCH |

J / 板框(layer 11) / LED/Q/R/RP 等固定对象未改动；每次 apply 均报告 `otherNetsIntact=true`。`semanticSha256` 由 `e42229aa…d3732247d95c` 变为 `3891e14a…0f5a9602e4fe`（预期，因铜箔增加）。

## 4. 保存状态

- 每批 plan-apply 成功后均执行 `easyeda pcb save`，17 份 `chunk_NN_save.log` 全部 `ok=true`、`saved=true`、`exit=0`。
- 批次完成后的 `doc reload` 独立报告 `saved=true`、`closed=true`、`reloaded=b4821cc3c9ac1c41`、`ready=true`、`status=passed`。
- 恢复后的 `project open` / `doc open` / `doc ready` 均未产生新的设计写入。
- **saved = true**（最后一次权威保存证据：chunk_17_save.log 与 _final_reload.log）。

## 5. 异常

1. **EDA 断连（铁律 6）**：17 批全部完成后执行 `doc reload` 成功；随后首次 `pcb dump --include-copper` 因 `windows=[]` 失败，dump 记录 copper=unknown、lines/vias=null。`easyeda health` 确认 `WINDOWS COUNT = 0`、connector fail。
   - 已按铁律 6 运行 `python tools/routing_batch/recover_and_open.py b4821cc3c9ac1c41`。该脚本在 120s 内未等到连接器，打印 `no window after recovery` 退出；但随后连接器自行恢复，新窗口 UUID = `279a74cc-15c7-4567-a465-2e3e2fbbbbb3`。
   - 已手动补完恢复脚本未执行部分：`easyeda project open --project-uuid 86c1d8c59be2462ebb49fab075a5c297 --window <新W> --allow-discard-unsaved`（ok=true，verified=true）→ `easyeda doc open b4821cc3c9ac1c41`（ok）→ `easyeda doc ready`（108 stable components）。`health` 确认 windows=1、前台文档=b4821cc3c9ac1c41、所有 check ok。
   - 恢复后重做 dump 成功：copper/components/outline/silk/layers/rules/routedLines 全部 `available`，lines=2915、vias=395。
   - **未完成批号：无（17/17 已完成并保存）。未从头重来，未追加任何其它板。**
2. **Clearance=4（铁律 7）**：见第 2 节明细；已停止，未做任何重试或修铜，等待主控决定。
3. 未使用 autoroute / route-short / GUI 自动布线；未执行 rip-up；未修改 config.inf。

## 6. 证据路径（相对 `D:\Document\tempPrj\74Series-CNN`）

- 计划清单：`tools/routing_batch/plans/B06-2_CONV2/chunks/manifest.json`，`chunk_01.json` … `chunk_17.json`
- 逐批日志：`tools/routing_batch/applied/B06-2_CONV2/chunk_logs/chunk_NN_{selfcheck,dryrun,apply,save,health}.log`、`chunk_NN.exit`
- 逐批执行器：`tools/routing_batch/applied/B06-2_CONV2/chunk_logs/_run_chunk.sh`
- 基线：`tools/routing_batch/applied/B06-2_CONV2/_before.json`、`_before_drc.json`
- 终检：`tools/routing_batch/applied/B06-2_CONV2/_after_chunks.json`（+`.capture.json`）、`_final_chunks_drc.json`
- 重载/恢复：`.../chunk_logs/_final_reload.log`、`_final_recover.log`、`_final_project_open.log`、`_final_doc_open.log`、`_final_dump.stdout.log`、`_final_drc.stderr.log`
