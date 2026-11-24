# B08-1_FC1 信号网离线布线规划报告

- 板名：B08-1_FC1（uuid `4f81754cd74e0db5`）
- 工程目录：`D:\Document\tempPrj\74Series-CNN`
- 阶段：第 3 步**纯离线规划**——未访问 localhost、未运行任何连接编辑器的 easyeda 子命令、未 kill/启动 lceda-pro。
- 输入快照：`tools/routing_batch/data/B08-1_FC1.json`
- 目标网来源：`tools/routing_batch/data/board_index.json` → `boards[B08-1_FC1].signal_nets`（基线信号未连接 594 点 / 249 网）
- 板框 bbox（mil）：minX=-5, minY=-3233.3465, maxX=3942.0079, maxY=5
- 单网预算：第 1 遍 600000 states/焊盘对；恢复遍 1500000 states/焊盘对；超时/不可达即标记「留待用户处理」并跳过，不死磕。

## 1. 目标网清单

目标网 **249** 个，已全部写入 `needs.json`。按焊盘数分布：2 焊盘 199 网、3 焊盘 27 网、4 焊盘 8 网、5 焊盘 13 网、9 焊盘 2 网。网名前缀主要为 `$3N*`、`/B08_S09_FC1/FC_*`、`/B08_S17_FC1/FC_RQ_*`、`FC1_ACC*`、`FC1_BYTE*`、`FC1_REQ_*`、`DATA*` 等。

## 2. 规划命令与来源

全部由纯离线脚本 `tools/routing_batch/route_targeted.py`（基于 `manual_router2.py` 的 5 mil 网格 A*，6 层 [1,2,15,16,17,18]，H/V/45° + 过孔）求解，**未使用 `route solve` 补证**（本板多为跨层/多焊盘网，超出 route solve 的单层零过孔能力），**未运行 `autoroute` / `route-short` / 任何 EDA 命令**。

第 1 遍（全 249 网）：
```
python -I tools/routing_batch/route_targeted.py \
  --board tools/routing_batch/data/B08-1_FC1.json \
  --needs tools/routing_batch/plans/B08-1_FC1/needs.json \
  --out  tools/routing_batch/plans/B08-1_FC1/plan.json \
  --rounds 0 --max-states 600000
```
快照中现有铜箔为 0 line / 0 via，故保护障碍为空，全部 249 网从零起布。结果 221 通 / 28 未通（耗时 529s）。

恢复遍（仅 28 个未通网）：用 `_augment_board.py` 把第 1 遍成功的 221 网铜箔（3008 line + 362 via）注入快照副本 `_aug_board.json`，使 `route_targeted.py` 将其设为保护障碍，避免恢复走线与已通网重叠：
```
python -I tools/routing_batch/route_targeted.py \
  --board tools/routing_batch/plans/B08-1_FC1/_aug_board.json \
  --needs tools/routing_batch/plans/B08-1_FC1/_failed_nets.json \
  --out  tools/routing_batch/plans/B08-1_FC1/_recovery_plan.json \
  --rounds 1 --max-states 1500000
```
结果再通 7 网（耗时约 252s + rip-up 轮）；按 net 去重合并进 `plan.json`。原始日志：`route.log`、`recovery.log`。

## 3. 布线结果

| 指标 | 数值 |
|---|---|
| 目标网数 | 249 |
| 成功规划网数 | **228**（第 1 遍 221 + 恢复遍 7） |
| 未布通（留待用户处理） | **21** |
| 成功率 | 91.6% |
| 走线段数 | 3274 |
| 过孔数 | 394 |
| 走线总长 | 406129.8 mil |
| H/V/45° 合规率 | **100%**（H 999 / 45° 1609 / V 666，非标准角 0） |

恢复遍额外布通的 7 网：`/B08_S17_FC1/FC_RQ_QVAL0`、`.../FC_RQ_QVAL2`、`.../FC_RQ_QVAL4`、`.../FC_RQ_QVAL6`、`.../FC_RQ_QVAL7`、`.../FC_RQ_SAT2`、`DATA1`。

## 4. 失败网清单（21 网，留待用户处理）

| 网名 | 焊盘数 | 失败原因 |
|---|---:|---|
| /B08_S09_FC1/FC_SUM8 | 2 | 不可达（unreachable） |
| /B08_S17_FC1/FC_RQ_Q8_5 | 2 | 不可达 |
| /B08_S17_FC1/FC_RQ_SAT0 | 3 | 不可达 |
| /B08_S17_FC1/FC_RQ_SAT1 | 3 | 不可达 |
| /B08_S17_FC1/FC_RQ_SAT_POS | 4 | 不可达 |
| FC1_ACC8 | 5 | 不可达 |
| FC1_ACC9 | 5 | 不可达 |
| FC1_ACC11 | 5 | 不可达 |
| FC1_ACC12 | 5 | 不可达 |
| FC1_ACC16 | 3 | 不可达 |
| FC1_ACC20 | 4 | 不可达 |
| FC1_ACC22 | 4 | 不可达 |
| FC1_ACC24 | 5 | 不可达 |
| FC1_ACC26 | 5 | 不可达 |
| FC1_ACC27 | 4 | 不可达 |
| FC1_ACC29 | 5 | 不可达 |
| FC1_ACC30 | 3 | 不可达 |
| FC1_ACC31 | 3 | 不可达 |
| FC1_BYTE0 | 5 | 不可达 |
| FC1_REQ_Q0 | 3 | 不可达 |
| FC1_REQ_START | 2 | 不可达 |

原因说明：这些均为跨板长距离多焊盘卷积/累加总线（端点横跨 x≈235~3455、y≈-3119~-345 mil），在已布通 228 网的密集铜箔间，网格寻路端点被其他网络铜箔/焊盘包围而判定 unreachable；恢复遍用 1500000 states 上限 + rip-up 仍未打通。按铁律 13 标记「留待用户处理」，不再死磕、不制造混乱走线。其中部分网在第 1 遍为 budget 超时（QVAL0/2/4/6/7、DATA1、ACC11/16/26 等），前 5 个与 DATA1 已在恢复遍打通，剩余者即使放大预算仍不可达。

## 5. 电源网处理

GND / +5V / +VLED **未布、未铺铜、未打过孔**，未生成 `power_plan.json`。按铁律 11，三个电源网全部留待用户在 EDA GUI 手动处理（铺铜），AI 不碰。

## 6. 自检与异常

- `plan.json` 为 JSON 数组，228 项，每项含 `net`/`width`(10)/`lines`/`vias`/`failed=false`。
- Layer 索引均为 0..5；网名全部在 `needs.json` 内；不含任何电源网。
- 所有线段端点与过孔坐标均落在本板 outline.bbox 内；自检 0 错误。
- 全部走线为 H/V/45°，无非标准角。
- 固定对象（J、板框 layer 11、LED/Q/R/RP）零变动；本规划只含目标网走线坐标。
- 未发现异常；未访问 EDA。
