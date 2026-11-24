# B06-5_CONV2 纯离线信号网布线规划报告

- 板名：B06-5_CONV2（uuid 8f37d401e8303546）
- 阶段：第 3 步单板离线规划（**只处理本板，未处理任何其他 PCB**）
- 工程目录：`D:\Document\tempPrj\74Series-CNN`
- 数据来源：`tools/routing_batch/data/B06-5_CONV2.json`（阶段 1 导出的 `pcb dump --include-copper` 快照；111 元件 / 702 焊盘 / 0 既有走线 / 0 既有过孔）
- 目标网来源：`tools/routing_batch/data/board_index.json` 本板条目 `signal_nets`（`signal_unconnected=430`）
- 基线 DRC：Clearance=0，信号网未连接点 430（分布在 188 个网名）
- 执行方式：纯离线；**全程未访问 localhost、未运行任何连接 EDA 的 easyeda 子命令、未 kill/启动 lceda-pro、未使用 autoroute / route-short / GUI 自动布线、未运行 pcb dump/drc/save/plan-apply**。仅运行 `python -I` 离线脚本与本地文件读写。

## 1. 铁律遵守情况

| 铁律 | 状态 |
|---|---|
| 严禁碰 EDA（localhost / easyeda 连接子命令 / lceda-pro 进程） | 遵守；仅运行 `python -I` 离线脚本及本地文件读写 |
| 禁用自动布线（autoroute / route-short / GUI 自动布线） | 遵守；仅用离线 5 mil 网格 A* 计算出的手动路径坐标 |
| 只布信号网，不铺铜 / plane / via-stitch | 遵守；plan.json 仅含目标信号网，无电源网、无 pour；未生成 `power_plan.json` |
| 固定对象零变动（J / 板框 layer11 / LED/Q/R/RP） | 遵守；plan.json 只有目标网走线/过孔坐标，不含任何元件/焊盘/板框改动 |
| 走线优先 H/V/45° | 遵守；2508/2508 段全部为标准角度（100%），无需非标准角度理由 |
| 单网超时跳过、标记「留待用户处理」 | 遵守；3 个 unreachable 失败网均标记交用户处理，未死磕、未制造混乱走线 |

## 2. 目标网清单与来源

- 目标网总数：**188**（与 board_index 的 `signal_nets` 完全一致，无增删、无重复）；对应信号未连接点 430。
- 构成：`$5N7960` 等 60 个局部网、`/B06_S08_CONV2/C2_*` 系列 123 个卷积密集网、5 个短名网（`C2_ACC14`、`C2_ACC17`、`C2_ACC24`、`C2_REQ_QSTB`、`CLK`）；合计 188，与 `needs.json` 精确清单一致。
- `needs.json` 为上述 188 个网名的 JSON 数组，由 board_index 原样导出。
- 全部 188 个目标网在本板 dump 中均有焊盘（每网 2~7 个焊盘），无空网/单焊盘网。

## 3. 布线来源与运行过程

两种网序均按手册建议采用 `--rounds 0`（避免 rip-up 反复导致后台进程被强制终止、无法落盘），`--max-states 1500000`：

**方案 A（原顺序，最终采用）：**
```
python -I tools/routing_batch/route_targeted.py \
  --board tools/routing_batch/data/B06-5_CONV2.json \
  --needs tools/routing_batch/plans/B06-5_CONV2/needs.json \
  --out  tools/routing_batch/plans/B06-5_CONV2/plan.json \
  --rounds 0 --max-states 1500000
```
- 脚本将「非目标网的已布通铜」设为保护障碍：本板 dump 铜箔为空，seed 0 个铜对象、保护 0 网，只对 188 个目标网重布。
- 结果：362.5s，routed=**185**、failed=3（全部 `unreachable`，无 budget 超时）。日志：`route_original.log`。

**方案 B（难网优先）：**
```
python -I tools/routing_batch/route_targeted.py ... \
  --needs tools/routing_batch/plans/B06-5_CONV2/needs_hardfirst.json \
  --out  tools/routing_batch/plans/B06-5_CONV2/plan_hardfirst.json \
  --rounds 0 --max-states 1500000
```
- 难网排序按「焊盘数 + 跨度」降序（多引脚长跨度优先），`needs_hardfirst.json` 留档。
- 结果：244.2s，routed=**175**、failed=13。日志：`route_hardfirst.log`。
- 两份方案独立几何复验均为 0 违规、0 连通性失败；按「布通数更高且零 Clearance 冲突」取方案 A（185 > 175）。

**合并尝试（已否决）**：方案 B 独有布通网 `/B06_S08_CONV2/C2_W_ADDR4` 曾被合入方案 A 形成 186 网候选，但独立复验发现该网与 `C2_W1_8`（track-track 0 mil）、`C2_ADD_SEL1`（track-track / track-via / via-via 0 mil）存在 8 处 Clearance 冲突，违反零冲突准则，故**弃用该合并方案**、未写入最终 `plan.json`。

- 未使用 `easyeda pcb route solve`：全部目标网均由离线 A* 处理，且 route solve 仅支持 TOP/BOTTOM 单层零过孔，不适用于本板跨层网。
- 无 budget 超时失败网；3 个失败网均为 A* 在既有拥塞下穷尽可达状态空间的 `unreachable`，加大 `--max-states` 无效，按铁律 13 跳过。

## 4. 布线统计（最终 plan.json）

Layer 索引 0..5 对应物理层 [1,2,15,16,17,18]；线宽 10 mil。

| 指标 | 数值 |
|---|---|
| 成功布线网数 | **185 / 188**（98.4%） |
| 走线段总数 | **2508** |
| 过孔总数 | **259** |
| 走线总长 | **313458.3 mil** |
| 单网走线数范围 | 3 ~ 54 |
| 单网过孔数范围 | 0 ~ 7 |
| 最长网 | `/B06_S08_CONV2/C2_OC1`（54 段 / 5 过孔 / 6411.8 mil） |
| 最多过孔网 | `/B06_S08_CONV2/C2_SP_LAST`（39 段 / 7 过孔 / 4584.8 mil） |
| 布通构成 | `$5N` 局部网 60/60；`/B06_S08_CONV2/C2_*` 120/123；短名网 5/5 |

角度合规：**H=851、V=445、45°=1212，共 2508/2508 = 100% H/V/45°**；无非标准角度段。

## 5. 失败网 / 留待用户处理（共 3 个，全部 `unreachable`）

全部标记「**留待用户处理**」，未写入 plan.json，未引入任何绕行/混乱走线或 Clearance 违规：

- `/B06_S08_CONV2/C2_SP_TC0`
- `/B06_S08_CONV2/C2_W_ADDR4`
- `/B06_S08_CONV2/C2_W_ADDR5`

失败均发生在 pass1 后段（第 157、178、179 网），原因是前序已布网累积拥塞下，密集卷积网在 6 层净空/过孔约束中无可通路；非时间预算耗尽。按铁律 13 交用户在 EDA GUI 手动补布。

## 6. 电源网处理说明

本板 `signal_nets` 不含 GND / +5V / +VLED（board_index 已排除）；按铁律 11 全部不碰：未生成 `power_plan.json`，未铺铜、未加 power-plane / via-stitch、未造任何电源网铜或过孔。电源网 DRC Connection Error 属用户手动处理范围，不计入 AI 布线失败。

## 7. 自检结果（独立脚本复算，全部 PASS）

1. **格式**（`_check_plan.py`）：plan.json 为 JSON 数组，185 项；每项 `{"net","width":10,"lines":[{"Layer":0..5,"X1","Y1","X2","Y2"}],"vias":[[x,y]],"failed":false}` 齐全；格式违规 0、重复网 0。
2. **网络白名单**：仅含 needs.json 中的 185 个网；无 GND/+5V/+VLED；无越界网。
3. **板框内**：所有走线端点与过孔坐标均落在本板 `outline.bbox`（minX=-5, minY=-3233.3465, maxX=3942.0079, maxY=5）内，越界点 0。
4. **角度**：2508/2508 段为 H/V/45°（100%）。
5. **净空与连通性**（独立 `verify_plan.py`，shapely 几何复算）：`violations: {}`，`connectivity failures: 0`，RESULT PASS。具体阈值：track-track 中心线距 ≥14.02 mil、track-pad ≥11 mil、via-track ≥23 mil、via-pad ≥18 mil、via-via ≥30 mil、板边距 track ≥15 / via ≥22 mil，均无违规。
6. **固定对象**：plan.json 无任何元件坐标、板框（layer 11）、pad、J/LED/Q/R/RP 改动项。
7. 复验报告留档：`verify_report.json`。

## 8. 异常

1. **本板 dump 为 2 层、零既有铜**：`copperLayers=2`，`copper.lines=0`、`copper.vias=0`、`routedLines=0`（与 B06-1/B06-2 的 6 层 / 大量既有铜不同）。本规划按手册固定使用 6 层索引 [1,2,15,16,17,18]，其中 259 个过孔涉及内层切换；**主控在阶段 4 应用前须确认本板已升级为 6 层且内层 15/16/17/18 设为 SIGNAL**，否则含内层的走线/过孔无法落地。此为数据快照层面的观察，规划代理未改动任何层设置。
2. **板框为 AABB 近似**：dump 的 `partial` 提示板框为矩形近似（连接器返回格式异常），边缘距离计算为近似值；所有规划点仍在 bbox 内且满足 ≥15/22 mil 边距。
3. **合并方案否决**：见第 3 节，186 网合并候选因 8 处 Clearance 冲突弃用，最终交付 185 网零冲突方案。
4. 未生成端点对补证文件（route solve 不适用于本板跨层网）。

## 9. 交付物

- `tools/routing_batch/plans/B06-5_CONV2/plan.json`（必需，185 网，格式正确、零 Clearance 冲突）
- `tools/routing_batch/plans/B06-5_CONV2/report.md`（本文件）
- `tools/routing_batch/plans/B06-5_CONV2/needs.json`（188 个目标网，原顺序）
- `tools/routing_batch/plans/B06-5_CONV2/needs_hardfirst.json`（难网优先网序）
- `tools/routing_batch/plans/B06-5_CONV2/plan_hardfirst.json`（备选方案，175 网，零冲突）
- `tools/routing_batch/plans/B06-5_CONV2/route_original.log`、`route_hardfirst.log`（两次运行留档）
- `tools/routing_batch/plans/B06-5_CONV2/_check_plan.py`、`verify_report.json`（自检脚本与复验结果）
- 未生成 `power_plan.json`（按铁律，电源网交用户手动处理）
