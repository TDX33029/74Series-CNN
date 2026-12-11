# 把一张图片喂进 72 块板，看 B10 输出的 4 位结果

## 30 秒版本

```bat
cd D:\Document\tempPrj\74Series-CNN
python Simulation5\host\run_image.py 我的手写数字.png --label 3
```

约 **30 秒**后输出：

```
vector 0: argmax_exp=0 argmax_sw=3 argmax_hw=3 (RESULT=0011) logits_match=n/a
VECTOR 0: PASS
```

`RESULT=0011` 就是 **B10 板 74HCT574 锁存器输出的 4 位二进制**，`0011` = 3。

---

## 环境要求（一次配好）

### ModelSim 2020.4

```bat
set MGLS_LICENSE_FILE=C:\Program Files\Modelsim\win64\LICENSE.TXT
set PATH=C:\Program Files\Modelsim\win64;%PATH%
```

**必须设 `MGLS_LICENSE_FILE`**，否则报 `Unable to checkout a license`。
这个变量在用户环境里已经有了，但 Git-Bash 会话可能不继承，所以显式设一遍。

### 编译一次库

```bat
cd Simulation5\projects\joint
vlib work2020
vlog -work work2020 -sv ^
  "D:\Document\tempPrj\74Series-CNN\Simulation4\rtl_eda\models_eda.v" ^
  "D:\Document\tempPrj\74Series-CNN\Simulation4\rtl_eda\cnn74_top_eda.v" ^
  "D:\Document\tempPrj\74Series-CNN\Simulation4\rtl_eda\tb_numeric_current.v"
```

改过 TB 之后要重新编译一次。

---

## 用法

### 1. 识别一张自己的图片

```bat
python Simulation5\host\run_image.py 数字.png --label 5
```

`--label` 是**正确答案**（可选，只用于显示）。

**极性默认就是「白底黑字」**，照片、扫描件、画图工具导出的图直接跑，不用加参数。
黑底白字的训练集风格样本才需要 `--no-invert`。

### 2. 只看转换结果，不跑仿真

```bat
python Simulation5\host\run_image.py 数字.png --no-run
```

会生成 `Simulation5\host\out\数字_28x28.png`：
左边原图，右边 28×28 网格，**每个格子填该像素灰度并印上 0-255 数值**。
极性、裁剪、缩放对不对，看这张图一眼就知道。

### 3. 重放已有向量

```bat
python Simulation5\host\run_image.py --vector 3
```

直接跑 `weights/x28s/vectors/img_3.hex`，用于回归测试。

### 4. 在 ModelSim GUI 里看波形

```bat
python Simulation5\host\run_image.py 数字.png --gui
```

打开 ModelSim 窗口，自动加好波形、跑完、停在判决窗口。
**默认不开 GUI**（`vsim -c` 纯命令行），所以平时看不到 ModelSim 是正常的。

### 4. 顺便渲染七层数据流图

```bat
python Simulation5\host\run_image.py 数字.png --label 3 --render
```

跑完后生成 `host/out/layers_new.png`（输入图 + C1/P1/C2/P2 特征图 + FC1 + logits + 判决）。

### 5. 只转格式，产出 hex 文件

```bat
python Simulation5\host\make_input.py 数字.png --out my.hex --meta my.txt --label 5
```

---

## 图像预处理做了什么

`make_input.py` 用的是 **MNIST 官方归一化流程**：

1. 转灰度
2. 找墨迹包围盒（>32 的像素）
3. 按长边缩放到 20 px（保持宽高比）
4. 贴到 28×28 黑色画布正中
5. 按质心微调居中

**为什么这么做**：这个网络是在 MNIST 上训练的，训练样本的墨迹都在 20×20 的框里、居中。
如果你的图直接缩放到 28×28，笔画会粗一倍，网络没见过这种输入，识别率会崩。

`--pad` 默认 4（= 28 − 2×4 = 20 px 墨迹框）。想调可以改。

**已经是 28×28 的图会原样使用**，不做任何裁剪缩放——避免二次处理破坏已经正确的数据。

---

## 输出怎么看

```
vector 0: argmax_exp=0 argmax_sw=3 argmax_hw=3 (RESULT=0011) logits_match=n/a
         ^^^^^^^^^^^^  ^^^^^^^^^^^  ^^^^^^^^^^^  ^^^^^^^^^^^^^  ^^^^^^^^^^^^^^
         软件参考       软件从回读     B10 硬件     4 位二进制      有无黄金参考
         的 argmax      logit 算的     端口输出     输出值
```

| 字段 | 含义 |
|---|---|
| `argmax_exp` | 有参考文件时的期望值；无参考时是 0（无意义） |
| `argmax_sw` | 从 FC2 存储器回读 10 个 logit，软件算的 argmax |
| **`argmax_hw`** | **B10 板 4 位端口的实际值** ← 这个才是硬件结果 |
| `RESULT=b3b2b1b0` | 同样的值，二进制形式 |
| `logits_match` | `yes` = 与黄金参考逐位相同；`n/a` = 新图无参考 |

**判据**：`argmax_hw == argmax_sw` 就说明硬件判决与数据一致。这是每次都会检查的。

---

## 实测结果

| 输入 | 期望 | `argmax_hw` | `RESULT3..0` | 二进制值 | 耗时 |
|---|---|---|---|---|---|
| MNIST 数字 0 | 0 | 0 | `0000` | 0 | 28 s |
| MNIST 数字 3 | 3 | 3 | `0011` | 3 | 28 s |
| MNIST 数字 7 | 7 | 7 | `0111` | 7 | 28 s |

> 2020.4 比 ASE 10.5b 快约 **11 倍**（28 s vs 320 s），因为它默认开 vopt 优化。
> 这个速度差只影响等待时间，不影响结果——两者输出的 logits 逐位相同。

---

## 关于"四位编码的十个数字"

**4 位二进制只能表示 0–15**，一次输出**一个**数字（这张图被判成几）。

- `RESULT=0011` → 这张图是 3
- 不是"同时输出十个数字"

真实 B10 板上就是 4 根线（`RESULT0..RESULT3`）接到 74HCT574 锁存器。
如果要在物理上看到十选一的灯，需要额外的 4→10 译码器（或者像我给 FPGA 写的那样直接用 10 位 one-hot）。

---

## 想用 GUI 看波形

```bat
cd Simulation5\projects\joint\run_v0
set MGLS_LICENSE_FILE=C:\Program Files\Modelsim\win64\LICENSE.TXT
"C:\Program Files\Modelsim\win64\vsim.exe" -gui -do "do gui.do"
```

`gui.do` 会编译 + `run -all`，但**不退出**，可以加波形：

```tcl
add wave -r /tb_numeric/dut/*
```

2020.4 的 GUI 正常（SE 完整版，有波形窗口）。

---

## 已知坑

| 现象 | 原因 | 处置 |
|---|---|---|
| `Unable to checkout a license` | 没设 `MGLS_LICENSE_FILE` | `set MGLS_LICENSE_FILE=C:\Program Files\Modelsim\win64\LICENSE.TXT` |
| 所有图都识别成 0 | `stage()` 把 `img_0.hex` 覆盖成原向量 | 已修（不再复制 img_0.hex） |
| `logits_match=NO` + 全是 X | 参考文件缺失但 TB 仍去比对 | 已修（无参考时输出 `n/a`） |
| `$readmemh` 静默失败、全 0 | 用了 `/d/...` POSIX 路径 | 必须传 `D:/...`（脚本已处理） |
| 笔画特别粗 | 图片直接缩放到 28×28 | 用默认归一化（20×20 墨迹框） |

---

## 文件

```
Simulation5/host/
├── make_input.py       图片 -> 28x28 hex（含 MNIST 归一化、极性检测）
├── render_input.py     28x28 灰度网格图（每个像素印数值）
├── run_image.py        跑一张图（headless 默认；--gui 开 ModelSim 窗口）
├── run_image.bat       run_image.py 的薄包装（不重复实现逻辑）
├── run_image.py        一键：转换 + 暂存 + 跑 72 板 + 报告  ← 主入口
├── run_image.bat       同上，bat 版（Windows 双击用，功能较少）
├── render_layers.py    七层数据流可视化
└── out/
    ├── demo_v0_input_to_decision.png    输入图 -> 4 位判决 的完整演示图
    └── layers_v0.png                    七层特征图
```
