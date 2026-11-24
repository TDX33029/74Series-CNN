# B09-2_FC2 第 3 步离线信号布线规划报告

生成时间：2026-11-24。工程目录：`D:\Document\tempPrj\74Series-CNN`。
本代理仅处理本板一块 PCB，完成后即结束，未派发/追加任何其他板。

## 一、合规声明（铁律自检）

- **未碰 EDA**：未访问 localhost:49620 / 60832，未运行任何连接编辑器的 easyeda 子命令（`pcb dump` / `pcb drc` / `pcb save` / `plan-apply` / `autoroute` / `route-short` / `place` 等），未 kill/启动 lceda-pro。仅运行 `python -I` 离线脚本。
- **未用自动布线**：全部坐标由 `tools/routing_batch/route_targeted.py`（基于 `manual_router2` 5 mil 网格 A*，6 层，H/V/45°+过孔）离线计算，未调用任何 autorouter / route-short。
- **只布信号网**：plan.json 不含 GND / +5V / +VLED，未生成 power_plan.json，未铺铜/power-plane/via-stitch。
- **固定对象零变动**：规划产物只包含目标网的 `lines`/`vias` 坐标，不含任何 J/板框(layer 11)/LED/Q/R/RP 的改动。
- **角度**：全部为 H/V/45°（详见第五节），无非标准角度段。

## 二、输入与基线

- 输入快照：`tools/routing_batch/data/B09-2_FC2.json`（`pcb dump --include-copper` 完整快照；109 个元件、726 个焊盘、铜线 0 条/过孔 0 个）。
- 需求来源：`tools/routing_batch/data/board_index.json` 中 `B09-2_FC2` 条目：`signal_unconnected = 580`，`signal_nets` 共 **234** 个。
- 板框 bbox（mil）：`minX=-5, minY=-3233.3465, maxX=3942.0079, maxY=5`；坐标系 y 向下为负。
- needs.json：234 个目标网，与 board_index 的 `signal_nets` 完全一致（仅顺序调整为最终采用方案的顺序）。

## 三、执行过程与方案选择

| 轮次 | 脚本 / 顺序 | 网数 | 成功 | 失败 | 说明 |
|---|---|---|---|---|---|
| A | `route_targeted.py --rounds 0`，**难网优先**（多引脚/长跨度在前） | 234 | 153 | 81 | 见 `_route_full.log`、`needs_hardfirst.json`、`plan_hardfirst.json` |
| B | `route_targeted.py --rounds 0`，**board_index 原顺序**（短网在前） | 234 | **178** | 56 | 见 `_route_alpha.log`、`needs_alpha.json` |
| C | 以 B 结果的 3524 个铜对象作保护障碍，仅重布 A 独有的 24 网 | 24 | 0 | 24 | 见 `_seeded_extra.py`、`_route_extra.log`、`plan_extra.json`；全部 `unreachable`，未引入风险 |

- 每轮 `max_states=1500000`，`--rounds 0`（按主控建议，不在大板上做 rip-up 轮）。
- 最终采用 **方案 B**（178/234 成功，布通率 76.1%）。方案 C 未成功补回任何网，合并后仍为 178 网，plan.json 即方案 B 结果，未合并任何有冲突风险的外部铜。
- 失败原因统计（方案 B）：`unreachable` 51 网、`budget`（A* 状态预算耗尽）5 网。按铁律 13 已标记「留待用户处理」，未死磕、未制造绕行乱线。

## 四、plan.json 统计

- 路径：`tools/routing_batch/plans/B09-2_FC2/plan.json`
- 格式：JSON 数组，178 项；每项 `{"net", "width":10, "lines":[{Layer,X1,Y1,X2,Y2}], "vias":[[x,y]], "failed":false}`。
- 所有布线来源：`route_targeted.py` 离线规划（未使用 `easyeda pcb route solve` 端点对补证，本板目标网均为多段/多引脚，单层零过孔的 route solve 不适用）。
- 走线段数：**3096**；过孔数：**428**；走线总长：**446908 mil**（约 11356 mm）。
- 自检： nets 均为 needs.json 子集；Layer 索引 0..5 合法；所有端点/过孔坐标落在 outline.bbox 内；无重复网、无电源网、`width=10`、`failed=false`。格式问题 **0**。

## 五、角度合规率

| 类型 | 段数 | 占比 |
|---|---:|---:|
| 水平 H | 783 | 25.3% |
| 竖直 V | 825 | 26.6% |
| 45° 斜线 | 1488 | 48.1% |
| 非标准角度 | 0 | 0% |
| **标准角度合计** | **3096** | **100.0%** |

全部为 H/V/45° 网格走线，符合铁律 14，无需说明例外。

## 六、失败网清单（留待用户处理，共 56 网）

**A* 搜索空间耗尽 / 不可达（51 网）**：

```
/B09_S09_FC2/FC_A2_3       /B09_S09_FC2/FC_A3_0       /B09_S09_FC2/FC_A3_6
/B09_S09_FC2/FC_ACC_LD     /B09_S09_FC2/FC_B1_3       /B09_S09_FC2/FC_B1_7
/B09_S09_FC2/FC_B2_7       /B09_S09_FC2/FC_B3_1       /B09_S09_FC2/FC_B3_5
/B09_S09_FC2/FC_B3_6       /B09_S09_FC2/FC_B3_7       /B09_S09_FC2/FC_B3_D6
/B09_S09_FC2/FC_BM5        /B09_S09_FC2/FC_BM7        /B09_S09_FC2/FC_P4_6
/B09_S09_FC2/FC_P4_7       /B09_S09_FC2/FC_P4_8       /B09_S09_FC2/FC_P4_12
/B09_S09_FC2/FC_P4_13      /B09_S09_FC2/FC_P4_14      /B09_S09_FC2/FC_P4_15
/B09_S09_FC2/FC_PSUM3      /B09_S09_FC2/FC_PSUM9      /B09_S09_FC2/FC_PSUM11
/B09_S09_FC2/FC_PSUM17     /B09_S09_FC2/FC_PSUM_C0    /B09_S09_FC2/FC_PSUM_C1
/B09_S09_FC2/FC_S12_3      /B09_S09_FC2/FC_S12_4      /B09_S09_FC2/FC_S12_5
/B09_S09_FC2/FC_S12_6      /B09_S09_FC2/FC_S12_7      /B09_S09_FC2/FC_S12_8
/B09_S09_FC2/FC_S12_9      /B09_S09_FC2/FC_S12_10     /B09_S09_FC2/FC_S12_11
/B09_S09_FC2/FC_S34_0      /B09_S09_FC2/FC_S34_2      /B09_S09_FC2/FC_S34_7
/B09_S09_FC2/FC_S34_8      /B09_S09_FC2/FC_S34_10     /B09_S09_FC2/FC_S34_11
/B09_S09_FC2/FC_S34_12     /B09_S09_FC2/FC_S34_13     /B09_S09_FC2/FC_S34_14
/B09_S09_FC2/FC_S34_15     /B09_S09_FC2/FC_S34_16     /B09_S09_FC2/FC_SHIFT_EN
CLK                       FC2_ACC19                 FC2_SAT_FLAG
```

**达到 A* 状态预算上限（5 网，budget）**：

```
$3N10112   $3N10165   $3N10200   $3N10207   $3N10228
```

说明：这 5 个短网在方案 B 中因状态预算耗尽失败；在方案 A（不同布线顺序）中其中有数个已布通，但方案 A 总体成功率更低。按铁律 13 不针对单网无限重试，统一标记「留待用户处理」。

## 七、电源网与异常

- GND / +5V / +VLED 未布、未铺铜、未生成 `power_plan.json`，完全交用户手动处理（铁律 3/11）。
- 异常 1：本板快照铜线/过孔均为 0，`build_seed` 未保护任何已有铜（seeded 0），所有目标网从零起布。
- 异常 2：快照 `partial` 字段提示板框为 AABB 近似（连接器上报的 outline 格式以 `R` 开头），非矩形板的边缘距离判断为近似值；本规划所有坐标仍严格落在该 bbox 内。
- 异常 3：方案 A/C 的日志与中间产物已留档，未并入最终 plan.json，便于主控复核。

## 八、产物清单

```
tools/routing_batch/plans/B09-2_FC2/
├── plan.json            最终交付：178 网，3096 段线，428 过孔
├── report.md            本报告
├── needs.json           234 个目标网（最终方案顺序）
├── _route_full.log      方案 A 日志（难网优先，153/234）
├── _route_alpha.log     方案 B 日志（原顺序，178/234，最终采用）
├── _route_extra.log     方案 C 日志（保护性补布，0/24）
├── plan_hardfirst.json  方案 A 的 plan 留档
├── plan_alpha.json      方案 B 的 plan 留档（= plan.json）
├── plan_extra.json      方案 C 的 plan 留档（空数组）
├── needs_hardfirst.json 方案 A 的 needs 留档
├── needs_alpha.json     方案 B 的 needs 留档
└── _seeded_extra.py     方案 C 离线脚本
```
