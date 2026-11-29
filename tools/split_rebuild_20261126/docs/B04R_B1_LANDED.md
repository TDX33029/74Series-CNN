# B04R 首板落位验收（2026-11-29）

工程 `74CNN-BRD-1129`，组 `B04R_CONV1`，首板 `B04R_CONV1-1`（EDA Board1）
原理图页 `f453151adec1ecb0`，PCB `e24a9142b0f38e03`。

## 结果

- 板框：`[[0,0],[0,3228.346],[3937.008,3228.346],[3937.008,0]]`，即 100×82mm。
- 层数：`copperLayers=6`，六层全信号；`pcb dump` 无 `partial`（落板时已复核）。
- 器件：89 件 = 88 个电路器件 + J1；正面 34（17 IC + 16 LED + J1），背面 55。
- 全部 89 件 bbox 中心与计划偏差 **0 件 >2mil**。
- 同层本体重叠 **0**；跨层 bbox 重叠 **0**；背面同层最小间距 **13.83 mil**。
- J1：rot90，bbox x 5.00..210.00、y 0.90..3227.44；**pin1 y=64.2（下边缘）**，
  pin64 y=3164.2（上边缘）⇒ 电源端朝下。J1 焊盘 64 个，40 个有网，
  与 `B04R_connmap.json` board1 的 40 脚逐脚一致（含 pin1-10 电源、pin11-40 信号）。
- LED：16 颗，x 3604.9..3895.1，全部靠右短边；J1 在左短边。
- 背面 7 个无 LED 锚点的 R0402（R126/R127/R134/R135/R140/R141/R146）是
  电源/LEDPWR 电阻，不是 LED 驱动件，放右走廊顶部 y2900/3020；其余 48 个背件
  与 LED 同 y。

## 关键修复

- `pcb import-changes` 首次导入时 J1 先于网表标签存在，J1 焊盘 net 全空
  （但原理图原生网表 J1 64 脚 net 正常）。处置：删除 PCB 上的 J1 → 重新
  `import-changes`（89 件，`noChanges=false`）→ J1 40 个焊盘 net 全部正确；
  再 patch rot90 + `move_anchor_exact` 回到左短边。**以后连接器必须先保证
  原理图标签完成，再 import。**
- 首板 IC 装箱改为 skyline 左下装箱（x 320..3060），解决行装箱 U74 超底边 6.2mil。
- 背面无锚点 R 从 IC 区（x900）移到右走廊顶部，解决与 U65/U67 跨层 bbox 重叠。

## DRC

`easyeda pcb drc`：**0 Clearance Error**，447 Connection Error（未布线，正常）。
