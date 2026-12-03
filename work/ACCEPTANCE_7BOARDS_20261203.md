# 7 块板返工验收结论（B06 除外）

时间：2026-12-03  
范围：B05A-1、B07A-1、B08A-1、B09A-12、B10A-1、B10A-2、B10A-3  
依据：`work/<BOARD>/d_drc.json`（B08 用 `drc_after_nudge.json`）、`d_apply_summary.json`、`HANDOFF_STATUS.json`、`out/<BOARD>/rework_move_summary.json`、虚拟验证报告与网表导出日志。

## 一、总判定

**不能签“7 块全部完成/全 PASS”。**

拆分来看：

| 验收项 | 结果 |
|---|---|
| 连接器搬位 / 焊盘物理重合 | **PASS**：5 块搬位板均 60/60，最大偏差 0.000 mil；B10A-3 的 64p `J20901` 复位后 64/64 |
| B10A 22 处改名落地 | **PASS（EDA 现场）**：B10A-1 2 处、B10A-2 11 处、B10A-3 9 处，已在当前 PCB 中 |
| DRC Clearance | **PASS**：7/7 为 0（B08 以 R306 上移 4 mil 后的 `drc_after_nudge.json` 为准） |
| 目标信号网全部布通 | **FAIL**：4 块板仍有 40 根可布目标网未布通 |
| 网表重导出 | **BLOCKED**：B05/B07 导出失败，官方桥 `localhost:49620` 未运行；B10 三份 `.net` 仍是 11-30/12-01 旧文件 |
| 实物 16 向量 | **NOT RUN**：05:05 的 16/16 是虚拟目标模型；DUT 跳过全部 35 个连接器，不能证明接缝/实物 |

结论：**“连接器改动 + 改名 + Clearance”通过；“信号全布通 + 网表 + 实物仿真”未通过。**

## 二、逐板实测

> 目标网数按 `REWORK_MANIFEST_7BOARDS_20261203.json` 的 `affected_nets`；已布数按 `d_apply_summary.plan_nets`。  
> 全板 Conn. 是 DRC `Connection Error` 计数，不等于目标网缺失数。

| 板 | 搬位/几何 | 目标网 | 已布 | 缺（可布） | 全板 Conn. | Clearance | Netlist Error | 目标网判定 |
|---|---|---:|---:|---:|---:|---:|---:|---|
| B05A-1 | J3/J4 搬位，60/60 | 51 | 34 | **17** | 255 | 0 | **1** | FAIL |
| B07A-1 | J3/J4 搬位，60/60 | 51 | 46 | **5** | 432 | 0 | **1** | FAIL |
| B08A-1 | J3/J4 搬位，60/60 | 99 | 83 | **16** | 375 | 0（nudge 后） | 0 | FAIL |
| B09A-12 | J2 搬位，60/60 | 3 | 3 | 0 | 180 | 0 | 0 | 目标 PASS |
| B10A-1 | J3/J4 搬位，60/60 | 52（39 可布 + 13 单焊盘） | 37 | **2** | 372 | 0 | 0 | FAIL |
| B10A-2 | 连接器未搬位 | 9 | 9 | 0 | 550 | 0 | 0 | 目标 PASS |
| B10A-3 | 连接器未搬位；`J20901` 64/64 | 9 | 9 | 0 | 597 | 0 | 0 | 目标 PASS |

合计：**274 个目标网** = 221 已布 + 40 可布未布 + 13 单焊盘无需布线。  
真正阻塞信号完整性的，是 **40 根可布目标网**，不是 274 全部。

### 缺失清单

- **B05A-1（17）**：`/B05_S05_POOL1/ADC1`、`POOL1_BUSY`、`POOL1_IN_ADDR11`、`POOL1_IN_ADDR8`、`POOL1_IN_ADDR9`、`POOL1_MEM_NCE_OUT`、`POOL1_MEM_REQ`、`POOL1_MEM_WE`、`POOL1_OUT_ADDR1`、`POOL1_OUT_ADDR10`、`POOL1_OUT_ADDR3`、`POOL1_OUT_ADDR4`、`POOL1_OUT_ADDR5`、`POOL1_OUT_DATA1`、`POOL1_OUT_DATA2`、`POOL1_OUT_DATA6`、`RESET_N`。  
  其中 **`RESET_N` 未布通**，属功能关键网。
- **B07A-1（5）**：`/B07_S05_POOL2/KC1`、`/B07_S05_POOL2/S_WT`、`P2_DONE`、`P2_START`、`POOL2_BUSY`。
- **B08A-1（16）**：`/B08_S09_FC1/FC_A1_0`、`FC_A1_2`、`FC_A1_4`、`FC_A1_5`、`FC_A1_6`、`FC_A1_7`、`FC_A2_4`、`FC_BM9`、`FC_P3_15`、`FC_P4_11`、`FC_P4_15`、`FC_P4_7`、`FC_P4_9`、`FC_PSUM13`、`FC_SHIFT_EN`、`CLK`。  
  其中 **`CLK` 未布通**，是跨板时钟主干。
- **B10A-1（2 根可布）**：`DATA0`、`ARGMAX_DONE`。  
  另有 13 个单焊盘网按 K64 无需布线：`BYTE0`、`GT`、`M31_INV`、`MAX31`、`S31_INV`、`SCORE31`、`ARGMAX_START`、`MEM_ACK`、`MEM_DONE`、`RESET_N`、`SCORE_ADDR0`、`SCORE_ADDR2`、`SCORE_RD`。
- **B09A-12 / B10A-2 / B10A-3**：目标网分别 3/3、9/9、9/9，缺失 0。

## 三、三个验收阻塞

### 3.1 B05/B07 各有 1 个 Netlist Error

- `B05A-1/d_drc.json`：`Connection 255 + Netlist Error 1 + Clearance 0`，`result.passed=false`。
- `B07A-1/d_drc.json`：`Connection 432 + Netlist Error 1 + Clearance 0`，`result.passed=false`。
- DRC 自带提示是“stale Board binding”方向，但绑定里的 schematic UUID 与目标一致；**未执行 rebind，也未做 pad 级 netlist 对比**，因此不能认定“只是误报”。
- 这两块又恰好是 `netlist_export.log` 里导出失败的板（`FAIL no PROTEL rc 1 len 0`），需一起查。

### 3.2 网表没有重导出，B10 的 22 处改名没有进入仿真网表

- `Simulation3/B10/B10A-1_ARGMAX.net`：2026-12-01 04:02:58，169,441 B。
- `B10A-2_ARGMAX.net`：2026-11-30 22:41:09，87,849 B。
- `B10A-3_ARGMAX.net`：2026-12-01 04:10:14，137,678 B。
- `work/netlist_backup_20261203/*.net` 只是 8:26 的旧内容副本：B10A-1 的 `SPARE_50` 仍包含 `J4-50`，`RESULT_IN3` 不含 `J4-50`，**不能用它证明 22 处改名已导出**。
- 官方桥 `localhost:49620` 未运行，`easyeda sch netlist --type protel` 返回 `Netlist export returned no file`。

### 3.3 16/16 PASS 是虚拟模型，不是实物

- `REWORK_TARGET_SIM_20261203.log` 05:05：`ALL 16 VECTORS: PASS`，16/16，Errors 0。
- `DUT_BEFORE_patch2.v` 与 `DUT_AFTER_virtual.v` 字节级同 hash `1772f64c2422212bf2ff8da8cfb65d32a56df2243570a6b1b05d254c58b9a563`。
- DUT 生成器 `skipped: conn: 35`，网按名字全局合并；所以 16/16 只证明“22 处改名没破坏逻辑网表”，**不证明连接器接缝**。
- 虚拟报告自己的结论也是“可以进入实物返工”，不是“实物已验收”。

## 四、可签与不可签

**可签（有独立证据）：**

- 5 块搬位板的连接器焊盘物理重合 60/60、最大偏差 0.000 mil（`rework_move_summary.json`）。
- B10A-3 的 `J20901` 64/64、0.000 mil（`fix_dump_after.json` / `fix_center.json`）。
- 7/7 板 Clearance Error 0（B08 用 `drc_after_nudge.json`）。
- B10A 22 处改名已在当前 EDA 落地（虚拟 + 现场记录）。

**不可签：**

- “7 块信号全部布通”：还有 40 根可布目标网缺失。
- “网表已更新”：B10 三份 `.net` 仍是旧文件，22 处改名未导出。
- “实物 16 向量通过”：未在当前 EDA 网表上重跑；虚拟 16/16 不含连接器。
- “B05/B07 无遗留问题”：各有 1 个 Netlist Error，原因未查清。

## 五、需要用户裁决的两件事

1. **40 根未布通网怎么处理**：接受 K65 的“底部 IC 与连接器之间只有 13 mil 逃逸缝”结构限制，按挂起项验收；还是按 K65 动布局（IC 块整体上移约 300 mil）后重布。后者会改布局并触发重布/重验。
2. **B05/B07 的 Netlist Error 1**：先按 DRC 提示做 `board rebind` 验证，还是先做 pad 级网表对比定位具体引脚；未定位前不建议签“已消除”。

B06 组不在本结论内，仍是独立未决项。

## 六、证据索引

- 状态：`work/<BOARD>/HANDOFF_STATUS.json`
- 应用摘要：`work/<BOARD>/d_apply_summary.json`
- 原始 DRC：`work/<BOARD>/d_drc.json`；B08 最终用 `work/B08A-1/drc_after_nudge.json`
- 搬位摘要：`.work_b05r_route_20261202/out/<BOARD>_PCB/rework_move_summary.json`
- 执行结果：`work/REWORK_RESULT_7BOARDS_20261203.md`
- 网表失败日志：`work/netlist_export.log`
- 虚拟报告：`Simulation3/verification_20261201/REWORK_VIRTUAL_VERIFY_VERDICT_20261203.md`
- 16 向量日志：`Simulation3/verification_20261201/rework_verify/REWORK_TARGET_SIM_20261203.log`
