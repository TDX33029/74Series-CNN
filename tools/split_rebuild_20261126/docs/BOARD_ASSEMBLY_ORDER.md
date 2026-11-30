# B05～B13 板卡装配顺序与命名对照

> 生成日期：2026-11-30　数据源：`split_projects.json` 的板名映射
> 实测结论：**52/52 板的三件套命名全部一致**（Board / Schematic / PCB），无 Board1、PCB1、Schematic1 残留。

## 一、命名规则（装配时按这个找板）

| 对象 | 命名 | 示例 |
|---|---|---|
| 板组合（Board） | `BxxA-N_模块` | `B06A-3_CONV2` |
| 原理图文档 | `BxxA-N_模块_SCH` | `B06A-3_CONV2_SCH` |
| PCB 文档 | `BxxA-N_模块_PCB` | `B06A-3_CONV2_PCB` |

- `BxxA` 是复合组（如 `B06A`），`N` 是**组内装配序**，从 1 递增。
- 原理图**图页**仍是 EDA 默认页名 `P1`（V4.1.105 宿主拒绝页改名），但原理图**文档名**已改成 `_SCH`，在工程树里可直接按文档名找板。
- 同一组内必须按 `N` 递增拼装；跨组按 `B05 → B13` 的模块编号顺序。

## 二、方案一/方案二（为什么连接器不一样）

| 方案 | 连接器 | 使用范围 | 原因 |
|---|---|---|---|
| 方案一 | 单 64p 连接器 | B04R（11 块，试点） | 早期单接缝、信号数较少，单 64p 够用 |
| 方案二 | 4 × 30p×2（上 2、下 2，正反成对） | **B05～B13（52 块）** | 原接缝表就是该体系；单道接缝 100 个信号网，单 64p 的 54 个信号脚不够 |

方案二每块板都有 4 个 30p×2 连接器：J1/J2 在上边、J3/J4 在下边，正面两个、背面两个，同侧正反焊盘物理重合，叠板时面对面/背对背都能咬合。

## 三、分组总览

| 分组 | 板数 | 板名范围 |
|---|---:|---|
| B05A_POOL1 | 4 | B05A-1_POOL1 ～ B05A-4_POOL1 |
| B06A_CONV2 | 10 | B06A-1_CONV2 ～ B06A-10_CONV2 |
| B07A_POOL2 | 4 | B07A-1_POOL2 ～ B07A-4_POOL2 |
| B08A_FC1 | 12 | B08A-1_FC1 ～ B08A-12_FC1 |
| B09A_FC2 | 12 | B09A-1_FC2 ～ B09A-12_FC2 |
| B10A_ARGMAX | 4 | B10A-1_ARGMAX ～ B10A-4_ARGMAX |
| B11A_BUSFAB | 2 | B11A-1_BUSFAB ～ B11A-2_BUSFAB |
| B12A_HOSTIO | 3 | B12A-1_HOSTIO ～ B12A-3_HOSTIO |
| B13A_LUT | 1 | B13A-1_LUT ～ B13A-1_LUT |
| **合计** | **52** | |

## 四、逐板装配清单

| 全局序 | 分组 | 组内序 | Board | Schematic | PCB |
|---:|---|---:|---|---|---|
| 1 | B05A_POOL1 | 1 | `B05A-1_POOL1` | `B05A-1_POOL1_SCH` | `B05A-1_POOL1_PCB` |
| 2 | B05A_POOL1 | 2 | `B05A-2_POOL1` | `B05A-2_POOL1_SCH` | `B05A-2_POOL1_PCB` |
| 3 | B05A_POOL1 | 3 | `B05A-3_POOL1` | `B05A-3_POOL1_SCH` | `B05A-3_POOL1_PCB` |
| 4 | B05A_POOL1 | 4 | `B05A-4_POOL1` | `B05A-4_POOL1_SCH` | `B05A-4_POOL1_PCB` |
| 5 | B06A_CONV2 | 1 | `B06A-1_CONV2` | `B06A-1_CONV2_SCH` | `B06A-1_CONV2_PCB` |
| 6 | B06A_CONV2 | 2 | `B06A-2_CONV2` | `B06A-2_CONV2_SCH` | `B06A-2_CONV2_PCB` |
| 7 | B06A_CONV2 | 3 | `B06A-3_CONV2` | `B06A-3_CONV2_SCH` | `B06A-3_CONV2_PCB` |
| 8 | B06A_CONV2 | 4 | `B06A-4_CONV2` | `B06A-4_CONV2_SCH` | `B06A-4_CONV2_PCB` |
| 9 | B06A_CONV2 | 5 | `B06A-5_CONV2` | `B06A-5_CONV2_SCH` | `B06A-5_CONV2_PCB` |
| 10 | B06A_CONV2 | 6 | `B06A-6_CONV2` | `B06A-6_CONV2_SCH` | `B06A-6_CONV2_PCB` |
| 11 | B06A_CONV2 | 7 | `B06A-7_CONV2` | `B06A-7_CONV2_SCH` | `B06A-7_CONV2_PCB` |
| 12 | B06A_CONV2 | 8 | `B06A-8_CONV2` | `B06A-8_CONV2_SCH` | `B06A-8_CONV2_PCB` |
| 13 | B06A_CONV2 | 9 | `B06A-9_CONV2` | `B06A-9_CONV2_SCH` | `B06A-9_CONV2_PCB` |
| 14 | B06A_CONV2 | 10 | `B06A-10_CONV2` | `B06A-10_CONV2_SCH` | `B06A-10_CONV2_PCB` |
| 15 | B07A_POOL2 | 1 | `B07A-1_POOL2` | `B07A-1_POOL2_SCH` | `B07A-1_POOL2_PCB` |
| 16 | B07A_POOL2 | 2 | `B07A-2_POOL2` | `B07A-2_POOL2_SCH` | `B07A-2_POOL2_PCB` |
| 17 | B07A_POOL2 | 3 | `B07A-3_POOL2` | `B07A-3_POOL2_SCH` | `B07A-3_POOL2_PCB` |
| 18 | B07A_POOL2 | 4 | `B07A-4_POOL2` | `B07A-4_POOL2_SCH` | `B07A-4_POOL2_PCB` |
| 19 | B08A_FC1 | 1 | `B08A-1_FC1` | `B08A-1_FC1_SCH` | `B08A-1_FC1_PCB` |
| 20 | B08A_FC1 | 2 | `B08A-2_FC1` | `B08A-2_FC1_SCH` | `B08A-2_FC1_PCB` |
| 21 | B08A_FC1 | 3 | `B08A-3_FC1` | `B08A-3_FC1_SCH` | `B08A-3_FC1_PCB` |
| 22 | B08A_FC1 | 4 | `B08A-4_FC1` | `B08A-4_FC1_SCH` | `B08A-4_FC1_PCB` |
| 23 | B08A_FC1 | 5 | `B08A-5_FC1` | `B08A-5_FC1_SCH` | `B08A-5_FC1_PCB` |
| 24 | B08A_FC1 | 6 | `B08A-6_FC1` | `B08A-6_FC1_SCH` | `B08A-6_FC1_PCB` |
| 25 | B08A_FC1 | 7 | `B08A-7_FC1` | `B08A-7_FC1_SCH` | `B08A-7_FC1_PCB` |
| 26 | B08A_FC1 | 8 | `B08A-8_FC1` | `B08A-8_FC1_SCH` | `B08A-8_FC1_PCB` |
| 27 | B08A_FC1 | 9 | `B08A-9_FC1` | `B08A-9_FC1_SCH` | `B08A-9_FC1_PCB` |
| 28 | B08A_FC1 | 10 | `B08A-10_FC1` | `B08A-10_FC1_SCH` | `B08A-10_FC1_PCB` |
| 29 | B08A_FC1 | 11 | `B08A-11_FC1` | `B08A-11_FC1_SCH` | `B08A-11_FC1_PCB` |
| 30 | B08A_FC1 | 12 | `B08A-12_FC1` | `B08A-12_FC1_SCH` | `B08A-12_FC1_PCB` |
| 31 | B09A_FC2 | 1 | `B09A-1_FC2` | `B09A-1_FC2_SCH` | `B09A-1_FC2_PCB` |
| 32 | B09A_FC2 | 2 | `B09A-2_FC2` | `B09A-2_FC2_SCH` | `B09A-2_FC2_PCB` |
| 33 | B09A_FC2 | 3 | `B09A-3_FC2` | `B09A-3_FC2_SCH` | `B09A-3_FC2_PCB` |
| 34 | B09A_FC2 | 4 | `B09A-4_FC2` | `B09A-4_FC2_SCH` | `B09A-4_FC2_PCB` |
| 35 | B09A_FC2 | 5 | `B09A-5_FC2` | `B09A-5_FC2_SCH` | `B09A-5_FC2_PCB` |
| 36 | B09A_FC2 | 6 | `B09A-6_FC2` | `B09A-6_FC2_SCH` | `B09A-6_FC2_PCB` |
| 37 | B09A_FC2 | 7 | `B09A-7_FC2` | `B09A-7_FC2_SCH` | `B09A-7_FC2_PCB` |
| 38 | B09A_FC2 | 8 | `B09A-8_FC2` | `B09A-8_FC2_SCH` | `B09A-8_FC2_PCB` |
| 39 | B09A_FC2 | 9 | `B09A-9_FC2` | `B09A-9_FC2_SCH` | `B09A-9_FC2_PCB` |
| 40 | B09A_FC2 | 10 | `B09A-10_FC2` | `B09A-10_FC2_SCH` | `B09A-10_FC2_PCB` |
| 41 | B09A_FC2 | 11 | `B09A-11_FC2` | `B09A-11_FC2_SCH` | `B09A-11_FC2_PCB` |
| 42 | B09A_FC2 | 12 | `B09A-12_FC2` | `B09A-12_FC2_SCH` | `B09A-12_FC2_PCB` |
| 43 | B10A_ARGMAX | 1 | `B10A-1_ARGMAX` | `B10A-1_ARGMAX_SCH` | `B10A-1_ARGMAX_PCB` |
| 44 | B10A_ARGMAX | 2 | `B10A-2_ARGMAX` | `B10A-2_ARGMAX_SCH` | `B10A-2_ARGMAX_PCB` |
| 45 | B10A_ARGMAX | 3 | `B10A-3_ARGMAX` | `B10A-3_ARGMAX_SCH` | `B10A-3_ARGMAX_PCB` |
| 46 | B10A_ARGMAX | 4 | `B10A-4_ARGMAX` | `B10A-4_ARGMAX_SCH` | `B10A-4_ARGMAX_PCB` |
| 47 | B11A_BUSFAB | 1 | `B11A-1_BUSFAB` | `B11A-1_BUSFAB_SCH` | `B11A-1_BUSFAB_PCB` |
| 48 | B11A_BUSFAB | 2 | `B11A-2_BUSFAB` | `B11A-2_BUSFAB_SCH` | `B11A-2_BUSFAB_PCB` |
| 49 | B12A_HOSTIO | 1 | `B12A-1_HOSTIO` | `B12A-1_HOSTIO_SCH` | `B12A-1_HOSTIO_PCB` |
| 50 | B12A_HOSTIO | 2 | `B12A-2_HOSTIO` | `B12A-2_HOSTIO_SCH` | `B12A-2_HOSTIO_PCB` |
| 51 | B12A_HOSTIO | 3 | `B12A-3_HOSTIO` | `B12A-3_HOSTIO_SCH` | `B12A-3_HOSTIO_PCB` |
| 52 | B13A_LUT | 1 | `B13A-1_LUT` | `B13A-1_LUT_SCH` | `B13A-1_LUT_PCB` |

## 五、装配前核对

- 每块板板框 **3937.008 × 3228.346 mil（100 × 82 mm）**，六层全信号（15/16/17/18）。
- 每块板 4 个 30p×2 连接器，J1/J2 在上、J3/J4 在下；同侧正反焊盘重合。
- 板名、原理图文档名、PCB 文档名三者必须一一对应，按上表 `N` 递增装配。
- 本轮命名后真实 DRC：**52/52 板 Clearance = 0**，仅剩未布线的 Connection Error（正常）。
