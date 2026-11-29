# B11A_BUSFAB 合并原理图 —— 重绘说明书

> 由 `reconcile/merge_sch.py` 从 `.work/auth/B11A_BUSFAB_model.json` 生成。
> 数据源是**源板完整模型**（拆板前的原始网表），不是拆板后的 build.json。

## 一、规模

| 项 | 值 |
|---|---:|
| 器件总数 | 185 |
| 网络总数 | 271 |
| 网络引脚连接数 | 803 |
| 源板 | 2 块：B11-1_BUSFAB、B11-2_BUSFAB |
| 位号重复组 | 9 组，已消歧 9 个 |

器件类型分布：R 82、LED 42、Q 40、IC 19、CONN 2

## 二、交付文件

| 文件 | 用途 | sha256[:16] |
|---|---|---|
| `B11A_BUSFAB_FULL.net` | Protel2 网表，器件与连接的**唯一事实来源** | `8ab6c5fc68a6c7aa` |
| `B11A_BUSFAB_FULL_parts.csv` | 逐器件清单（新位号/原尾号/封装/引脚数/是否全连） | `851a4ecd7c0cc3cf` |
| `B11A_BUSFAB_refmap.csv` | 位号消歧映射（可人工复核） | `b6c48a26108c325d` |

## 三、位号消歧说明（重要）

源板的位号在模块内不唯一（不同源板各自从 1 开始编号），合并成一张原理图必须唯一。规则：

- 按源板顺序，**首次出现保持原名**，后续出现加 `_2`、`_3`…
- **只改位号，不改任何网络连接**；网表里已同步用新位号
- 全部映射见 `B11A_BUSFAB_refmap.csv`

被改名的位号（前 20 个）：

| 原位号 | 新位号 | 源板 |
|---|---|---|
| `LED_C1_MEM_REQ` | `LED_C1_MEM_REQ_2` | B11-2_BUSFAB |
| `LED_POOL2_BUSY` | `LED_POOL2_BUSY_2` | B11-2_BUSFAB |
| `LED_C2_BUSY_N` | `LED_C2_BUSY_N_2` | B11-2_BUSFAB |
| `LED_C1_BUSY_N` | `LED_C1_BUSY_N_2` | B11-2_BUSFAB |
| `LEDP1` | `LEDP1_2` | B11-2_BUSFAB |
| `Q11025` | `Q11025_2` | B11-2_BUSFAB |
| `R11049` | `R11049_2` | B11-2_BUSFAB |
| `R11050` | `R11050_2` | B11-2_BUSFAB |
| `RP1` | `RP1_2` | B11-2_BUSFAB |

## 四、自检结果

| 检查 | 计数 | 样例 |
|---|---:|---|
| 器件引脚未连网络 | 0 | `[]` |
| 单引脚网络(非电源) | 28 | `[('UNCONNECTED-(U12001-EO-PAD15)', ('U12001', '15')), ('UNCONNECTED-(U12001-GS-PAD14)', ('U12001', '14')), ('U` |
| 消歧后重号 | 0 | （已断言） |

电源网络成员数：+VLED=44、GND=140、+5V=34

## 五、重绘要求（给下一个模型）

1. **不要改动网表**。`B11A_BUSFAB_FULL.net` 是唯一事实来源；重绘只是视觉呈现。
2. 每个器件必须有：位号 = CSV 的 `ref`（**用新位号，不是 orig_ref**）、封装 = CSV 的 `footprint`、引脚数 = CSV 的 `npin`。
3. 按网络逐个连；同名即同网。电源网络 +5V/+VLED/GND 用电源符号，不要画线。
4. 重绘后必须逐引脚比对：**每个网络的成员集合必须与网表完全一致**。
5. `unconnected_pins > 0` 的器件表示有引脚悬空，这是源设计如此，不要臆造连接。
6. 验收：`python -I reconcile/accept_merged_sch.py --group B11A_BUSFAB`

## 六、封装使用统计（便于准备符号库）

| 封装 | 数量 |
|---|---:|
| `R0402` | 82 |
| `LED-TH_L5.0-W2.0-RD` | 42 |
| `SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR` | 40 |
| `DIP-16_L20.4-W5.8-P2.54-LS7.6-BL` | 8 |
| `DIP-16_L19.8-W6.5-P2.54-LS7.6-BL` | 4 |
| `HDR-TH_64P-P2.54-V-M-R2-C32-S2.54-2` | 2 |
| `PDIP-20_L26.2-W7.6-P2.54-LS7.9-BL` | 2 |
| `PDIP-14_L19.3-W6.4-P2.54-LS7.6-BL` | 2 |
| `DIP-14_L19.2-W6.6-P2.54-LS10.9-BL` | 2 |
| `PDIP-28_L37.0-W13.5-P2.54-LS15.6-BL` | 1 |

