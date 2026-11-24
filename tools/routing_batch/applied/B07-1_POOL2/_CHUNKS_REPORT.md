# B07-1_POOL2 分批 plan-apply 报告

- 工程：74CNN-BRD（uuid `86c1d8c59be2462ebb49fab075a5c297`）
- PCB：B07-1_POOL2（uuid `d16eb9f60c215e55`），仅此一板
- EDA 窗口：`279a74cc-15c7-4567-a465-2e3e2fbbbbb3`（全程未变，health found / connectorVersionOk=true）
- 方法：仅 `easyeda pcb plan-apply` 显式坐标队列；每批显式
  `--layer-map 0=1,1=2,2=15,3=16,4=17,5=18 --project-uuid 86c1d8c59be2462ebb49fab075a5c297 --doc d16eb9f60c215e55 --window <W> --project 74CNN-BRD`。
  未使用 autoroute / route-short / GUI 自动布线；未修改 config.inf；全程串行，无并发 plan-apply。

## 一、逐批结果

| 批次 | 网数 | 累计网数 | 线段 | 过孔 | selfcheck | dry-run | apply ok/reconciled | exit | save saved |
|---|---:|---:|---:|---:|---|---|---|---:|---|
| 01 | 3 | 3 | 196 | 26 | PASS | ok | true / true | 0 | true |
| 02 | 4 | 7 | 207 | 24 | PASS | ok | true / true | 0 | true |
| 03 | 5 | 12 | 219 | 26 | PASS | ok | true / true | 0 | true |
| 04 | 5 | 17 | 210 | 22 | PASS | ok | true / true | 0 | true |
| 05 | 6 | 23 | 217 | 31 | PASS | ok | true / true | 0 | true |
| 06 | 6 | 29 | 204 | 26 | PASS | ok | true / true | 0 | true |
| 07 | 7 | 36 | 222 | 19 | PASS | ok | true / true | 0 | true |
| 08 | 8 | 44 | 219 | 20 | PASS | ok | true / true | 0 | true |
| 09 | 9 | 53 | 223 | 22 | PASS | ok | true / true | 0 | true |
| 10 | 10 | 63 | 218 | 29 | PASS | ok | true / true | 0 | true |
| 11 | 11 | 74 | 215 | 20 | PASS | ok | true / true | 0 | true |
| 12 | 14 | 88 | 212 | 28 | PASS | ok | true / true | 0 | true |
| 13 | 19 | 107 | 217 | 27 | PASS | ok | true / true | 0 | true |
| 14 | 32 | 139 | 199 | 46 | PASS | ok | true / true | 0 | true |
| 15 | 49 | 188 | 219 | 28 | PASS | ok | true / true | 0 | true |
| 16 | 42 | 230 | 162 | 6 | PASS | ok | true / true | 0 | true |

合计：16/16 批、230 网（manifest 去重后亦为 230）、计划 3359 线段 + 400 过孔。
每批 `otherNetsIntact=true`、`passes=1`、`mismatches` 为空集合；无失败批、无部分写入、无断连。
终检回读铜线 3363 段（比计划多 4 段，为编辑器对个别同网同层线段的拆分；逐网长度与计划完全一致）、过孔 400 个；铜仅出现在 230 个目标网，非目标网无新增铜。

## 二、DRC 前后对比（权威回读：doc reload 后 dump + drc）

| 项目 | 前（_before_drc.json） | 后（_final_chunks_drc.json） |
|---|---:|---:|
| passed | false | false |
| 总违规 | 815 | 267 |
| Connection Error | 815 | 267 |
| Clearance | 0 | 0 |
| 信号未连接点（排除 GND/+5V/+VLED） | 584（238 网） | 36（8 网） |
| GND | 148 | 148 |
| +5V | 50 | 50 |
| +VLED | 33 | 33 |

- 全部 230 个目标网违规数归零；残余 36 点均落在**不在本次计划内**的 8 个信号网：
  `/B07_S05_POOL2/NPOOL_SEL` 10、`/B07_S05_POOL2/S_RD` 5、`RESET_N` 5、
  `/B07_S05_POOL2/OX_LAST` 4、`/B07_S05_POOL2/RUN` 4、`/B07_S05_POOL2/C_EN` 3、
  `POOL2_IN_ADDR2` 3、`POOL2_OUT_DATA6` 2。留待用户处理，不在本板本批次范围内。
- 残余项 objType 仅 `TH Pad` / `SMD Pad`；无 Teardrop / Via 特例。
- Clearance 为 0，未触发定向回退；未做整板重试。

## 三、固定对象与写入核对

- 158 个器件前后逐对象（primitiveId / designator / 位置 / 旋转 / bbox / 焊盘）完全一致，其中 127 个 J/LED/Q/R/RP 类固定对象零改动。
- 板框（layer 11）bbox 前后一致；丝印 474 条前后一致；DRC 规则配置前后一致。
- 铜层仅 1/2/15/16/17/18；layer 11 无铜写入。
- 板框为 AABB 近似（connector 报 outline format unexpected-start:R），边距类判定仅为近似；本轮 Clearance 为 0，无近似导致的违规。

## 四、保存与异常

- 16 批每批 `easyeda pcb save` 均 `saved=true`；终检前 `easyeda doc reload d16eb9f60c215e55` 成功（saved → closed → reopened，无 18s 超时，窗口 UUID 未变）。
- 异常：无。失败批号：无。断连：无。回滚：无。
- chunk_12 一批耗时较长但正常完成；其余批次正常。
- 排除项：GND/+5V/+VLED 未连接点属于未铺铜的电源网络，本批次计划不含这些网，未作处理。

## 五、证据路径（均相对 `D:\Document\tempPrj\74Series-CNN`）

- 计划：`tools/routing_batch/plans/B07-1_POOL2/chunks/manifest.json`，`chunk_01.json` … `chunk_16.json`
- 批次日志：`tools/routing_batch/applied/B07-1_POOL2/chunk_logs/chunk_XX_selfcheck.log`、`chunk_XX_dryrun.log`、`chunk_XX_apply.log`、`chunk_XX.exit`、`chunk_XX_save.log`（XX=01..16）
- 基线：`tools/routing_batch/applied/B07-1_POOL2/_before.json`、`_before_drc.json`
- 终检：`tools/routing_batch/applied/B07-1_POOL2/_after_chunks.json`、`_final_chunks_drc.json`、`chunk_logs/reload_final.log`、`chunk_logs/health_after_16.json`
- 本报告：`tools/routing_batch/applied/B07-1_POOL2/_CHUNKS_REPORT.md`
