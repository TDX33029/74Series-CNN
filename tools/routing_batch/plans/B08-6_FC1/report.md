# B08-6_FC1 信号网离线布线规划报告

- 板名：B08-6_FC1（uuid `6caed05b388ce0db`）
- 工程目录：`D:\Document\tempPrj\74Series-CNN`
- 阶段：第 3 步**纯离线规划**——未访问 localhost，未运行任何连接编辑器的 easyeda 子命令，未 kill/启动 lceda-pro，未运行 autoroute / route-short。
- 输入快照：`tools/routing_batch/data/B08-6_FC1.json`（含 101 器件 / 544 焊盘 / 158 个网络；现有铜 986 条 line + 42 个 via）
- 目标网来源：`tools/routing_batch/data/board_index.json` → `boards[B08-6_FC1].signal_nets`
- 板框 bbox（mil）：minX=-5, minY=-3233.3465, maxX=3942.0079, maxY=5

## 1. 目标网清单

**目标网数 = 0。** board_index 中本板 `signal_nets` 为空数组、`signal_unconnected = 0`、`needs_route = False`，即排除电源网后**没有任何信号网存在未连接点**，无需重布。

交叉复核：直接解析原始 DRC `B08-6_FC1_drc_before.json`，全部 203 条 Connection Error 按网络分布为：

| 网络 | Connection Error 数 | 类别 |
|---|---:|---|
| GND | 151 | 电源网（用户手动处理） |
| +5V | 30 | 电源网（用户手动处理） |
| +VLED | 22 | 电源网（用户手动处理） |
| **合计** | **203** | 信号网 0 条 |

`needs.json` 依手册第 2 步从 `signal_nets` 写出，内容为 `[]`。

## 2. 规划命令与来源

按手册第 3 步执行纯离线命令（已布通网络的铜被设为保护障碍，只对目标网重布）：

```
python -I tools/routing_batch/route_targeted.py \
  --board tools/routing_batch/data/B08-6_FC1.json \
  --needs tools/routing_batch/plans/B08-6_FC1/needs.json \
  --out  tools/routing_batch/plans/B08-6_FC1/plan.json \
  --rounds 3 --max-states 1500000
```

脚本输出：`seeded 1028 copper objects, protected 138 nets; targets 0` / `pass1 0.0s routed=0 failed=0` / `plan nets 0`，退出码 0。原始日志见 `route.log`。

因无目标网，未使用端点对 `route solve` / `route check` 补证（无网可补），也未运行任何 EDA 命令。

## 3. 布线结果

| 指标 | 数值 |
|---|---|
| 目标网数 | 0 |
| 成功规划网数 | 0 |
| 失败/未布通网数 | 0 |
| 走线段数 | 0 |
| 过孔数 | 0 |
| 走线总长 | 0 mil |
| H/V/45° 合规率 | 不适用（无新增走线） |

本规划不新增任何走线/过孔；板上既有信号线保持原样。

## 4. 失败网清单

无。全部 203 条未连接点均为电源网，不属于信号布线范围。

## 5. 电源网处理

GND / +5V / +VLED 共 203 条未连接点全部留待用户在 EDA GUI 手动处理（铺铜）。按铁律 3/11，AI 未布、未铺铜、未打过孔，**未生成 `power_plan.json`**。

## 6. 自检与异常

- `plan.json` 为合法 JSON 数组，内容 `[]`（0 项）；每项格式约束（net/width=10/lines/vias/failed=false、Layer 0..5） vacuously 满足。
- 不含任何电源网，不含 needs.json 之外的网；无坐标越界（无新增线段/过孔）。
- 固定对象（J、板框 layer 11、LED/Q/R/RP）零变动；本规划只涉及目标网走线，而目标网为空。
- 未发现异常；未访问 EDA。
