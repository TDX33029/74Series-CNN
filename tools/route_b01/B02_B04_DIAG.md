# B02-B04 组 15 块 PCB 现状诊断（只读）

生成时间：2026-11-22T12:48:49　工程：`74CNN-BRD`　数据源：easyeda CLI v1.19.0 只读采集（doc open / pcb layers / pcb dump --include-copper / pcb drc --json）。

> 全程未执行 save / pour / autoroute / modify / track / via / clear / rip-up 等任何写操作；未改动固定对象。

## 1. 汇总表

| 板名 | doc uuid | 层数(启用铜层id) | 元件/焊盘 | tracks/vias/pours | DRC Connection / Clearance | 信号网数 | 信号网未连接数(网数) | 信号网走线覆盖 | 难度 |
|---|---|---|---|---|---|---|---|---|---|
| B02_TIMING | `a8a7bb9eb952a5f7` | 2 (1,2) | 102/464 | 0/0/0 | 428 / 0 | 127 | 252 (108) | 0 (0.0%) | medium |
| B03-1_MEMORY | `d760df1fa8af5bfc` | 2 (1,2) | 98/498 | 0/0/0 | 491 / 0 | 128 | 400 (121) | 0 (0.0%) | medium |
| B03-2_MEMORY | `7f08bbdec72478d8` | 2 (1,2) | 92/484 | 0/0/0 | 484 / 0 | 113 | 410 (113) | 0 (0.0%) | medium |
| B03-3_MEMORY | `7ce97899ea288f46` | 2 (1,2) | 92/470 | 0/0/0 | 460 / 0 | 115 | 386 (114) | 0 (0.0%) | medium |
| B03-4_MEMORY | `822ec5745398cfb8` | 2 (1,2) | 91/378 | 0/0/0 | 375 / 0 | 128 | 291 (125) | 0 (0.0%) | medium |
| B03-5_MEMORY | `42f9160329b94bb4` | 2 (1,2) | 91/354 | 0/0/0 | 340 / 0 | 120 | 273 (114) | 0 (0.0%) | medium |
| B03-6_MEMORY | `e4b2cb67c3463844` | 2 (1,2) | 90/364 | 0/0/0 | 355 / 0 | 112 | 274 (112) | 0 (0.0%) | medium |
| B03-7_MEMORY | `046a237b7518687e` | 2 (1,2) | 89/350 | 0/0/0 | 350 / 0 | 114 | 279 (114) | 0 (0.0%) | medium |
| B03-8_MEMORY | `c03b63553aa7180b` | 2 (1,2) | 87/328 | 0/0/0 | 328 / 0 | 115 | 268 (115) | 0 (0.0%) | medium |
| B04-1_CONV1 | `57b3a17d097a9dc8` | 2 (1,2) | 116/788 | 0/0/0 | 769 / 0 | 258 | 596 (252) | 0 (0.0%) | hard |
| B04-2_CONV1 | `1595c28f09776867` | — | — | — | — | — | — | — | unknown（采集失败） |
| B04-3_CONV1 | `63e51bbf27830514` | — | — | — | — | — | — | — | unknown（采集失败） |
| B04-4_CONV1 | `927fcbdb96452313` | — | — | — | — | — | — | — | unknown（采集失败） |
| B04-5_CONV1 | `4f27caeb9456f979` | — | — | — | — | — | — | — | unknown（采集失败） |
| B04-6_CONV1 | `8895b32d49c2124b` | — | — | — | — | — | — | — | unknown（采集失败） |

## 2. Connection Error 按网统计（电源网 vs 信号网）

| 板名 | 电源网未连接 (GND/+5V/+VLED) | 信号网未连接合计 | 信号网未连接网数 |
|---|---|---|---|
| B02_TIMING | GND=127, +5V=25, +VLED=24（合计 176） | 252 | 108 |
| B03-1_MEMORY | GND=43, +5V=26, +VLED=22（合计 91） | 400 | 121 |
| B03-2_MEMORY | GND=38, +VLED=22, +5V=14（合计 74） | 410 | 113 |
| B03-3_MEMORY | GND=37, +VLED=22, +5V=15（合计 74） | 386 | 114 |
| B03-4_MEMORY | GND=49, +VLED=22, +5V=13（合计 84） | 291 | 125 |
| B03-5_MEMORY | GND=32, +VLED=22, +5V=13（合计 67） | 273 | 114 |
| B03-6_MEMORY | GND=47, +VLED=22, +5V=12（合计 81） | 274 | 112 |
| B03-7_MEMORY | GND=38, +VLED=22, +5V=11（合计 71） | 279 | 114 |
| B03-8_MEMORY | GND=29, +VLED=22, +5V=9（合计 60） | 268 | 115 |
| B04-1_CONV1 | GND=100, +5V=51, +VLED=22（合计 173） | 596 | 252 |
| B04-2_CONV1 | — | — | — |
| B04-3_CONV1 | — | — | — |
| B04-4_CONV1 | — | — | — |
| B04-5_CONV1 | — | — | — |
| B04-6_CONV1 | — | — | — |

### 信号网未连接数 Top 10（每板）

**B02_TIMING**：`CLK`=7；`RESET_N`=6；`/B02_S02_TIMING/WE_S`=5；`/B02_S02_TIMING/MC1`=4；`/B02_S02_TIMING/MC2`=4；`/B02_S02_TIMING/ACK_I`=3；`/B02_S02_TIMING/CNT0`=3；`/B02_S02_TIMING/CNT1`=3；`/B02_S02_TIMING/CNT2`=3；`/B02_S02_TIMING/CNT3`=3。

**B03-1_MEMORY**：`/B03_S04_MEMORIES/MEM_D0`=9；`/B03_S04_MEMORIES/MEM_D1`=9；`/B03_S04_MEMORIES/MEM_D2`=9；`/B03_S04_MEMORIES/MEM_D3`=9；`/B03_S04_MEMORIES/MEM_D4`=9；`/B03_S04_MEMORIES/MEM_D5`=9；`/B03_S04_MEMORIES/MEM_D6`=9；`/B03_S04_MEMORIES/MEM_D7`=9；`/B03_S04_MEMORIES/MEM_NOE_INT`=9；`/B03_S04_MEMORIES/MEM_NWE_INT`=9。

**B03-2_MEMORY**：`/B03_S04_MEMORIES/MADDR0`=9；`/B03_S04_MEMORIES/MADDR1`=9；`/B03_S04_MEMORIES/MADDR2`=9；`/B03_S04_MEMORIES/MADDR3`=9；`/B03_S04_MEMORIES/MADDR4`=9；`/B03_S04_MEMORIES/MADDR5`=9；`/B03_S04_MEMORIES/MADDR6`=9；`/B03_S04_MEMORIES/MADDR7`=9；`/B03_S04_MEMORIES/MEM_D0`=9；`/B03_S04_MEMORIES/MEM_D1`=9。

**B03-3_MEMORY**：`/B03_S04_MEMORIES/MADDR10`=8；`/B03_S04_MEMORIES/MADDR11`=8；`/B03_S04_MEMORIES/MADDR12`=8；`/B03_S04_MEMORIES/MADDR13`=8；`/B03_S04_MEMORIES/MADDR14`=8；`/B03_S04_MEMORIES/MADDR8`=8；`/B03_S04_MEMORIES/MADDR9`=8；`/B03_S04_MEMORIES/MEM_D0`=8；`/B03_S04_MEMORIES/MEM_D1`=8；`/B03_S04_MEMORIES/MEM_NOE_INT`=8。

**B03-4_MEMORY**：`/B03_S04_MEMORIES/MSEL3`=4；`/B03_S04_MEMORIES/MSEL4`=4；`ADDR10`=4；`ADDR11`=4；`ADDR12`=4；`ADDR13`=4；`ADDR14`=4；`ADDR15`=4；`ADDR8`=4；`ADDR9`=4。

**B03-5_MEMORY**：`/B03_S04_MEMORIES/DEC_EN`=4；`/B03_S04_MEMORIES/MSEL0`=4；`/B03_S04_MEMORIES/MSEL1`=4；`/B03_S04_MEMORIES/MSEL2`=4；`/B03_S04_MEMORIES/NOT_MSEL3`=4；`/B03_S04_MEMORIES/NOT_MSEL4`=4；`DATA0`=4；`DATA2`=4；`IMAGE_READY`=4；`MODEL_DONE_N`=4。

**B03-6_MEMORY**：`ARGMAX_BUSY_N`=6；`C2_BUSY_N`=6；`/B03_S04_MEMORIES/POOL1_READ_OE`=4；`ADDR10`=4；`ADDR11`=4；`ADDR12`=4；`ADDR13`=4；`ADDR14`=4；`ADDR15`=4；`ADDR8`=4。

**B03-7_MEMORY**：`/B03_S04_MEMORIES/POOL2_READ_OE`=6；`POOL1_MEM_NCE_OUT`=6；`ADDR0`=5；`ADDR1`=5；`/B03_S04_MEMORIES/POOL1_READ_OE`=4；`ADDR2`=4；`ADDR3`=4；`ADDR4`=4；`ADDR5`=4；`ADDR6`=4。

**B03-8_MEMORY**：`ADDR0`=4；`ADDR1`=4；`ADDR2`=4；`ADDR3`=4；`ADDR4`=4；`ADDR5`=4；`ADDR6`=4；`ADDR7`=4；`C1_BUSY_N`=4；`FC1_BUSY_N`=4。

**B04-1_CONV1**：`/B04_S07_CONV1/C1_BM17`=16；`C1_ACC31`=7；`CLK`=5；`/B04_S07_CONV1/C1_ACC_LD`=4；`/B04_S07_CONV1/C1_ACC_MR_N`=4；`/B04_S13_REQUANT_C1/C1_RQ_SAT_POS`=4；`C1_ACC10`=4；`C1_ACC11`=4；`C1_ACC12`=4；`C1_ACC13`=4。

**B04-2_CONV1**：采集失败，无数据。

**B04-3_CONV1**：采集失败，无数据。

**B04-4_CONV1**：采集失败，无数据。

**B04-5_CONV1**：采集失败，无数据。

**B04-6_CONV1**：采集失败，无数据。

## 3. 板框 bbox（mil，dump 为 AABB 近似）

| 板名 | minX | minY | maxX | maxY |
|---|---|---|---|---|
| B02_TIMING | -5 | -3233.3465 | 3942.0078999999996 | 5 |
| B03-1_MEMORY | -5 | -3233.3465 | 3942.0078999999996 | 5 |
| B03-2_MEMORY | -5 | -3233.3465 | 3942.0078999999996 | 5 |
| B03-3_MEMORY | -5 | -3233.3465 | 3942.0078999999996 | 5 |
| B03-4_MEMORY | -5 | -3233.3465 | 3942.0078999999996 | 5 |
| B03-5_MEMORY | -5 | -3233.3465 | 3942.0078999999996 | 5 |
| B03-6_MEMORY | -5 | -3233.3465 | 3942.0078999999996 | 5 |
| B03-7_MEMORY | -5 | -3233.3465 | 3942.0078999999996 | 5 |
| B03-8_MEMORY | -5 | -3238.3465 | 3942.0078999999996 | 0 |
| B04-1_CONV1 | -5 | -3233.3465 | 3942.0078999999996 | 5 |
| B04-2_CONV1 | — | — | — | — |
| B04-3_CONV1 | — | — | — | — |
| B04-4_CONV1 | — | — | — | — |
| B04-5_CONV1 | — | — | — | — |
| B04-6_CONV1 | — | — | — | — |

## 4. 全局统计与结论

- 板数：15；成功采集 10，失败 5（B04-2_CONV1, B04-3_CONV1, B04-4_CONV1, B04-5_CONV1, B04-6_CONV1）。
- 层数：成功采集的 10 块**全部为 2 层**（启用铜层 id 1=Top、2=Bottom），无 4/6 层；B01 为对照的 6 层板。
- 已有走线板：**无**；零走线板：B02_TIMING, B03-1_MEMORY, B03-2_MEMORY, B03-3_MEMORY, B03-4_MEMORY, B03-5_MEMORY, B03-6_MEMORY, B03-7_MEMORY, B03-8_MEMORY, B04-1_CONV1（tracks=vias=pours=0，需从零布线）。
- 采集板信号网合计 1330；Connection Error 合计 4380（电源网 951、信号网 3429）。
- 难度分布：medium=9, hard=1, unknown=5。

### 布线难度分级依据

- `hard`：信号网 >= 200 或焊盘 >= 700，且仅 2 层可用；本组仅 B04-1_CONV1（258 信号网 / 788 焊盘 / 769 Connection Error）。
- `medium`：信号网 100-199 或焊盘 400-699，且仅 2 层、零走线；B02_TIMING 与 B03-1..8 全部落入此档。
- `easy`：信号网 < 100 且焊盘 < 400（本组无）；若升级到 4+ 层可显著降级。
- 失败板（B04-2..6）无法分级，记为 `unknown`；其网表规模推测与 B04-1 同族，建议恢复连接后按 hard/medium 复核。

### 失败原因与恢复条件

B04-1 完成 DRC 后 EDA 连接器断开（health: windows=[]）；B04-2 doc open 报 connector disconnected before responding，其后所有 open/layers/dump/drc 均报 no connected window。只读约束下不得执行 web reload（含 save）或 doc reload（含 save），故未恢复连接；如实记录失败。

原始快照与命令输出见 `tools/route_b01/diag_dumps/`（`<板名>.json` = dump，`<板名>.layers.json` = 层信息，`<板名>.drc.json` = DRC）。
