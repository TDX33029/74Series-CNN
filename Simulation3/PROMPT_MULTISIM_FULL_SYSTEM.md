# 任务提示词：用 Multisim 全系统仿真 74CNN 加速器（16 向量、逐层位精确）

> 把这份提示词整段贴给一个**全新对话**。它不依赖之前的任何会话上下文。

---

## 0. 你的身份与工作目录

你在 `D:\Document\tempPrj\74Series-CNN` 工作。这是一个用 74 系列逻辑芯片搭的 int8 卷积神经网络加速器（CNN），
共 **73 块 PCB**，每块 100×82mm、六层。你的任务是 **在 Multisim 里把整机跑起来**，
送入 16 组测试向量，验证输出与参考模型 **逐位精确**，且时序/状态机行为与真实硬件一致。

**先读这些文件**（按顺序）：

| 文件 | 作用 |
|---|---|
| `AGENTS.md` | 项目铁律。**最高优先级**，读完再动手 |
| `netlists/20261206-031426-B05-B10-latest/INDEX.md` | 73 块板的网表清单（器件数/网数/sha256） |
| `Simulation3/JOINT_SIM.md` | 已有的联合仿真方案与坑 |
| `Simulation3/BOARD_CONNECTIONS.md` | 板间连接关系 |
| `Simulation3/original_74CNN-BRD/CONNECTIONS.md` | 旧整机 64p 排针/背板槽映射 |
| `Simulation/final_sim_20261121/FINAL_SIM_REPORT.md` | 上一代仿真结论（16 向量全过） |
| `Simulation/eda_export/tb_port_map.json` | 顶层端口 ↔ 网表网名（**关键**） |
| `Simulation/rtl/model_ports.json` | 模型端口定义 |
| `Simulation/gen_vectors.py` | 参考模型 + 向量生成器（numpy） |

---

## 1. 网表资产（已经准备好，直接用）

目录 `netlists/20261206-031426-B05-B10-latest/`，**73 块板，Protel2 格式**：

```
B01A_SUPERVISOR_b1        B02A_TIMING_b1
B03A_MEMORY_b1 .. b8      B04R_CONV1-1 .. -11
B05A_POOL1_b1 .. b4       B06A_CONV2_b1 .. b10
B07A_POOL2_b1 .. b4       B08A_FC1_b1 .. b12
B09A_FC2_b1 .. b12        B10A_ARGMAX_b1 .. b4
B11A_BUSFAB_b1 .. b2      B12A_HOSTIO_b1 .. b3
B13A_LUT_REF_b1
```

**格式**：`PROTEL NETLIST 2.0`，`[ 器件段 ]` + `( 网名 脚 封装 类型 )` 网段。
每份都经官方桥 `eda.sch_ManufactureData.getNetlistFile("nl","Protel2")` 现场导出，
逐板校验「网段数 > 0」，`INDEX.json` 里有 sha256。

> ⚠️ **绝对不要用 `.easyeda/artifacts/*.enet`**。那是 `.enet` 格式，`nets` 字段是**空数组**，
> 只有器件没有连接，喂给任何仿真器都会得到"全部悬空"的假结果（2026-12-06 实测）。

### 系统规模

| 组 | 板数 | 说明 |
|---|---:|---|
| B01 | 1 | Supervisor：状态机主控（AT27C512R ROM ×2） |
| B02 | 1 | Timing：时钟/复位/时序发生器 |
| B03 | 8 | Memory：激活值 SRAM 阵列 |
| B04 | 11 | Conv1：第一层卷积（B04R 重建版） |
| B05 | 4 | Pool1：2×2 最大池化 |
| B06 | 10 | Conv2：第二层卷积 |
| B07 | 4 | Pool2：第二层池化 |
| B08 | 12 | FC1：全连接层 1 |
| B09 | 12 | FC2：全连接层 2 |
| B10 | 4 | Argmax：取最大值索引 |
| B11 | 2 | BusFabric：总线互连 |
| B12 | 3 | HostIO：对外主机接口 |
| B13 | 1 | LUT：查找表辅助 |

---

## 2. 硬件契约（模型必须严格照此实现，不许"优化"）

数据通路：`28×28 int8 图像 → Conv1(8@5×5,S=9) → Pool1(2×2) → Conv2(16@3×3,S=10) → Pool2(2×2) → FC1 → FC2 → Argmax`

量化契约（`Simulation/gen_vectors.py` 是**唯一权威**，先跑通它的自检）：

```
ACC = Σ a_k · int8(w_k)          # 有符号乘、有符号累加
Q   = clamp(ACC >> S, 0, 255)    # zero-point = 0，无 bias
      S = 9 (conv1) / 10 (conv2) / 9 (fc1)
FC2 = 原始有符号 int32 累加器     # 小端字节写进 SRAM
```

**先做这件事**：在 Multisim 之前，先跑

```bash
python Simulation/gen_vectors.py --check
```

它必须对向量 0..7 输出 bit-exact 一致。**这一步不过，后面全是白做** ——
说明你手里的权重 hex 与参考模型不是同一版。

---

## 3. 16 组向量：输入与期望输出

- 图像输入：`weights/x28s/vectors/img_<id>.hex`（28×28 = 784 字节，每行一个 hex 字节）
- 期望 logits：`weights/x28s/vectors/exp_<id>.hex`（10 类）
- 期望 argmax：由 logits 直接取最大值下标

向量 id 为 `0..15`（共 16 组）。逐组跑完，每组都要比对：

1. **FC2 的 10 个 int32 logits** —— 逐字节精确（这是"位精确"的硬判据）
2. **Argmax 输出** —— 4 位类别索引
3. **状态机握手** —— `IMAGE_DONE_N` / `MODEL_DONE_N` / `BUSY` / `DONE` / `RESULT_VALID` / `ERROR`

任何一组出现 logits 差 1 个 LSB，都算 FAIL，必须定位到具体层。

---

## 4. Multisim 建模策略（**必须分层，不要一张图塞 73 块板**）

### 4.1 顶层端口（照 `tb_port_map.json` 接）

```
输入（HostIO / B12）：
  H_A0..H_A15        16 位地址
  H_D0..H_D7          8 位数据
  H_MEM_SEL0..4       5 位存储体选择
  H_LOAD_nOE, H_LOAD_nWE
  START_RAW, RESET_RAW, LOAD_EN

输出（全局）：
  IMAGE_DONE_N, MODEL_DONE_N, BUSY, DONE, RESULT_VALID, ERROR
  + H_D0..H_D7 读回的 logits 字节
```

`tb_port_map.json` 里的 `"G::/B12_S10_TOP_IO/H_A0"` 这种键，`G::` 后面的就是**全局网名**，
在 Multisim 里用 **Global Connector / 全局标签**把这些网提到顶层。

### 4.2 分层方案（推荐）

| Multisim 层级 | 内容 | 做法 |
|---|---|---|
| `TOP` | 73 个 sheet symbol + 时钟/复位源 + 向量施加 | 只放层级块和顶层端口 |
| `B01_SUPERVISOR` … `B13_LUT` | 每块板 = 1 个 hierarchical sheet | 导入对应 `.enet` 的器件+网段 |
| `MODEL_REF` | 可选：numpy 参考模型的 behavior 源 | 用来交叉验证，不参与 DUT |

**关键**：板间不要画实体连线，全部用**全局网名**（对应 A5 的"网表/网络标签法"）。
连线关系已经在网表里了 —— 同名网自动连上。

### 4.3 元件模型

74 系列直接用 Multisim 自带的 `74LS`/`74HC` 库，**但要注意**：

- **必须选与实物同族的系列**：本项目大量用 `74HCT`/`74HC`/`CD74HC`。
  `74LS` 的输入阈值与 `74HC` 不同，混用会得到"逻辑对但时序错"的结果。
- SRAM（B03 的 `AS6C62256`/`62256` 类）：用 Multisim 的 `RAM` 或自定义 `Memory` 宏模型，
  地址/数据/`nOE`/`nWE`/`nCS` 时序照数据手册。
- ROM（B01 的 `AT27C512R`）：用 `ROM` 宏模型，内容从 `weights/` 下对应 hex 载入。
  若 Multisim 不支持 hex 直载，就写一个 `VHDL/Verilog` 或 `SPICE` 的 ROM 子电路。
- LED + 限流电阻 / 三极管驱动：可简化成理想指示器，但**不要删** —— 它们不影响逻辑。

### 4.4 时序（这是"完全仿真物理系统"的核心）

**不许用理想零延迟门**。必须让时序真实，否则状态机握手会假通过：

| 参数 | 取值 | 来源 |
|---|---|---|
| 时钟频率 | 按 B02 实际分频输出（见网表 `CLK` 树） | B02_TIMING 网表 |
| 门传播延迟 `tpd` | 74HC 典型 10~20 ns，按器件手册 | 器件 datasheet |
| SRAM 访问时间 | 70~100 ns | 62256 datasheet |
| ROM 访问时间 | 70 ns（AT27C512R-70） | datasheet |
| 建立/保持 | 按各触发器手册 | datasheet |

设置方法：Multisim → `Simulate → Analyses and Simulation → Transient`，
**最大时间步 ≤ 1 ns**，或按最小时钟周期的 1/100 取。跑一组向量可能要很久，
所以先用 `Interactive` 模式调试握手，再用 `Transient` 跑完整向量。

**关键时序检查点**（必须显式验证，不是"跑完没报错"）：

1. `RESET_RAW` 拉低后，所有触发器进入已知态，`ERROR` 保持高（无效）
2. `LOAD_EN` 有效时，`H_A`/`H_D` 能写进对应 `H_MEM_SEL` 的 SRAM
3. 图像 784 字节全部写完后，`IMAGE_DONE_N` 拉低
4. `START_RAW` 后 `BUSY` 拉高，`DONE` 保持低直到计算结束
5. 每层计算完成时，下一层的输入数据已稳定（**这是最容易出问题的地方**：
   如果 Pool1 没等 Conv1 全部写完就读，会读到半更新数据 —— 参考模型里没有这个 bug，
   硬件里必须有握手保护）
6. 计算结束 `MODEL_DONE_N` 拉低，`RESULT_VALID` 拉高，此时 `H_D` 可读出 logits
7. `ERROR` 全程保持无效

### 4.5 逐层验证（不要一上来就跑整机）

**必须按这个顺序，每步都要 PASS 才往下**：

```
Step 1  B02 单板：时钟/复位输出波形正确
Step 2  B01 单板：状态机能从 IDLE → LOAD → RUN → DONE 走完（用 stimulus 喂握手）
Step 3  B03 单板：写一个字节 → 读回来一致（SRAM 通路）
Step 4  Conv1 通路：B01+B02+B03+B04+B05，跑 1 个 28×28 图，检查 Pool1 输出
Step 5  加 Conv2：+B06+B07，检查 Pool2 输出
Step 6  加 FC：+B08+B09+B10，检查 logits
Step 7  全系统 16 向量
```

Step 4/5/6 的中间结果，用 `Simulation/gen_vectors.py` 里对应层的 numpy 计算做基准
（`model()` 函数已经分层算好了，把中间数组 dump 出来比对）。

---

## 5. 验收判据（缺一不可）

| # | 判据 | 方法 |
|---|---|---|
| V1 | 16/16 向量 FC2 logits **逐字节精确** | 与 `exp_<id>.hex` 比 |
| V2 | 16/16 向量 Argmax 正确 | 取 logits 最大值下标 |
| V3 | 握手信号时序正确 | 波形上逐周期核对第 4.4 节 7 个检查点 |
| V4 | 无 `ERROR` 有效 | 全程监视 |
| V5 | 无悬空关键网 | 网表里每个信号网 ≥ 2 个引脚 |
| V6 | 电源网正确 | `GND`/`+5V`/`+VLED` 不与信号网短接 |

**V1 是硬判据**。差一个 bit 就是 FAIL，不许写"基本一致"。

---

## 6. 已知的坑（先看，能省几天）

1. **`.enet` 的 nets 是空的** —— 必须用 `netlists/.../*.enet`（Protel2），不是 `.easyeda/artifacts/`。
2. **旧网表是连接器修改前的** —— 2026-12-05 大改过连接器网表（K76：整批建错，接缝网挂错面）。
   本目录的 73 份是 2026-12-06 重新导出的**最新**版本。别用 `Simulation3/B04..B10` 下的旧网表
   做"修改后"的验证。
3. **B05-4 曾有过异常导出** —— 旧的 `Simulation3/B05/B05A-4_POOL1.raw.net` 问题版；
   本次重新导出的 `B05A_POOL1_b4.enet` 是现场版本，用它。
4. **成因不明的 `$1Nxxxx` 自动网名** —— 网表里出现 `$1N` 前缀的网，是原理图里"有导线但无网名"。
   它们通常是 LED 驱动那一侧的无名网，仿真可当局部网处理，但要确认不是关键信号。
5. **不要相信"跑完没报错"** —— Multisim 对悬空输入默认给 `X`，一个 `X` 可能靠运气传播成正确输出。
   必须显式检查每个向量、每个中间层。
6. **电源网在仿真里要显式接** —— 网表里 `GND`/`+5V`/`+VLED` 是全局网名，
   Multisim 里要接 `GROUND` 和 `VCC` 源，否则所有器件都不工作，但也不报错。

---

## 7. 交付物

1. `Simulation4/`（新建）：Multisim 工程 `.ms14` + 分层 sheet
2. `Simulation4/RESULTS.md`：16 向量逐项结果表（logits 逐字节 diff / argmax / 握手检查点）
3. `Simulation4/vectors/`：实际施加的输入与读回的输出
4. `Simulation4/TIMING.md`：时序参数取值与来源
5. 若某向量 FAIL：定位到**具体板、具体网、具体器件脚**，写成 `Simulation4/FAIL_<id>.md`

---

## 8. 第一件事

```bash
cd D:\Document\tempPrj\74Series-CNN
python Simulation/gen_vectors.py --check          # 必须 bit-exact 通过
python -c "import json;d=json.load(open('netlists/20261206-031426-B05-B10-latest/INDEX.json'));print(len(d['boards']),'boards')"
```

两条都过之后，再开始搭 Multisim 工程。**不要跳过自检直接画图。**
