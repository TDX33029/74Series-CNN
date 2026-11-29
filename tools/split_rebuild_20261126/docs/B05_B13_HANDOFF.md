# B05~B13 拆板重建 —— 当前状态与已知缺口

> 生成时间：2026-11-29
> 本文件是**对话中断后可直接续做的交接点**。按顺序读即可恢复全部上下文。

---

## 一、已完成（离线，不碰 EDA）

### 1. 规则固化
- `AGENTS.md`（项目根）= **唯一规则源**，含 A~K 全部铁律 + 14 条踩坑记录。
- `tools/split_rebuild_20261126/docs/PCB_LAYOUT_RULES.md` = 布局实现细节。

### 2. 信息模型（9 组 30 块源板 → 全部建立）
```
python -I reconcile/build_group_model.py --all
```
产物 `.work/auth/<组>_model.json`，格式：
```json
{"group":..., "devices":[{uid,board,ref,dev,fp,npin,kind,layer}],
 "dev_pins":[{pin:net}], "nets":{net:[[devIdx,pin]]}, "boards":{...}}
```
| 组 | 源板 | 器件 | 网 | 跨板网 |
|---|---:|---:|---:|---:|
| B05A_POOL1 | 2 | 300 | 425 | 31 |
| B06A_CONV2 | 6 | 631 | 1075 | 118 |
| B07A_POOL2 | 2 | 300 | 425 | 31 |
| B08A_FC1 | 6 | 656 | 1154 | 120 |
| B09A_FC2 | 6 | 658 | 1152 | 133 |
| B10A_ARGMAX | 2 | 336 | 492 | 42 |
| B11A_BUSFAB | 2 | 185 | 271 | 15 |
| B12A_HOSTIO | 3 | 319 | 311 | 6 |
| B13A_LUT | 1 | 104 | 144 | 0 |

**数据来源**：`tools/<组>_batch/data/<板>_board.json`（PCB dump）。
PCB 网名与原理图网名同一套（实测：`CLK` / `/B05_S05_POOL1/NPOOL_SEL` 都一致），
所以 PCB dump 就是权威模型的等价来源，**完全离线、可并发**。

### 3. 拆分规划（9/9 通过）
```
python -I reconcile/plan_group_v2.py --all
```
产物 `.work/auth/<组>_plan.json`。

**算法（迭代了 5 版，最终方案）**：
1. `build_units` —— LED + 其驱动 Q/Rled/Rbase 为不可分单元
2. 按原板边界分组（原板 = 功能边界，跨原板网天然少）
3. 板内**递归 Fiedler 二分**：
   - 按共享网构图 → 归一化拉普拉斯 → Fiedler 向量
   - **切点选择：在「两半面积都不超容量」的候选里选接缝最小**（关键！）
   - 面积超容量、或相邻段接缝 >100 → 继续二分
4. 容量 IC_CAP = **7.10M mil²**（实测标定：B04 九板真实 IC 占地最高 7.39M）

**踩过的 5 个坑**（都在代码注释里）：
| 版本 | 问题 | 现象 |
|---|---|---|
| 贪心链式聚簇 | 48 单元碎成 23 簇 | 接缝 120~132 网 |
| 谱排序+线性 DP（只求块数少）| 8 件小尾板+27 件大板 | 接缝 120 网 |
| 谱排序+线性 DP（加均衡）| 9 件小尾板+98 件大板 | 接缝 132 网 |
| 线性 DP + 接缝入代价 | 仍 107~111 | 线性切法根本缺陷 |
| **递归二分 + 按面积对半选切点** | 107~111 | 切点横穿图中间 |
| **递归二分 + 最小割选切点** | **全部 ≤100** | ✅ 最终方案 |

**结果**：52 块新板，接缝全部 ≤100
| 组 | 板数 | 接缝 |
|---|---:|---|
| B05A_POOL1 | 4 | 51, 28, 30 |
| B06A_CONV2 | 10 | 50,54,96,38,53,25,47,31,38 |
| B07A_POOL2 | 4 | 51, 28, 30 |
| B08A_FC1 | 12 | 99,51,100,36,88,37,53,38,54,25,27 |
| B09A_FC2 | 12 | 50,54,98,35,55,34,62,49,60,41,53 |
| B10A_ARGMAX | 4 | 50, 39, 23 |
| B11A_BUSFAB | 2 | 12 |
| B12A_HOSTIO | 3 | 2, 2 |
| B13A_LUT | 1 | — |

### 4. build 清单
```
python -I reconcile/build_group_list.py --all
```
产物 `.work/auth/<组>_build.json`，结构对齐 B04_build.json：
`{group, n_boards, seams, max_seam, boards:[{board, n_devs, src_boards, front[], back[], ext_conns[], nets{}, power[], seam_up[], seam_dn[]}]}`

- `front` = IC + LED（用户铁律 C1）
- `back` = Q + R
- `ext_conns` = 源板的 64 脚连接器，**不继承**（那是模块对外接口，不是板间接缝）
- 每块新板要新建 4 个 30p×2 接缝连接器

**器件总数**（52 板）：
| 组 | 正面 | 背面 |
|---|---:|---:|
| B05 | 110 | 188 |
| B06 | 259 | 366 |
| B07 | 110 | 188 |
| B08 | 284 | 366 |
| B09 | 285 | 367 |
| B10 | 122 | 212 |
| B11 | 61 | 122 |
| B12 | 72 | 244 |
| B13 | 31 | 73 |

---

## 二、已知缺口（必须先解决才能渲染原理图）

### 缺口 1：3 种封装缺库器件 uuid —— **已解决**

| 封装 | 数量 | 采用的库器件 | uuid |
|---|---:|---|---|
| `DIP-16_L20.0-W6.4-P2.54-LS7.6-BL` | 12 | `SN74HC85N(LX)`（PDIP-16，同 16 脚/2.54 间距） | `ddb4a649a39447fda21d96173ea1ede7` |
| `KEY-TH_2P-L6.0-W6.0-P5.00` | 1 | `YTS1S0161BBT00`（**封装名完全一致**） | `ceeff013367b433e9c411b167b78f0d3` |
| `OSC-TH_4P-L12.7-W12.7-P7.62-BL-1` | 1 | `ACH-32.000MHZ-EK`（**封装名完全一致**） | `ce8f1b266c55454fa30723d2167b14f1` |

- 74HC85 的识别证据：B10 U6016 引脚 1=MAX11 / 2=LT1 / 3=EQ1 / 4=GT1 /
  5=GT2 / 6=EQ2 / 7=LT2 / 8=GND / 9=MAX8 / 16=+5V，与 74HC85 引脚定义完全一致。
- 按键与晶振只影响 B12 一块板（SW10001 2 脚 RESET_RAW/GND；X10001 4 脚）。
- 库一律 `0819f05c4eef4c71ace90d822a990e87`。

### 缺口 1b：(cname, fp) 精确映射 —— **已解决**

同一个封装对应多种芯片（16 脚有 138/238/283/85/157/161 六种，20 脚有
245/574/688/273/541 五种），**只按封装名映射会把芯片放错**（DRC 不报，
但功能全错）。已改为按 `cname|fp` 精确取，源数据是 B04 已验证的
`place_ident.json`（24 条，B04 九板 655 器件全通过）。

**B05~B13 的 PDIP-20_L25.9 全部是 574 类**（pin11=CLK/LOAD、pin1=GND/OE），
`models_all` 里那条 `CD74HC245E` 是构建误标（其坐标在 PCB dump 里找不到器件），
不影响实际映射。

### 缺口 2：`place_ident.json` 没有生成器

渲染器 `reconcile/render_final.py` 靠 `place_ident.json` 的 `"<cname>|<fp>" -> {uuid, lib}` 放器件。
B04 的这份是手工一次性产物（24 条），**没有生成脚本**。

**需要新建** `reconcile/build_place_ident.py`：
- 遍历 `<组>_build.json` 的所有器件，取 `(cname, fp)` 去重
- 对每个组合，用 `lib search` 查库器件 uuid（带缓存，避免重复查）
- 输出 `<组>_place_ident.json`
- 缺查到的组合要报出来，不能静默跳过

参考已有映射（B04 的 24 条 + 手动补的 4 条）作为种子缓存：
```
SN74HC157N|DIP-16_L20.4-W5.8-P2.54-LS7.6-BL -> a80aadb004be4f278364aeb18113dd94
CD74HC283E|DIP-16_L19.8-W6.5-P2.54-LS7.6-BL -> 4cdc32bf09174d6a8952e3dd3ad3794e
SN74HCT273N|PDIP-20_L25.4-W6.4-P2.54-LS7.6-BL -> a7fdb73aa829423b9f3a860a4c112caf
CD74HCT574EE4|PDIP-20_L25.9-W6.6-P2.54-LS7.9-BL -> 69b7b9f6fdb24dfa9b0381d0687934b6
CD74HC245E|PDIP-20_L25.9-W6.6-P2.54-LS7.9-BL -> ac4e743e6bb34287a201f1be6a6d3aa2
HLMP-S301|LED-TH_L5.0-W2.0-RD -> 63d066375075417d84316cf0ed4f9148
S8050|SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR -> 19cbdd966f174763acafb09641d60f4c
Res_0402|R0402 -> 91a2612de3e3479bbbf64adbcfa73f93
X6522WV-2x32H-C60D30-E80|HDR-TH_64P-P2.54-V-M-R2-C32-S2.54-2 -> 3e4ee5c25edc40398db21a166f54374a
```
库一律 `0819f05c4eef4c71ace90d822a990e87`。

### 缺口 3：30p×2 接缝连接器封装

用户架构要求每板 4 个 30p×2，B04 用的是
`HDR-SMD_60P-P2.54-V-M-R2-C30-S7.4`。B05~B13 需确认该封装在库中的 uuid。

---

## 三、下一步（按顺序）

1. **恢复 EDA 连接**（旧工程 70MB 常崩，用 `python -I tools/eda_recover.py --recover`）
2. **补缺口 1**：查 3 种封装的库 uuid
3. **写 `build_place_ident.py`**：批量建库映射，带缓存
4. **写离线闸门** `reconcile/gate_group.py`，仿 B04 的 gate.py 7 项：
   - C1 器件覆盖：52 板器件总和 = 9 组模型器件数 − 源板连接器
   - C2 零重复零遗漏
   - C3 所有网名合法
   - C4 所有跨板网 100% 被接缝覆盖 ← **当年"假 100%"的根因**
   - C5 接缝两端网集合一致 + 每侧 ≤100
   - C6 每板 4 个连接器
   - C7 坐标/尺寸无异常
5. **渲染原理图**：泛化 `render_final.py` 为 `render_group.py`（每板一个 sheet）
6. **在线验收**：泛化 `accept.py` 为 `accept_group.py`

---

## 四、环境备忘

- EDA 旧工程 `86c1d8c59be2462ebb49fab075a5c297`（74CNN-BRD）70MB，打开约 40 秒，
  **开了之后 `doc ls` / `board list` 经常返回空**，`sch connectivity` 会断连。
  这是本阶段最大的环境障碍。
- 新工程已建好（`split_projects.json`）：
  B04A_CONV1 / B05A_POOL1 / B06A_CONV2 / B07A_POOL2 / B08A_FC1 / B09A_FC2 /
  B10A_ARGMAX / B11A_BUSFAB / B12A_HOSTIO / B13A_LUT
- `easyeda` 每个命令都要 `MSYS_NO_PATHCONV=1`
- 所有 python 用 `python -I`
