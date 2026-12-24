# W27C512 烧录清单（已校验）

> 生成/复核脚本：`tools/verify_w27c512_burn.py`（只读，重复可跑）。
> 所有条目由两份 2026-12-11 网表 + 16 向量仿真 DUT 的 INIT 交叉核对，并用生成器在临时沙箱重放验证过镜像字节。

## 0. 范围与结论

- 共 **54 片**：系统 12 板 **52 片**（B01 2 + B02 1 + B03 8 + B04R 10 + B06 10 + B08 10 + B09 10 + B11 1）+ 参考板 B13_LUT_REF **2 片**。
- 每片都有唯一「板 / 位号 → 镜像」对应；系统 52 片的映射与 16 向量仿真 `Simulation4/rtl_eda/cnn74_top_eda.v` 的 52 个 `.INIT(...)` 完全一致，仿真本身 16/16 PASS（v8 参考上游全零，按 UNVERIFIED 登记）。
- **只烧 canonical `.bin` 或 `.hex`**：两者逐字节一致（本脚本每次都会重验）。
- LUT 已按 V16 有符号契约 `p = a * int8(b)` 校验；`lut_hi.bin` 旧的无符号残留已在本轮修复（现在 `lut_hi.bin == lut_hi.hex == lut_hi_signed.*`）。

## 1. 镜像文件（12 个）

| 镜像名 | .bin | .hex | 大小 | MD5(bin) |
|---|---|---|---:|---|
| `supervisor_lo` | `Cache/CNN_74xx_System/model/microcode/supervisor_lo.bin` | `Cache/CNN_74xx_System/model/microcode/supervisor_lo.hex` | 65536 | `103f47c89d1de8932c1ae7c36e8eab91` |
| `supervisor_hi` | `Cache/CNN_74xx_System/model/microcode/supervisor_hi.bin` | `Cache/CNN_74xx_System/model/microcode/supervisor_hi.hex` | 65536 | `cd89c27b913bd74ca1e8f1ce8d84b943` |
| `timing` | `Simulation/rtl/init/timing.bin` | `Simulation/rtl/init/timing.hex` | 65536 | `e2d744f9f35222a655e124375fe5a71e` |
| `lut_lo` | `Cache/CNN_74xx_System/model/lut/lut_lo.bin` | `Cache/CNN_74xx_System/model/lut/lut_lo.hex` | 65536 | `89996c5a56bd9e3fa6b2e28ccf209357` |
| `lut_hi` | `Cache/CNN_74xx_System/model/lut/lut_hi.bin` | `Cache/CNN_74xx_System/model/lut/lut_hi.hex` | 65536 | `33765c78faf6370aae6cc3a780db35d3` |
| `c1_rom1` | `Cache/CNN_74xx_System/model/microcode/c1_rom1.bin` | `Cache/CNN_74xx_System/model/microcode/c1_rom1.hex` | 65536 | `0955eca288bc6cf1fcd4d2a58d165d43` |
| `c1_rom2` | `Cache/CNN_74xx_System/model/microcode/c1_rom2.bin` | `Cache/CNN_74xx_System/model/microcode/c1_rom2.hex` | 65536 | `0abca153364df304ebad36d8e4443905` |
| `c2_rom1` | `Cache/CNN_74xx_System/model/microcode/c2_rom1.bin` | `Cache/CNN_74xx_System/model/microcode/c2_rom1.hex` | 65536 | `0955eca288bc6cf1fcd4d2a58d165d43` |
| `c2_rom2` | `Cache/CNN_74xx_System/model/microcode/c2_rom2.bin` | `Cache/CNN_74xx_System/model/microcode/c2_rom2.hex` | 65536 | `0abca153364df304ebad36d8e4443905` |
| `fc_rom1` | `Cache/CNN_74xx_System/model/microcode/fc_rom1.bin` | `Cache/CNN_74xx_System/model/microcode/fc_rom1.hex` | 65536 | `668e8f5080a1288cc04ad26b1f8425d5` |
| `fc_rom2` | `Cache/CNN_74xx_System/model/microcode/fc_rom2.bin` | `Cache/CNN_74xx_System/model/microcode/fc_rom2.hex` | 65536 | `0abca153364df304ebad36d8e4443905` |
| `bus_map` | `Cache/CNN_74xx_System/model/busmap/bus_map.bin` | `Cache/CNN_74xx_System/model/busmap/bus_map.hex` | 65536 | `d5f5cc7ec4350c7ef314e75687b19d6d` |

格式：`.bin` 为 64K×8 raw（65536 字节）；`.hex` 为每行一个两位十六进制字节的纯文本（65536 行，非 Intel HEX）。`timing` 只有 `Simulation/rtl/init/` 一份，是 `gen_timing_rom.py` 按 S02 重建的（工程没有原始 U2001 镜像）。

## 2. 按板 / 位号烧录清单

### B01_SUPERVISOR

| 位号 | 功能 | 数据总线 | 烧录文件（.bin） | MD5(bin) |
|---|---|---|---|---|
| U1001 | S01 supervisor MC0..7 | MC0..MC7 | `Cache/CNN_74xx_System/model/microcode/supervisor_lo.bin` | `103f47c89d1de8932c1ae7c36e8eab91` |
| U1002 | S01 supervisor MC8..15 | MC8..MC15 | `Cache/CNN_74xx_System/model/microcode/supervisor_hi.bin` | `cd89c27b913bd74ca1e8f1ce8d84b943` |

### B02_TIMING

| 位号 | 功能 | 数据总线 | 烧录文件（.bin） | MD5(bin) |
|---|---|---|---|---|
| U2001 | S02 timing MC0..7 | MC0..MC7 | `Simulation/rtl/init/timing.bin` | `e2d744f9f35222a655e124375fe5a71e` |

### B03-2_MEMORY

| 位号 | 功能 | 数据总线 | 烧录文件（.bin） | MD5(bin) |
|---|---|---|---|---|
| U4014 | S04 LUT1_LO (CE=NCS_LUT1_LO) | MEM_D0..MEM_D7 | `Cache/CNN_74xx_System/model/lut/lut_lo.bin` | `89996c5a56bd9e3fa6b2e28ccf209357` |
| U4016 | S04 LUT2_LO (CE=NCS_LUT2_LO) | MEM_D0..MEM_D7 | `Cache/CNN_74xx_System/model/lut/lut_lo.bin` | `89996c5a56bd9e3fa6b2e28ccf209357` |
| U4017 | S04 LUT2_HI (CE=NCS_LUT2_HI) | MEM_D0..MEM_D7 | `Cache/CNN_74xx_System/model/lut/lut_hi.bin` | `33765c78faf6370aae6cc3a780db35d3` |
| U4018 | S04 LUT3_LO (CE=NCS_LUT3_LO) | MEM_D0..MEM_D7 | `Cache/CNN_74xx_System/model/lut/lut_lo.bin` | `89996c5a56bd9e3fa6b2e28ccf209357` |

### B03-3_MEMORY

| 位号 | 功能 | 数据总线 | 烧录文件（.bin） | MD5(bin) |
|---|---|---|---|---|
| U4012 | S04 LUT0_LO (CE=NCS_LUT0_LO) | MEM_D0..MEM_D7 | `Cache/CNN_74xx_System/model/lut/lut_lo.bin` | `89996c5a56bd9e3fa6b2e28ccf209357` |
| U4013 | S04 LUT0_HI (CE=NCS_LUT0_HI) | MEM_D0..MEM_D7 | `Cache/CNN_74xx_System/model/lut/lut_hi.bin` | `33765c78faf6370aae6cc3a780db35d3` |
| U4015 | S04 LUT1_HI (CE=NCS_LUT1_HI) | MEM_D0..MEM_D7 | `Cache/CNN_74xx_System/model/lut/lut_hi.bin` | `33765c78faf6370aae6cc3a780db35d3` |
| U4019 | S04 LUT3_HI (CE=NCS_LUT3_HI) | MEM_D0..MEM_D7 | `Cache/CNN_74xx_System/model/lut/lut_hi.bin` | `33765c78faf6370aae6cc3a780db35d3` |

### B04R_CONV1-4

| 位号 | 功能 | 数据总线 | 烧录文件（.bin） | MD5(bin) |
|---|---|---|---|---|
| U28 | C1 LUT P1 LO | C1_P1_0..C1_P1_7 | `Cache/CNN_74xx_System/model/lut/lut_lo.bin` | `89996c5a56bd9e3fa6b2e28ccf209357` |
| U29 | C1 LUT P2 LO | C1_P2_0..C1_P2_7 | `Cache/CNN_74xx_System/model/lut/lut_lo.bin` | `89996c5a56bd9e3fa6b2e28ccf209357` |
| U30 | C1 LUT P2 HI | C1_P2_8..C1_P2_15 | `Cache/CNN_74xx_System/model/lut/lut_hi.bin` | `33765c78faf6370aae6cc3a780db35d3` |
| U44 | C1 LUT P1 HI | C1_P1_8..C1_P1_15 | `Cache/CNN_74xx_System/model/lut/lut_hi.bin` | `33765c78faf6370aae6cc3a780db35d3` |

### B04R_CONV1-5

| 位号 | 功能 | 数据总线 | 烧录文件（.bin） | MD5(bin) |
|---|---|---|---|---|
| U17 | C1 LUT P3 LO | C1_P3_0..C1_P3_7 | `Cache/CNN_74xx_System/model/lut/lut_lo.bin` | `89996c5a56bd9e3fa6b2e28ccf209357` |
| U18 | C1 LUT P3 HI | C1_P3_8..C1_P3_15 | `Cache/CNN_74xx_System/model/lut/lut_hi.bin` | `33765c78faf6370aae6cc3a780db35d3` |
| U19 | C1 LUT P4 LO | C1_P4_0..C1_P4_7 | `Cache/CNN_74xx_System/model/lut/lut_lo.bin` | `89996c5a56bd9e3fa6b2e28ccf209357` |
| U6 | C1 LUT P4 HI | C1_P4_8..C1_P4_15 | `Cache/CNN_74xx_System/model/lut/lut_hi.bin` | `33765c78faf6370aae6cc3a780db35d3` |

### B04R_CONV1-9

| 位号 | 功能 | 数据总线 | 烧录文件（.bin） | MD5(bin) |
|---|---|---|---|---|
| U102 | C1 microcode ROM1 | C1_MC1_0..C1_MC1_7 | `Cache/CNN_74xx_System/model/microcode/c1_rom1.bin` | `0955eca288bc6cf1fcd4d2a58d165d43` |
| U103 | C1 microcode ROM2 | C1_MC2_0..C1_MC2_7 | `Cache/CNN_74xx_System/model/microcode/c1_rom2.bin` | `0abca153364df304ebad36d8e4443905` |

### B06A_CONV2_b1

| 位号 | 功能 | 数据总线 | 烧录文件（.bin） | MD5(bin) |
|---|---|---|---|---|
| U8082 | C2 LUT P3 LO | C2_P3_0..C2_P3_7 | `Cache/CNN_74xx_System/model/lut/lut_lo.bin` | `89996c5a56bd9e3fa6b2e28ccf209357` |
| U8083 | C2 LUT P3 HI | C2_P3_8..C2_P3_15 | `Cache/CNN_74xx_System/model/lut/lut_hi.bin` | `33765c78faf6370aae6cc3a780db35d3` |
| U8084 | C2 LUT P4 LO | C2_P4_0..C2_P4_7 | `Cache/CNN_74xx_System/model/lut/lut_lo.bin` | `89996c5a56bd9e3fa6b2e28ccf209357` |
| U8085 | C2 LUT P4 HI | C2_P4_8..C2_P4_15 | `Cache/CNN_74xx_System/model/lut/lut_hi.bin` | `33765c78faf6370aae6cc3a780db35d3` |

### B06A_CONV2_b3

| 位号 | 功能 | 数据总线 | 烧录文件（.bin） | MD5(bin) |
|---|---|---|---|---|
| U8078 | C2 LUT P1 LO | C2_P1_0..C2_P1_7 | `Cache/CNN_74xx_System/model/lut/lut_lo.bin` | `89996c5a56bd9e3fa6b2e28ccf209357` |
| U8079 | C2 LUT P1 HI | C2_P1_8..C2_P1_15 | `Cache/CNN_74xx_System/model/lut/lut_hi.bin` | `33765c78faf6370aae6cc3a780db35d3` |

### B06A_CONV2_b4

| 位号 | 功能 | 数据总线 | 烧录文件（.bin） | MD5(bin) |
|---|---|---|---|---|
| U8080 | C2 LUT P2 LO | C2_P2_0..C2_P2_7 | `Cache/CNN_74xx_System/model/lut/lut_lo.bin` | `89996c5a56bd9e3fa6b2e28ccf209357` |
| U8081 | C2 LUT P2 HI | C2_P2_8..C2_P2_15 | `Cache/CNN_74xx_System/model/lut/lut_hi.bin` | `33765c78faf6370aae6cc3a780db35d3` |

### B06A_CONV2_b7

| 位号 | 功能 | 数据总线 | 烧录文件（.bin） | MD5(bin) |
|---|---|---|---|---|
| U8132 | C2 microcode ROM1 | C2_MC1_0..C2_MC1_7 | `Cache/CNN_74xx_System/model/microcode/c2_rom1.bin` | `0955eca288bc6cf1fcd4d2a58d165d43` |
| U8133 | C2 microcode ROM2 | C2_MC2_0..C2_MC2_7 | `Cache/CNN_74xx_System/model/microcode/c2_rom2.bin` | `0abca153364df304ebad36d8e4443905` |

### B08A_FC1_b2

| 位号 | 功能 | 数据总线 | 烧录文件（.bin） | MD5(bin) |
|---|---|---|---|---|
| U9067 | FC LUT P3 LO | FC_P3_0..FC_P3_7 | `Cache/CNN_74xx_System/model/lut/lut_lo.bin` | `89996c5a56bd9e3fa6b2e28ccf209357` |
| U9068 | FC LUT P3 HI | FC_P3_8..FC_P3_15 | `Cache/CNN_74xx_System/model/lut/lut_hi.bin` | `33765c78faf6370aae6cc3a780db35d3` |
| U9069 | FC LUT P4 LO | FC_P4_0..FC_P4_7 | `Cache/CNN_74xx_System/model/lut/lut_lo.bin` | `89996c5a56bd9e3fa6b2e28ccf209357` |
| U9070 | FC LUT P4 HI | FC_P4_8..FC_P4_15 | `Cache/CNN_74xx_System/model/lut/lut_hi.bin` | `33765c78faf6370aae6cc3a780db35d3` |

### B08A_FC1_b3

| 位号 | 功能 | 数据总线 | 烧录文件（.bin） | MD5(bin) |
|---|---|---|---|---|
| U9063 | FC LUT P1 LO | FC_P1_0..FC_P1_7 | `Cache/CNN_74xx_System/model/lut/lut_lo.bin` | `89996c5a56bd9e3fa6b2e28ccf209357` |
| U9064 | FC LUT P1 HI | FC_P1_8..FC_P1_15 | `Cache/CNN_74xx_System/model/lut/lut_hi.bin` | `33765c78faf6370aae6cc3a780db35d3` |

### B08A_FC1_b4

| 位号 | 功能 | 数据总线 | 烧录文件（.bin） | MD5(bin) |
|---|---|---|---|---|
| U9065 | FC LUT P2 LO | FC_P2_0..FC_P2_7 | `Cache/CNN_74xx_System/model/lut/lut_lo.bin` | `89996c5a56bd9e3fa6b2e28ccf209357` |
| U9066 | FC LUT P2 HI | FC_P2_8..FC_P2_15 | `Cache/CNN_74xx_System/model/lut/lut_hi.bin` | `33765c78faf6370aae6cc3a780db35d3` |

### B08A_FC1_b8

| 位号 | 功能 | 数据总线 | 烧录文件（.bin） | MD5(bin) |
|---|---|---|---|---|
| U9118 | FC microcode ROM1 | FC_MC1_0..FC_MC1_7 | `Cache/CNN_74xx_System/model/microcode/fc_rom1.bin` | `668e8f5080a1288cc04ad26b1f8425d5` |
| U9119 | FC microcode ROM2 | FC_MC2_0..FC_MC2_7 | `Cache/CNN_74xx_System/model/microcode/fc_rom2.bin` | `0abca153364df304ebad36d8e4443905` |

### B09A_FC2_b1

| 位号 | 功能 | 数据总线 | 烧录文件（.bin） | MD5(bin) |
|---|---|---|---|---|
| U9267 | FC LUT P3 LO | FC_P3_0..FC_P3_7 | `Cache/CNN_74xx_System/model/lut/lut_lo.bin` | `89996c5a56bd9e3fa6b2e28ccf209357` |
| U9268 | FC LUT P3 HI | FC_P3_8..FC_P3_15 | `Cache/CNN_74xx_System/model/lut/lut_hi.bin` | `33765c78faf6370aae6cc3a780db35d3` |
| U9269 | FC LUT P4 LO | FC_P4_0..FC_P4_7 | `Cache/CNN_74xx_System/model/lut/lut_lo.bin` | `89996c5a56bd9e3fa6b2e28ccf209357` |
| U9270 | FC LUT P4 HI | FC_P4_8..FC_P4_15 | `Cache/CNN_74xx_System/model/lut/lut_hi.bin` | `33765c78faf6370aae6cc3a780db35d3` |

### B09A_FC2_b3

| 位号 | 功能 | 数据总线 | 烧录文件（.bin） | MD5(bin) |
|---|---|---|---|---|
| U9265 | FC LUT P2 LO | FC_P2_0..FC_P2_7 | `Cache/CNN_74xx_System/model/lut/lut_lo.bin` | `89996c5a56bd9e3fa6b2e28ccf209357` |
| U9266 | FC LUT P2 HI | FC_P2_8..FC_P2_15 | `Cache/CNN_74xx_System/model/lut/lut_hi.bin` | `33765c78faf6370aae6cc3a780db35d3` |

### B09A_FC2_b4

| 位号 | 功能 | 数据总线 | 烧录文件（.bin） | MD5(bin) |
|---|---|---|---|---|
| U9263 | FC LUT P1 LO | FC_P1_0..FC_P1_7 | `Cache/CNN_74xx_System/model/lut/lut_lo.bin` | `89996c5a56bd9e3fa6b2e28ccf209357` |
| U9264 | FC LUT P1 HI | FC_P1_8..FC_P1_15 | `Cache/CNN_74xx_System/model/lut/lut_hi.bin` | `33765c78faf6370aae6cc3a780db35d3` |

### B09A_FC2_b7

| 位号 | 功能 | 数据总线 | 烧录文件（.bin） | MD5(bin) |
|---|---|---|---|---|
| U9318 | FC microcode ROM1 | FC_MC1_0..FC_MC1_7 | `Cache/CNN_74xx_System/model/microcode/fc_rom1.bin` | `668e8f5080a1288cc04ad26b1f8425d5` |
| U9319 | FC microcode ROM2 | FC_MC2_0..FC_MC2_7 | `Cache/CNN_74xx_System/model/microcode/fc_rom2.bin` | `0abca153364df304ebad36d8e4443905` |

### B11-1_BUSFAB

| 位号 | 功能 | 数据总线 | 烧录文件（.bin） | MD5(bin) |
|---|---|---|---|---|
| U12005 | S11 bus map MAP_SEL0..4 | MAP_SEL0..MAP_SEL4 (D5..D7 悬空) | `Cache/CNN_74xx_System/model/busmap/bus_map.bin` | `d5f5cc7ec4350c7ef314e75687b19d6d` |

### B13_LUT_REF

| 位号 | 功能 | 数据总线 | 烧录文件（.bin） | MD5(bin) |
|---|---|---|---|---|
| U11001 | B13 ROM_L0..7 (LO) | ROM_L0..ROM_L7 | `Cache/CNN_74xx_System/model/lut/lut_lo.bin` | `89996c5a56bd9e3fa6b2e28ccf209357` |
| U11002 | B13 ROM_H0..7 (HI) | ROM_H0..ROM_H7 | `Cache/CNN_74xx_System/model/lut/lut_hi.bin` | `33765c78faf6370aae6cc3a780db35d3` |

## 3. 烧录前必读

1. **不要用 `*_unsigned.*`**（旧 V1 无符号），也不要手工从别处拷 `lut_hi.bin`。canonical 的 `lut_lo.*` / `lut_hi.*` 就是有符号生产版。
2. **成对烧**：每组 ROM 的 LO+HI、微码 ROM1+ROM2 必须一起烧。
3. **B03 的 8 片（U4012..U4019）是 S04 共享 LUT，当前为备用、未接入引擎（`FINAL_STATUS.md`）**，烧不烧不影响当前 4 引擎功能；要烧就按上表。
4. **B13_LUT_REF 是孤立参考板（死板）**：`AGENTS.md` K123 实测锁存器输入无驱动、输出无负载，不参与主数据通路；这两片仅作参考，可烧可不烧。
5. **U2001 的 timing 镜像是重建版**（`VERIFICATION_REPORT.md` 标注“重建，非提取”），工程里没有原始 U2001 镜像，只能烧这一份。
6. **W27C512 只能在编程器上离线烧录后再插板**：板上 /WE 与地址线复用，没有在线写通路。
7. `lut_hi.bin` / `lut_hi.hex` 原为旧无符号版的残留已在本轮清除：无符号参照只保留 `lut_lo_unsigned.hex` / `lut_hi_unsigned.hex`（旧 V1 参照，不用于生产烧录）。`gen_lut.py` 默认即有符号，`--unsigned` 只写 `*_unsigned.*`，不会再覆盖 canonical。

## 4. 本次校验的通过项

- 逐镜像：存在性 / 大小 / `.bin == .hex` / MD5。
- 生成器重放（临时沙箱）：LUT 有符号模式、引擎微码、监督器微码、总线映射、timing 全部与仓库镜像逐字节一致且自检 PASS。
- LUT 全部 65536 项按 `p = a * int8(b)` 复算通过，且与无符号表确实不同。
- 网表解析：final / fresh 两套 2026-12-11 网表的 54 片 ROM 位号集合一致；每片由数据总线/CE 网络唯一分类；两侧 BOM 的 54 片位号集合一致。
- 仿真 DUT：52 个 ROM 实例的 INIT 与网表分类一致，52 组 ROM 引脚连接逐脚一致；仿真 `init` 目录 12 个 hex 与 canonical 字节一致。
- 仿真结论：`Simulation5/work/accept_joint.py` → `PASS=15 UNVERIFIED=1 FAIL=0`；`sim16.log` → 16/16 `VECTOR n: PASS`、`NUMERIC RESULT: 16/16 ... 0 total errors`、`TB RESULT: PASS`、`VERDICT: CLEAN`。

