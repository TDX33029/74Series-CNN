# 拆分后逻辑等价性证明（2026-11-28）

目标：证明「原 24 块板 → 48 块拆分板」这一改造**没有改变电路逻辑**，
因此拆分前已通过的整机功能仿真结论继续成立。

方法：不依赖肉眼看网表，用**重建 DUT 并与黄金 DUT 逐字节比对**做机器证明。

## 一、数据来源

| 项 | 路径 |
|---|---|
| 仿真用网表集 | `.work_20261128/sim_boards_93/`（71 块 = 23 块非拆分原板 + 48 块拆分板） |
| 拆分板权威网表 | `tools/split_rebuild_20261126/split_netlists/`（与上者 48 块**字节一致**） |
| 合并脚本 | `Simulation/eda_export/merge_boards.py` |
| DUT 生成脚本 | `Simulation/eda_export/gen_eda_dut.py` |
| 黄金 DUT | `Simulation/final_sim_20261121/rtl_eda/cnn74_top_eda.v` |
| 黄金实例映射 | `Simulation/final_sim_20261121/rtl_eda/instance_map_eda.csv` |
| 黄金 init | `Simulation/final_sim_20261121/rtl_eda/init/`（12 个 hex） |
| 沙箱 | `.work_20261128/sandbox_equiv/` |

## 二、去重（本次改造引入的唯一实质变更）

拆分时 7 个逻辑芯片被**同时复制到 A、B 两块板**，形成跨板重复位号。
因为 `merge_boards.py` 会折叠重复位号（保留首次出现），仿真层面本不可见，
但**实体上是两块 PCB 各焊一颗同功能芯片、并联在同一批全局网**，属真实电气缺陷。

处置：保留 A 板、删除 B 板侧（依据见 §四）。

| 芯片 | 型号 | 保留板 | 删除板 |
|---|---|---|---|
| U7084 | AT27C512R-70PU | B04-2C | B04-2D |
| U8097 | CD74HC283E | B06-1A_CONV2 | B06-1B_CONV2 |
| U8156 | SN74HC04N | B06-5A_CONV2 | B06-5B_CONV2 |
| U9129 | SN74HC08N | B08-5A_FC1 | B08-5B_FC1 |
| U9306 | SN74HC157N | B09-1A_FC2 | B09-1B_FC2 |
| U9335 | SN74HCT541N | B09-4A_FC2 | B09-4B_FC2 |
| U9313 | SN74HC157N | B09-5A_FC2 | B09-5B_FC2 |

改动范围：`split_netlists/<板>.txt`（删 part 块 + 网内引脚行 + 产生的空网）、
`plans/<板>/plan_input.json`（members / pin_nets）、`sim_boards_93/`（同步）、
工单 `deleteDuplicatedParts` 字段。备份在 `.work_20261128/dedup_backup_20261128/`。

去重后复验：48 块板**零跨板重复器件**（含 LED/Q/R 在内全部唯一）。

## 三、三条独立等价证据

### 证据 1：重建 DUT 与黄金 DUT 逐字节比对

```
python -I merge_boards.py   -> comps: 3195  dup_refs: 764(U件 0)  nets: 7494  pins: 30676  ghosts: 0
python -I gen_eda_dut.py    -> instances: 908  pulls/series: 90  nets: 3898
diff cnn74_top_eda.v 黄金
```

结果：**仅 2 行差异**（第 111、3989 行），且是同一个板内匿名网名前缀：

```
< wire B06_4A_CONV2___2N2673;      （新，拆分板名）
> wire B06_4_CONV2___2N2673;       （旧，原板名）
```

归一化板名后**完全一致**。差异来源：B06-4 拆成 B06-4A/B06-4B，板名进了 `$` 匿名网限定符。
`$` 网是板内局部网，改名不影响连通性。

关键规模指标全部相同：**实例 908、上拉/串阻 90、连线网 3898**。

### 证据 2：实例映射表完全等价

`instance_map_eda.csv` 比对（去掉板名列）：

- 位号集合：**完全相同**（969 条 vs 969 条）
- 型号/模型不同的条目：**0**
- 仅新增 / 仅黄金独有：**均为空**

### 证据 3：init 数据完全一致

DUT 引用 12 个 `init/*.hex`，逐个 `cmp`：

```
OK bus_map.hex  c1_rom1.hex  c1_rom2.hex  c2_rom1.hex  c2_rom2.hex
   fc_rom1.hex  fc_rom2.hex  lut_hi.hex   lut_lo.hex
   supervisor_hi.hex  supervisor_lo.hex  timing.hex
```

12/12 字节一致。

## 四、为什么是「删 B 板侧」

对 7 组逐一取证，判据是**该芯片的网络在本板上是否还有别的落点**：

1. **引脚映射两侧完全相同**（28/28、16/16、4/4、14/14、16/16、20/20、16/16）——
   纯属复制，不是两块板各用一半。
2. **两侧网络没有任何共同器件**（`双方共有=0`）——
   两块板的网络只在重复芯片的引脚处"碰头"，删任一侧合并结果等价。
3. **A 板是真实逻辑承载方**：
   - A 板有 15–28 个 U 件，且这些芯片与其它 U 件共网（如 U7084 连 U7071/U7074/U7083）
   - B 板多为 1–5 个 U 件，芯片信号只通到连接器 `J_B*`
4. **B 板侧删后不留悬空**：除两处 `UNCONNECTED-` 伪网外，
   所有受影响网络在本板仍有落点（连接器或其它器件）。
   典型如 B06-5B（纯 LED 指示板），删 U8156 后 `C2_SP_LAST` 仍由
   `J_B065B-43` + `R31085-2` 承载，LED 链路由 A 板驱动经背板送达。

## 五、结论

在**逻辑等价**这一层面，拆分改造已被机器证明为恒等变换：
重建的 DUT 与黄金 DUT 除一个板内匿名网名前缀外逐字节相同，
实例集合、器件型号、连线数量、ROM 初值全部一致。

因此拆分前的功能仿真结论（16 向量全层位精确、tb_cnn74 握手 PASS）在逻辑上继续成立；
本轮仍需**实跑一遍 16 向量**作为最终回归确认（见 `SIM_FINAL_20261128.md`）。

注意：本证明只覆盖**逻辑/网表**层面。物理层面的问题（板框、排针位置、
走线、芯片重合、连接器机械位置）不在本证明范围内。
