# 在 ModelSim 里看结果 —— 三种方式

> 2026-12-11 实测通过。仿真对象：72 块板网表（含 B06 修复），902 个器件。

---

## 方式一：双击看波形（最快，推荐给人演示）

```
双击  Simulation5\projects\joint\wave_demo.bat
```

**会发生什么**

1. 暂存权重和图片到 `.work_image\`
2. ModelSim GUI 打开
3. 自动跑完 72 块板（约 30 秒）
4. 波形窗口自动缩放到最后判决那 18 微秒

**你能看到什么**

```
=== B10 OUTPUT LINES (binary value = recognised digit) ===
RESULT3          ▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁
RESULT2          ▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁
RESULT1          ▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁
RESULT0          ▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁
=== same four bits as one number ===
RESULT[3:0]      0    0    0    0    0    0    0    0   3
=== handshake ===
RESULT_VALID / DONE / BUSY / ERROR
=== seven pipeline stages ===
C1_DONE → P1_DONE → C2_DONE → P2_DONE → FC1_DONE → FC2_DONE → ARGMAX_DONE
=== shared DATA bus (20 tri-state drivers) ===
DATA7..0         （能看到三态跳变，Z 显示为中间电平）
=== shared MEM_D bus (21 RAM/ROM drivers) ===
=== bus enables ===
MEM_nOE / MEM_nWE / LOAD_nOE / LOAD_nWE
=== clock / control ===
CLK (8 MHz) / START_RAW / RESET_RAW
```

**关键**：`RESULT[3:0]` 那个合并显示的十进制数字，就是识别结果。

---

## 方式二：指定自己的图片

```bat
cd Simulation5\projects\joint
wave_demo.bat  D:\我的数字.png  3
```

第二个参数是正确答案（可选，只用于显示对照）。

### 极性：默认「白底黑字」（2026-12-11 定）

**默认假设你的图是白纸黑字**——照片、扫描件、画图工具导出的都属这一类，
直接跑就行，**不用加任何参数**：

```bat
python Simulation5\host\run_image.py  D:\我的数字.png --label 2
```

输出里会有一行确认：

```
polarity: default, white paper / black ink -> INVERTED
```

| 你的图是什么样 | 用什么参数 |
|---|---|
| **白底黑字**（照片、扫描、画图工具） | **不用加**（默认） |
| 黑底白字（已经是训练集风格） | `--no-invert` |
| 不确定，让脚本自己看边框判断 | `--auto-invert` |

> **为什么极性这么要紧**：搞反时白背景会被当成"满屏墨迹"
> （784 个像素里 732 个非零），网络看到的是个白方块。
> 实测手写的「2」会被判成 **8**。这就是 2026-12-11 报告的那个问题。

---

## 看 28×28 到底喂进去了什么（带灰度值）

```bat
python Simulation5\host\render_input.py  D:\我的数字.png --compare --out out/input.png
```

生成一张 PNG：左边原图，右边 28×28 网格，**每个格子填该像素的灰度、并印上 0-255 的数值**。

- 格子越白 = 数值越大 = 墨迹越浓
- 一眼就能看出：极性对不对、裁剪有没有切掉笔画、缩放有没有糊掉

`run_image.py` **默认就会生成这张图**（`--no-preview` 可关闭），
输出在 `Simulation5\host\out\<图名>_28x28.png`。

也可以只渲染、不仿真：

```bat
python Simulation5\host\render_input.py --hex .work_image\vectors\img_0.hex --out out/input.png
```

手机拍的照片（白纸黑字）直接跑，不用加参数：

```bat
python Simulation5\host\run_image.py photo.jpg --label 8
```

---

## 方式三：不开 GUI，只看文字结果（最省事）

```bat
cd D:\Document\tempPrj\74Series-CNN
python Simulation5\host\run_image.py --vector 3
```

约 30 秒后输出：

```
vector 0: argmax_exp=0 argmax_sw=3 argmax_hw=3 (RESULT=0011) logits_match=n/a
VECTOR 0: PASS
=== NUMERIC RESULT: 1/1 vectors pass, 0 total errors ===
TB RESULT: PASS
```

`RESULT=0011` 就是 B10 板 74HCT574 输出的 4 位二进制，等于 3。

---

## 手工打开（想自己控制）

```bat
cd Simulation5\projects\joint\run_v0
set MGLS_LICENSE_FILE=C:\Program Files\Modelsim\win64\LICENSE.TXT
"C:\Program Files\Modelsim\win64\vsim.exe" -gui -do "do ../wave_demo.do"
```

> **工作目录必须是 `run_v0`**：ROM 镜像（`init\*.hex`）和权重都是相对 CWD 打开的。

打开后可以自己加信号：

```tcl
add wave -r /tb_numeric/dut/*
```

---

## 结果怎么看

### 4 位二进制 → 数字

```
RESULT3 RESULT2 RESULT1 RESULT0   =  数字
   0       0       0       0      =   0
   0       0       1       1      =   3
   0       1       1       1      =   7
   1       0       0       0      =   8
   1       0       0       1      =   9
```

### 转录窗口里该找什么

| 找这行 | 含义 |
|---|---|
| `vector 0: argmax_sw=3 argmax_hw=3 (RESULT=0011)` | 软件算的、硬件端口输出的，都是 3 |
| `VECTOR 0: PASS` | 该向量通过 |
| `TB RESULT: PASS` | 整轮通过 |
| `BUS MONITOR SUMMARY ... VERDICT: CLEAN` | 总线无竞争、无浮空、判决无 X |

---

## 为什么整个运行 0.752 秒，但只看最后几微秒

仿真跑的是**真实 8 MHz 时钟**。整机要 0.752 秒仿真时间才能算完一张图（七级流水线 + 存储器访问）。

`wave_demo.do` 最后会自动：

```tcl
wave zoom range 751.980us 751.998us
```

只看判决那 18 微秒。想看全程就输入：

```tcl
wave zoom full
```

---

## 关于"四位编码的十个数字"

**4 位二进制只能表示 0–15**，一次输出**一个**数字（这张图被判成几）。

- `RESULT=0011` → 这张图是 3
- 不是"同时输出十个数字"

真实 B10 板上就是 4 根线（`RESULT0..RESULT3`）接到 74HCT574 锁存器。
如果要在物理上看到十选一的灯，需要额外的 4→10 译码器。

---

## 已知无害警告（可以忽略）

跑起来会看到 5 个 warning，都是预期的：

| 警告 | 原因 | 要紧吗 |
|---|---|---|
| `Too many digits (8) in data on line 1 of conv1_bias.hex` ×4 | bias 文件每行 8 位十六进制，按 32 位读 | **不要紧**，数据正确 |
| `Failed to open logit_0.hex` | 向量 0 没有黄金参考（故意删的） | **不要紧**，会打印 `logits_match=n/a`，只查硬件判决 |

---

## 重新编译库（改了 RTL 或 TB 之后）

```bat
cd Simulation5\projects\joint
vlib work2020
vlog -work work2020 -sv "D:\...\Simulation4\rtl_eda\models_eda.v"
vlog -work work2020 -sv "D:\...\Simulation4\rtl_eda\cnn74_top_eda.v"
vlog -work work2020 -sv +define+BUS_MONITOR "D:\...\Simulation5\projects\joint\bus_monitor.v" "D:\...\Simulation4\rtl_eda\tb_numeric_current.v"
```

注意**三条 `vlog` 分开写**——ModelSim 的 do 文件对 `\` 续行支持不可靠。

> `+define+BUS_MONITOR` 决定是否编进总线监测器。
> **不定义也能正常跑**，只是转录窗口里没有 `BUS MONITOR SUMMARY` 那段。

---

## 环境

| 项 | 值 |
|---|---|
| ModelSim | SE-64 2020.4（`C:\Program Files\Modelsim\win64`） |
| License | `MGLS_LICENSE_FILE=C:\Program Files\Modelsim\win64\LICENSE.TXT` |
| 编译库 | `Simulation5\projects\joint\work2020` |
| 运行目录 | `Simulation5\projects\joint\run_v0`（`init\` 在这里） |
| 图片暂存 | `<repo>\.work_image\vectors\img_0.hex` |
| 仿真规模 | 72 块板 / 902 器件 / 3812 网 |
| 仿真耗时 | 约 30 秒（2020.4）；ASE 10.5b 慢约 11 倍 |

---

## 文件

```
Simulation5/projects/joint/
├── wave_demo.bat        双击入口（暂存权重 + 开 GUI）
├── wave_demo.do         波形脚本（add wave + run + zoom）
├── bus_monitor.v        总线竞争/浮空监测器（+define+BUS_MONITOR 启用）
├── run_v0/              运行目录（init/ 在此，modelsim.ini 指向 work2020）
└── work2020/            编译库

Simulation5/host/
├── make_input.py        图片 -> 28x28 hex（含极性自动检测）
├── render_input.py      28x28 灰度网格图（每个像素印数值）
├── run_image.py         批量/命令行跑图（无波形，只出结果）
└── HOW_TO_RUN_IMAGE.md  图片转换的完整说明
```
