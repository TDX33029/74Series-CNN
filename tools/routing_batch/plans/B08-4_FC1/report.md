# B08-4_FC1 信号网离线布线规划报告

- 板名：B08-4_FC1（uuid `bee5fd029b4385d7`）
- 工程目录：`D:\Document\tempPrj\74Series-CNN`
- 阶段：第 3 步**纯离线规划**——未访问 localhost:49620/60832，未运行任何连接编辑器的 easyeda 子命令，未 kill/启动 lceda-pro。
- 输入快照：`tools/routing_batch/data/B08-4_FC1.json`
- 目标网来源：`tools/routing_batch/data/board_index.json` → `boards[B08-4_FC1].signal_nets`（基线信号未连接 475 点 / 197 网）
- 板框 bbox（mil）：minX=-5, minY=-3233.3465, maxX=3942.0079, maxY=5
- 单网预算：主遍 1500000 states/焊盘对（含 3 轮 rip-up），恢复遍 3000000 states/焊盘对；超时/不可达即标记「留待用户处理」并跳过，不死磕。

## 1. 目标网清单

目标网 **197** 个，已全部写入 `needs.json`（JSON 数组，197 项，无重复、不含电源网）。网名分三类：`$2N*` / `$4N*` 自动命名网 60 个、`/B08_S09_FC1/FC_*` 层次网 115 个、顶层网（CLK、DATA*、FC1_* 等）22 个。按焊盘数：2 焊盘网为主，含少量 4~9 焊盘总线。快照中现有铜箔为 0 line / 0 via，故保护障碍为空，197 网从零起布。

## 2. 规划命令与来源

全部由纯离线脚本 `tools/routing_batch/route_targeted.py`（基于 `manual_router2.py` 的 5 mil 网格 A*，6 层 [1,2,15,16,17,18]，H/V/45° + 过孔）求解。**未使用 `route solve` 补证**（本板多为跨层/多焊盘网，超出 route solve 的单层零过孔能力），**未运行 `autoroute` / `route-short` / 任何 EDA 命令**。

主遍（全 197 网，含 3 轮 rip-up）：
```
python -I tools/routing_batch/route_targeted.py \
  --board tools/routing_batch/data/B08-4_FC1.json \
  --needs tools/routing_batch/plans/B08-4_FC1/needs.json \
  --out  tools/routing_batch/plans/B08-4_FC1/plan.json \
  --rounds 3 --max-states 1500000
```
结果：pass1 162 通 / 35 未通（1036.7s）；round1 → 171 通 / 26 未通；round2 → 170 通 / 27 未通；round3 → **174 通 / 23 未通**。日志：`route.log`。

恢复遍（仅 23 个未通网，把主遍成功的 174 网铜箔 2860 line + 359 via 注入快照副本 `_aug_board.json` 设为保护障碍，避免与已通网重叠）：
```
python -I tools/routing_batch/route_targeted.py \
  --board tools/routing_batch/plans/B08-4_FC1/_aug_board.json \
  --needs tools/routing_batch/plans/B08-4_FC1/_failed_nets.json \
  --out  tools/routing_batch/plans/B08-4_FC1/_recovery_plan.json \
  --rounds 1 --max-states 3000000
```
结果：再通 2 网（`/B08_S09_FC1/FC_INDEX8`、`/B08_S09_FC1/FC_W_ADDR4`，共 58 line + 10 via；223.2s）。按 net 去重合并进 `plan.json`。日志：`recovery.log`。其余 21 网在恢复遍放大预算后仍全部判 `unreachable`，按铁律 13 标记「留待用户处理」，不再死磕。

## 3. 布线结果

| 指标 | 数值 |
|---|---|
| 目标网数 | 197 |
| 成功规划网数 | **176**（主遍 174 + 恢复遍 2） |
| 未布通（留待用户处理） | **21** |
| 成功率 | 89.3% |
| 走线段数 | 2918 |
| 过孔数 | 369 |
| 走线总长 | 338742.0 mil |
| H/V/45° 合规率 | **100%**（H 526 / 45° 1454 / V 938，非标准角 0） |

成功网焊盘数分布：2 焊盘 146、3 焊盘 14、4 焊盘 4、5 焊盘 10、6 焊盘 1、7 焊盘 1。

## 4. 失败网清单（21 网，留待用户处理）

| 网名 | 焊盘数 | 原因 |
|---|---:|---|
| $2N2356 | 2 | 不可达（unreachable） |
| $2N2395 | 2 | 不可达 |
| $2N2399 | 2 | 不可达（主遍 budget，恢复遍放大预算仍不可达） |
| $2N2453 | 2 | 不可达 |
| $2N2483 | 2 | 不可达 |
| $4N100 | 2 | 不可达 |
| $4N88 | 2 | 不可达 |
| /B08_S09_FC1/FC_INDEX7 | 5 | 不可达 |
| /B08_S09_FC1/FC_MX1_1 | 2 | 不可达 |
| /B08_S09_FC1/FC_MX1_2 | 2 | 不可达 |
| /B08_S09_FC1/FC_MX2_0 | 2 | 不可达 |
| /B08_S09_FC1/FC_MX2_1 | 2 | 不可达 |
| /B08_S09_FC1/FC_MX2_5 | 2 | 不可达 |
| /B08_S09_FC1/FC_N400_7 | 2 | 不可达 |
| /B08_S09_FC1/FC_NEURON0 | 8 | 不可达 |
| /B08_S09_FC1/FC_NEURON1 | 7 | 不可达 |
| /B08_S09_FC1/FC_NEURON_PE_N | 2 | 不可达 |
| /B08_S09_FC1/FC_W_ADDR6 | 2 | 不可达 |
| CLK | 5 | 不可达 |
| FC1_BUSY_N | 4 | 不可达 |
| FC1_MEM_NCE_IN | 3 | 不可达 |

原因说明：这些网多为跨区域长距离总线/时钟/存储使能网（端点横跨整板），在主遍布通 174 网后的密集铜箔间，网格寻路端点被其他网络铜箔/焊盘包围而判定 unreachable；恢复遍以保护已通网铜箔为前提、放宽至 3000000 states/焊盘对并做 rip-up 后仍全部不可达。按铁律 13 标记「留待用户处理」，不制造混乱走线、不引入 Clearance 违规。

## 5. 电源网处理

GND / +5V / +VLED **未布、未铺铜、未打过孔**，未生成 `power_plan.json`。按铁律 11，三个电源网全部留待用户在 EDA GUI 手动处理（铺铜），AI 不碰。

## 6. 自检与异常

- `plan.json` 为 JSON 数组，176 项，每项含 `net` / `width`(10) / `lines` / `vias` / `failed=false`；网名无重复。
- Layer 索引均为 0..5（对应层 [1,2,15,16,17,18]）；网名全部在 `needs.json` 内；不含任何电源网。
- 所有线段端点与过孔坐标均落在本板 outline.bbox 内；自检 0 错误。
- 全部走线为 H/V/45°，无非标准角，故无需说明非标准角理由。
- 固定对象（J、板框 layer 11、LED/Q/R/RP）零变动；本规划只含目标网走线坐标。
- 主遍 exit=1 系脚本对「仍有失败网」的正常返回（非崩溃）；产物 plan.json 已正常写出并通过自检。
- 未发现其他异常；全程未访问 EDA。
