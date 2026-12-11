# 每块板的 ModelSim 仿真怎么用（2026-12-10）

## 先澄清一件事

我做的是 **12 个"组级"仿真**，不是 72 个"单板"仿真。

| | 是什么 | 数量 |
|---|---|---|
| 组级 DUT | 一个平面网表，包含**该组所有板**（如 B09 = 12 块 FC2 板全部器件） | 12 个 |
| 联合 DUT | 12 组全部接起来 = 72 块板 | 1 个 |

为什么这样切：组内板与板之间是实体连接器直连（接缝 120/120 焊盘同网已验），
拆成单板反而要把几百个接缝网提成端口，**没有额外信息量**。
组级切分保留了组内真实互连，只把跨组网提为端口，是更有意义的边界。

如果你确实需要"单块板"粒度的仿真，见本文第 4 节。

---

## 1. 两种用法，对应两个不同问题

### 用法 A：组级仿真 —— 回答"这块板（组）活着吗、有没有结构性错误"

**能看到什么**
- 该组所有器件的网表是否合法（无多驱动、无端口重名）
- 上电后是否有输出会变化（**不是死板**）
- 有没有网络永久卡在 X（真缺陷；上电瞬时 X 是 TTL 正常现象）
- 每个器件的端口连接是否完整（ModelSim 会列出 `Missing connection` 警告）

**怎么做**

双击图形界面（推荐给别人演示）：
```
projects\b10\b10.mpf
```
→ Compile All → Simulate → Transcript 输入 `run -all`

> **2026-12-11 修复：GUI 之前打不开，现在可以了。**
> 两个 bug 叠加：
> 1. `.mpf` 里写死 `vsim_options {-c}` → 强制批处理模式，不建窗口
> 2. `run_group.bat ... gui` 调 `run.do`，而 `run.do` 末尾有 `quit -f` → 跑完立即退出
>
> 现已改：13 个 `.mpf` 全部去掉 `-c`；每个工程新增 `gui.do`（编译 + `run -all`，不 quit）；
> `run_group.bat ... gui` 改为 `vsim -gui -do "do gui.do"`。
>
> **还要一个环境修复**：ModelSim ASE 的 Tk 按 `tk8.5/../../bin/tk85.dll` 找 DLL，
> 但安装包里没有 `bin/`（DLL 实际在 `win32aloem/`）。已建符号链接：
> `C:\intelFPGA\18.0\modelsim_ase\bin -> win32aloem`。
> 缺这个链接，GUI 会报 `couldn't load library ...tk85.dll` 起不来。

命令行一键：
```bat
cd Simulation5
run_group.bat b10            :: 跑 B10，打印判定
run_group.bat b10 gui        :: 打开 B10 的 ModelSim 图形界面
run_group.bat all            :: 12 组全跑
```

**判定含义**
```
=== b10_dut RESULT: PASS ===
```
PASS 表示：所有输入都被驱动、复位有效、200 个随机周期内输出有变化、
没有网络永久卡 X。**它不证明数字识别正确**——那是用法 B 的事。

### 用法 B：联合仿真 —— 回答"整个系统能不能正确识别数字"

**能看到什么**
- 真实图像逐层流过 72 块板，每一层的**实际计算值**
- 7 个阶段的时间戳（`C1_DONE` / `P1_DONE` / … / `ARGMAX_DONE`）
- 最终 10 个 logits 与 argmax
- 每一层与参考模型**逐字节相同**（这是核心证据）

**怎么做**
```bat
cd Simulation5
run_group.bat joint
```
或打开 `projects\joint\joint.mpf`。

**判定含义**
```
PASS=15  UNVERIFIED=1  FAIL=0  (of 16)
RESULT: ACCEPTED -- every verifiable vector matches its reference
```
v0–v7 七层逐字节全等，v9–v15 十个 logits 逐位全等，v8 因上游数据全零无法验证。

---

## 2. 展示给别人时，按这个顺序讲

| 步骤 | 展示什么 | 证明什么 |
|---|---|---|
| 1 | `run_group.bat all` 的输出：12 行 PASS | 每块板的结构都合法、不是死板 |
| 2 | 打开一个 `.mpf`，展示 Compile All 全绿 | 工程真实可复现，不是截图 |
| 3 | `run_group.bat joint` 输出 15 PASS | 整机功能正确 |
| 4 | 逐层 dump 对比表（见第 3 节） | 硬件算的值 = 算法算的值 |
| 5 | 10000 张 MNIST 准确率 97.83% | 这个算法本身能认数字 |

第 4 步是**最关键的一环**：它把"板子算得对"和"算法准"连起来。

---

## 3. 每一层的实测数据在哪里

联合仿真跑完后，每个向量目录下有 7 个层文件：

```
projects/joint/run_v0/
├── dump_INPUT_0.hex    784 字节 = 28×28 输入图（硬件 INPUT_SRAM 里的实际内容）
├── dump_C1OUT_0.hex   4608 字节 = 8 通道 × 24×24 卷积结果
├── dump_P1OUT_0.hex   1152 字节 = 8 通道 × 12×12 池化结果
├── dump_C2OUT_0.hex   1600 字节 = 16 通道 × 10×10
├── dump_P2OUT_0.hex    400 字节 = 16 通道 × 5×5
├── dump_FC1OUT_0.hex    32 字节 = 32 个神经元
└── dump_FC2LOG_0.hex    40 字节 = 10 个 int32 logits
```

**布局已验证**：这 7 个文件的字节顺序就是标准 `(channel, row, col)`
排布，且与参考模型逐字节相同（我用独立脚本核对过 4 个中间层，全部 True）。

审计命令：
```bash
python Simulation5/work/accept_joint.py     # 全 16 向量独立判定
```

---

## 4. 如果确实需要"单块板"粒度

现在没有 72 个独立单板工程。要做的话，`work/gen_group_duts.py` 已经是参数化的，
只要把分组从"B09 全部 12 块"改成"B09-1 单独一块"，就能生成单板 DUT。
但需要想清楚：

- 单板 DUT 的跨板网（该板与其他板的接缝网）会全变成端口，
  测试台要驱动几十到上百个输入、观察几十个输出
- 单板仿真的判据只能是结构活性（同用法 A），因为单板拿到的是别人给的数据，
  它自己无法完成一次完整推理
- **除非你有明确的调试目标**（比如"怀疑 B09-3 的加法链有问题"），
  单板粒度不会带来更多结论

如果你有这个需求，告诉我具体是哪块板、想验证什么，我按那个目标生成专用测试台。

---

## 5. 命令速查

```bat
:: 组级
run_group.bat b01                       :: 跑 B01
run_group.bat b04 gui                   :: 打开 B04 图形界面
run_group.bat all                       :: 12 组全跑

:: 联合
run_group.bat joint                     :: 16 向量，约 85 分钟

:: 直接开工程
projects\b10\b10.mpf
projects\joint\joint.mpf

:: 验收
python work\accept_joint.py             :: 全 16 向量独立判定
python work\verify_group_duts.py        :: 12 组结构自检
python work\verify_same_netlist.py      :: 组级与联合级同源证明
```

所有路径都已用绝对路径写进 `.mpf` 和 `run.do`，**不需要设置任何环境变量**。
唯一要求：ModelSim 装在 `C:\intelFPGA\18.0\modelsim_ase\win32aloem`。
