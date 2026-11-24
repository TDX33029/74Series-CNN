# B06-4_CONV2 信号网纯离线布线规划报告

## 1. 执行概况

| 项目 | 值 |
|---|---|
| 板名 | B06-4_CONV2 |
| 方法 | 纯离线 `route_targeted.py`（manual_router2 5mil 网格 A*，6 层） |
| 命令 | `python -I tools/routing_batch/route_targeted.py --board tools/routing_batch/data/B06-4_CONV2.json --needs tools/routing_batch/plans/B06-4_CONV2/needs.json --out tools/routing_batch/plans/B06-4_CONV2/plan.json --rounds 0 --max-states 1500000` |
| 目标网数（board_index.signal_nets） | 171 |
| 成功布通网数 | 131（76.6%） |
| 失败网数 | 40（unreachable 25 / budget 超时 15） |
| 走线段数 | 2496 |
| 过孔数 | 308 |
| 走线总长 | 299546.1 mil（约 7608.5 mm） |
| H/V/45° 合规率 | 2496/2496 = 100.0%（无非标准角度段） |
| 运行耗时 | 747.6 s（约 12.5 分钟） |
| 目标网来源/顺序 | board_index.signal_nets 全集；按焊盘跨度+引脚数的困难度降序排列（难网优先），集合完全一致 |
| 已布铜保护障碍 | 0（本板 dump 的 copper.lines/copper.vias 均为 0，无已布通网可保护） |

## 2. 布线来源

全部 131 条成功网均由 `route_targeted.py`（pass1，无 rip-up 轮）产出；未使用 `route solve` 端点对补证（该工具仅支持 TOP/BOTTOM 单层零过孔，本板走线含多内层与过孔，不适用）。未使用任何 EDA 命令、autoroute 或 route-short。

## 3. 自检结果（plan.json）

- JSON 数组，131 项；每项字段严格为 `net/width/lines/vias/failed`，`width=10`、`failed=false`。
- 无 GND / +5V / +VLED；无 needs.json 之外的网；无重复网；失败网未写入 plan。
- 层索引 0..5（对应 [1,2,15,16,17,18]）全部合法；所有走线/过孔坐标均落在 outline.bbox [-5,-3233.3465] ~ [3942.0079,5] 内。
- 自检异常数：0。
- 日志累计统计（tracks=2617 / vias=325）高于 plan 实际值（2496 / 308）：因部分多引脚网先布若干对后失败，`remove_net()` 会撤回该网全部铜，而累计计数器不回退；plan.json 为最终真实产物。

## 4. 成功布线网清单（131 条）

- `/B06_S08_CONV2/C2_MAC_EN`, `MEM_ACK`, `/B06_S08_CONV2/C2_REQ_START_N`, `C2_START`, `/B06_S08_CONV2/C2_ST3`, `C2_REQ_DONE`
- `/B06_S08_CONV2/C2_ST4`, `/B06_S08_CONV2/C2_CNT_RESET_N`, `C2_BUSY`, `MEM_DONE`, `/B06_S08_CONV2/C2_POINT_LAST`, `/B06_S08_CONV2/C2_ST0`
- `CLK`, `/B06_S08_CONV2/C2_ST2`, `/B06_S08_CONV2/C2_POINT_LAST_C`, `/B06_S08_CONV2/C2_ST1`, `/B06_S08_CONV2/C2_KX_LAST`, `/B06_S08_CONV2/C2_KX_LAST_LO_N`
- `MEM_NCE`, `C2_MEM_REQ`, `C2_MEM_WE`, `/B06_S08_CONV2/C2_MEM_STAT_DONE`, `MEM_NOE`, `MEM_NWE`
- `/B06_S08_CONV2/C2_LANE_LAST`, `/B06_S08_CONV2/C2_OC_LAST_LO_N`, `/B06_S08_CONV2/C2_OX_LAST_LO_N`, `/B06_S08_CONV2/C2_ACC_EN`, `/B06_S08_CONV2/C2_IC_LAST_LO_N`, `/B06_S08_CONV2/C2_OUT_STB`
- `/B06_S08_CONV2/C2_OY_LAST_LO_N`, `/B06_S08_CONV2/C2_KY_LAST`, `/B06_S08_CONV2/C2_ACC_MR_N`, `/B06_S08_CONV2/C2_OX_EN`, `/B06_S08_CONV2/C2_IC2`, `MEM_BUSY`
- `/B06_S08_CONV2/C2_IC0`, `/B06_S08_CONV2/C2_KY_LAST_LO_N`, `DATA0`, `/B06_S08_CONV2/C2_OY_PE_N`, `/B06_S08_CONV2/C2_KY0`, `/B06_S08_CONV2/C2_MC1_5`
- `/B06_S08_CONV2/C2_SP_PE_N`, `/B06_S08_CONV2/C2_MC2_3`, `/B06_S08_CONV2/C2_B_LOAD`, `/B06_S08_CONV2/C2_KY1`, `/B06_S08_CONV2/C2_MC1_0`, `/B06_S08_CONV2/C2_MC1_1`
- `/B06_S08_CONV2/C2_MEM_STAT_NCE`, `/B06_S08_CONV2/C2_MC1_6`, `/B06_S08_CONV2/C2_LANE_PE_N`, `/B06_S08_CONV2/C2_OY_EN`, `/B06_S08_CONV2/C2_MC1_2`, `/B06_S08_CONV2/C2_IMG_LAST`
- `/B06_S08_CONV2/C2_OC_PE_N`, `/B06_S08_CONV2/C2_OUT_BUF_N`, `/B06_S08_CONV2/C2_MC1_7`, `/B06_S08_CONV2/C2_KXKY_LAST`, `/B06_S08_CONV2/C2_OC_LAST`, `/B06_S08_CONV2/C2_ICXO`
- `/B06_S08_CONV2/C2_WAIT_A_N`, `/B06_S08_CONV2/C2_WAIT_B_N`, `/B06_S08_CONV2/C2_OX_PE_N`, `/B06_S08_CONV2/C2_MC1_4`, `/B06_S08_CONV2/C2_SHIFT_N`, `/B06_S08_CONV2/C2_MEM_STAT_NOE`
- `/B06_S08_CONV2/C2_MEM_STAT_NWE`, `/B06_S08_CONV2/C2_OY_LAST`, `/B06_S08_CONV2/C2_MC2_7`, `/B06_S08_CONV2/C2_KXKY`, `/B06_S08_CONV2/C2_IC_EN`, `/B06_S08_CONV2/C2_MC1_3`
- `/B06_S08_CONV2/C2_ACC_LD`, `C2_BUSY_N`, `/B06_S08_CONV2/C2_ACC_N`, `/B06_S08_CONV2/C2_OX_LAST`, `/B06_S08_CONV2/C2_SHIFT_EN`, `/B06_S08_CONV2/C2_WAIT_B`
- `/B06_S08_CONV2/C2_ACC_CLR_N`, `/B06_S08_CONV2/C2_IC_PE_N`, `/B06_S08_CONV2/C2_KX_PE_N`, `/B06_S08_CONV2/C2_WAIT_A`, `/B06_S08_CONV2/C2_KX1`, `/B06_S08_CONV2/C2_LANE0`
- `C2_REQ_QSTB`, `/B06_S08_CONV2/C2_LANE1`, `/B06_S08_CONV2/C2_KX0`, `C2_DONE`, `/B06_S08_CONV2/C2_ADD_SEL1`, `/B06_S08_CONV2/C2_ADD_SEL0`
- `$2N2673`, `$2N2679`, `$2N2722`, `$2N2729`, `$2N2736`, `$2N2750`
- `$2N2757`, `$2N2771`, `$2N2799`, `$2N2806`, `$2N2813`, `$3N85`
- `$2N2678`, `$2N2684`, `$2N2690`, `$2N2696`, `$2N2703`, `$2N2724`
- `$2N2731`, `$2N2738`, `$2N2745`, `$2N2752`, `$2N2766`, `$2N2780`
- `$2N2787`, `$2N2801`, `$2N2808`, `$2N2815`, `$3N84`, `$2N2676`
- `$2N2682`, `$2N2694`, `$2N2726`, `$2N2733`, `$2N2740`, `$2N2747`
- `$2N2754`, `$2N2768`, `$2N2782`, `$2N2810`, `$3N82`

## 5. 失败网清单（40 条，全部标记「留待用户处理」）

| 网名 | 失败原因 | 处置 |
|---|---|---|
| `/B06_S08_CONV2/C2_IC_LAST` | 在当前已布铜与焊盘障碍下 A* 可达空间穷尽，无合法路径 | 留待用户处理 |
| `/B06_S08_CONV2/C2_SP_LAST` | 在当前已布铜与焊盘障碍下 A* 可达空间穷尽，无合法路径 | 留待用户处理 |
| `/B06_S08_CONV2/C2_OC_EN` | 在当前已布铜与焊盘障碍下 A* 可达空间穷尽，无合法路径 | 留待用户处理 |
| `/B06_S08_CONV2/C2_IC1` | 在当前已布铜与焊盘障碍下 A* 可达空间穷尽，无合法路径 | 留待用户处理 |
| `RESET_N` | 在当前已布铜与焊盘障碍下 A* 可达空间穷尽，无合法路径 | 留待用户处理 |
| `/B06_S08_CONV2/C2_MC2_0` | 在当前已布铜与焊盘障碍下 A* 可达空间穷尽，无合法路径 | 留待用户处理 |
| `/B06_S08_CONV2/C2_MC2_1` | 在当前已布铜与焊盘障碍下 A* 可达空间穷尽，无合法路径 | 留待用户处理 |
| `/B06_S08_CONV2/C2_MC2_2` | 在当前已布铜与焊盘障碍下 A* 可达空间穷尽，无合法路径 | 留待用户处理 |
| `/B06_S08_CONV2/C2_LOOP_CLR_N` | 在当前已布铜与焊盘障碍下 A* 可达空间穷尽，无合法路径 | 留待用户处理 |
| `/B06_S08_CONV2/C2_MC2_4` | 在当前已布铜与焊盘障碍下 A* 可达空间穷尽，无合法路径 | 留待用户处理 |
| `C2_REQ_START` | 在当前已布铜与焊盘障碍下 A* 可达空间穷尽，无合法路径 | 留待用户处理 |
| `/B06_S08_CONV2/C2_MC2_5` | 在当前已布铜与焊盘障碍下 A* 可达空间穷尽，无合法路径 | 留待用户处理 |
| `/B06_S08_CONV2/C2_A_LOAD` | 在当前已布铜与焊盘障碍下 A* 可达空间穷尽，无合法路径 | 留待用户处理 |
| `/B06_S08_CONV2/C2_MC2_6` | 在当前已布铜与焊盘障碍下 A* 可达空间穷尽，无合法路径 | 留待用户处理 |
| `/B06_S08_CONV2/C2_ICX` | 在当前已布铜与焊盘障碍下 A* 可达空间穷尽，无合法路径 | 留待用户处理 |
| `/B06_S08_CONV2/C2_MEM_STAT_ACK` | 在当前已布铜与焊盘障碍下 A* 可达空间穷尽，无合法路径 | 留待用户处理 |
| `/B06_S08_CONV2/C2_MEM_STAT_BUSY` | 在当前已布铜与焊盘障碍下 A* 可达空间穷尽，无合法路径 | 留待用户处理 |
| `/B06_S08_CONV2/C2_KY_EN` | 在当前已布铜与焊盘障碍下 A* 可达空间穷尽，无合法路径 | 留待用户处理 |
| `/B06_S08_CONV2/C2_ICKY` | 在当前已布铜与焊盘障碍下 A* 可达空间穷尽，无合法路径 | 留待用户处理 |
| `/B06_S08_CONV2/C2_KY_PE_N` | 在当前已布铜与焊盘障碍下 A* 可达空间穷尽，无合法路径 | 留待用户处理 |
| `$2N2685` | A* 达 1500000 状态上限（超时/搜索预算耗尽） | 留待用户处理 |
| `$2N2691` | A* 达 1500000 状态上限（超时/搜索预算耗尽） | 留待用户处理 |
| `$2N2697` | A* 达 1500000 状态上限（超时/搜索预算耗尽） | 留待用户处理 |
| `$2N2704` | A* 达 1500000 状态上限（超时/搜索预算耗尽） | 留待用户处理 |
| `$2N2743` | A* 达 1500000 状态上限（超时/搜索预算耗尽） | 留待用户处理 |
| `$2N2764` | A* 达 1500000 状态上限（超时/搜索预算耗尽） | 留待用户处理 |
| `$2N2778` | A* 达 1500000 状态上限（超时/搜索预算耗尽） | 留待用户处理 |
| `$2N2785` | A* 达 1500000 状态上限（超时/搜索预算耗尽） | 留待用户处理 |
| `$2N2792` | A* 达 1500000 状态上限（超时/搜索预算耗尽） | 留待用户处理 |
| `$2N2759` | A* 达 1500000 状态上限（超时/搜索预算耗尽） | 留待用户处理 |
| `$2N2773` | A* 达 1500000 状态上限（超时/搜索预算耗尽） | 留待用户处理 |
| `$2N2794` | A* 达 1500000 状态上限（超时/搜索预算耗尽） | 留待用户处理 |
| `$2N2688` | 在当前已布铜与焊盘障碍下 A* 可达空间穷尽，无合法路径 | 留待用户处理 |
| `$2N2700` | 在当前已布铜与焊盘障碍下 A* 可达空间穷尽，无合法路径 | 留待用户处理 |
| `$2N2761` | A* 达 1500000 状态上限（超时/搜索预算耗尽） | 留待用户处理 |
| `$2N2775` | 在当前已布铜与焊盘障碍下 A* 可达空间穷尽，无合法路径 | 留待用户处理 |
| `$2N2817` | A* 达 1500000 状态上限（超时/搜索预算耗尽） | 留待用户处理 |
| `$2N2789` | 在当前已布铜与焊盘障碍下 A* 可达空间穷尽，无合法路径 | 留待用户处理 |
| `$2N2796` | A* 达 1500000 状态上限（超时/搜索预算耗尽） | 留待用户处理 |
| `$2N2803` | 在当前已布铜与焊盘障碍下 A* 可达空间穷尽，无合法路径 | 留待用户处理 |

失败构成：25 条 `unreachable`（20 条 C2 控制/局部网 + 5 条 $2N 短网），15 条 `budget`（全部为 $2N 卷积密集短网）。按用户铁律 13：不制造混乱走线、不引入 Clearance 违规，单网超时即跳过；本板按密集卷积经验采用 `--rounds 0`，未做 rip-up 轮（rip-up 常净损失或超时）。

## 6. 电源网处理

GND / +5V / +VLED 未布、未铺铜、未打过孔，未生成 `power_plan.json`。按铁律 11/手册规则 3，电源网全部由用户在 EDA GUI 手动处理；本规划不产生任何电源铜。

## 7. 固定对象与异常

- 仅规划目标网走线坐标，未改动排针 J、板框(layer 11)、LED/Q/R/RP 的位置/层/角度；未保存回 EDA。
- dump 带 `partial` 标记：板框为 AABB 近似（连接器报告的非矩形板框），故越界自检以 outline.bbox 为界；非矩形真实边缘附近的走线距板边需用户在 EDA 复核。
- 历史应用记录 `tools/B06_batch/applied/B06-4_FAILURE_RECORD.md` 记载该板曾因布局 rot 变更导致真 DRC Clearance 失败并已回滚；本次纯离线规划基于已回滚的当前 dump，不涉及布局变更。
- 未运行任何连接编辑器的 easyeda 子命令，未访问 localhost，未 kill/启动 lceda-pro。

## 8. 目标网全集（171 条，needs.json 顺序）

```
/B06_S08_CONV2/C2_MAC_EN,MEM_ACK,/B06_S08_CONV2/C2_REQ_START_N,C2_START,/B06_S08_CONV2/C2_ST3,C2_REQ_DONE,/B06_S08_CONV2/C2_ST4,/B06_S08_CONV2/C2_CNT_RESET_N,C2_BUSY,MEM_DONE,/B06_S08_CONV2/C2_POINT_LAST,/B06_S08_CONV2/C2_ST0,CLK,/B06_S08_CONV2/C2_ST2,/B06_S08_CONV2/C2_POINT_LAST_C,/B06_S08_CONV2/C2_ST1,/B06_S08_CONV2/C2_IC_LAST,/B06_S08_CONV2/C2_KX_LAST,/B06_S08_CONV2/C2_KX_LAST_LO_N,MEM_NCE,/B06_S08_CONV2/C2_SP_LAST,C2_MEM_REQ,C2_MEM_WE,/B06_S08_CONV2/C2_MEM_STAT_DONE,MEM_NOE,MEM_NWE,/B06_S08_CONV2/C2_LANE_LAST,/B06_S08_CONV2/C2_OC_LAST_LO_N,/B06_S08_CONV2/C2_OX_LAST_LO_N,/B06_S08_CONV2/C2_ACC_EN,/B06_S08_CONV2/C2_IC_LAST_LO_N,/B06_S08_CONV2/C2_OUT_STB,/B06_S08_CONV2/C2_OY_LAST_LO_N,/B06_S08_CONV2/C2_KY_LAST,/B06_S08_CONV2/C2_ACC_MR_N,/B06_S08_CONV2/C2_OX_EN,/B06_S08_CONV2/C2_IC2,MEM_BUSY,/B06_S08_CONV2/C2_IC0,/B06_S08_CONV2/C2_KY_LAST_LO_N,/B06_S08_CONV2/C2_OC_EN,/B06_S08_CONV2/C2_IC1,DATA0,RESET_N,/B06_S08_CONV2/C2_MC2_0,/B06_S08_CONV2/C2_MC2_1,/B06_S08_CONV2/C2_MC2_2,/B06_S08_CONV2/C2_OY_PE_N,/B06_S08_CONV2/C2_KY0,/B06_S08_CONV2/C2_MC1_5,/B06_S08_CONV2/C2_SP_PE_N,/B06_S08_CONV2/C2_MC2_3,/B06_S08_CONV2/C2_LOOP_CLR_N,/B06_S08_CONV2/C2_B_LOAD,/B06_S08_CONV2/C2_KY1,/B06_S08_CONV2/C2_MC1_0,/B06_S08_CONV2/C2_MC1_1,/B06_S08_CONV2/C2_MEM_STAT_NCE,/B06_S08_CONV2/C2_MC1_6,/B06_S08_CONV2/C2_LANE_PE_N,/B06_S08_CONV2/C2_MC2_4,/B06_S08_CONV2/C2_OY_EN,/B06_S08_CONV2/C2_MC1_2,/B06_S08_CONV2/C2_IMG_LAST,/B06_S08_CONV2/C2_OC_PE_N,/B06_S08_CONV2/C2_OUT_BUF_N,C2_REQ_START,/B06_S08_CONV2/C2_MC1_7,/B06_S08_CONV2/C2_MC2_5,/B06_S08_CONV2/C2_KXKY_LAST,/B06_S08_CONV2/C2_OC_LAST,/B06_S08_CONV2/C2_A_LOAD,/B06_S08_CONV2/C2_ICXO,/B06_S08_CONV2/C2_WAIT_A_N,/B06_S08_CONV2/C2_WAIT_B_N,/B06_S08_CONV2/C2_MC2_6,/B06_S08_CONV2/C2_OX_PE_N,/B06_S08_CONV2/C2_ICX,/B06_S08_CONV2/C2_MC1_4,/B06_S08_CONV2/C2_SHIFT_N,/B06_S08_CONV2/C2_MEM_STAT_NOE,/B06_S08_CONV2/C2_MEM_STAT_NWE,/B06_S08_CONV2/C2_OY_LAST,/B06_S08_CONV2/C2_MEM_STAT_ACK,/B06_S08_CONV2/C2_MC2_7,/B06_S08_CONV2/C2_MEM_STAT_BUSY,/B06_S08_CONV2/C2_KY_EN,/B06_S08_CONV2/C2_KXKY,/B06_S08_CONV2/C2_IC_EN,/B06_S08_CONV2/C2_MC1_3,/B06_S08_CONV2/C2_ACC_LD,C2_BUSY_N,/B06_S08_CONV2/C2_ACC_N,/B06_S08_CONV2/C2_OX_LAST,/B06_S08_CONV2/C2_SHIFT_EN,/B06_S08_CONV2/C2_WAIT_B,/B06_S08_CONV2/C2_ACC_CLR_N,/B06_S08_CONV2/C2_ICKY,/B06_S08_CONV2/C2_IC_PE_N,/B06_S08_CONV2/C2_KX_PE_N,/B06_S08_CONV2/C2_WAIT_A,/B06_S08_CONV2/C2_KY_PE_N,/B06_S08_CONV2/C2_KX1,/B06_S08_CONV2/C2_LANE0,C2_REQ_QSTB,/B06_S08_CONV2/C2_LANE1,/B06_S08_CONV2/C2_KX0,C2_DONE,/B06_S08_CONV2/C2_ADD_SEL1,/B06_S08_CONV2/C2_ADD_SEL0,$2N2673,$2N2679,$2N2685,$2N2691,$2N2697,$2N2704,$2N2722,$2N2729,$2N2736,$2N2743,$2N2750,$2N2757,$2N2764,$2N2771,$2N2778,$2N2785,$2N2792,$2N2799,$2N2806,$2N2813,$3N85,$2N2678,$2N2684,$2N2690,$2N2696,$2N2703,$2N2724,$2N2731,$2N2738,$2N2745,$2N2752,$2N2759,$2N2766,$2N2773,$2N2780,$2N2787,$2N2794,$2N2801,$2N2808,$2N2815,$3N84,$2N2676,$2N2682,$2N2688,$2N2694,$2N2700,$2N2726,$2N2733,$2N2740,$2N2747,$2N2754,$2N2761,$2N2768,$2N2775,$2N2782,$2N2810,$2N2817,$2N2789,$2N2796,$2N2803,$3N82
```
