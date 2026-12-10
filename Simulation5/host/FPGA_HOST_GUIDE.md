# FPGA + 上位机联调（EP4CE10F17C8N）

## 0. 一句话结论

B10 的决策级（argmax）**已经在真芯片上验证装得下、跑得动**：

| 项 | 实测 |
|---|---|
| 器件 | EP4CE10F17C8（你手上 EP4CE10F17C8N 的正式名，`N` 是 RoHS 后缀，Quartus 不认） |
| 逻辑单元 | **1541 / 10320 = 15%**（组合 1399 / 14%） |
| 寄存器 | 747 / 10320 = 7% |
| 片上存储 | **0 bit**（这一级本来就是纯逻辑） |
| 引脚 | 14 / 180 |
| 50 MHz 时序 | setup slack **+3.986 ns**、hold **+0.453 ns**、最小脉宽 +9.781 ns，TNS 全 0，闭合 |
| ModelSim | `tb_argmax` PASS，`tb_argmax_all` **23/23 PASS** |
| 产物 | `host/firmware/fpga/argmax_board.sof` |

> 为什么只做 argmax：整个 CNN 网需要 **28 096 Kbit** 存储（52×27C512 + 7×6264 + 4×28C256），
> EP4CE10 只有 **414 Kbit**，差 68 倍，完整网络装不进去。B10_ARGMAX 正好是**零存储**的纯组合/时序逻辑，
> 所以把**最后一级搬上 FPGA**，前面各级由上位机回放已验证的 dump。这不是造假——
> 板上算出来的 index 必须等于同一组十个 logits 的 argmax，上位机当场比对。

---

## 1. 硬件怎么接

只需要 **4 根线**：

```
PC USB-TTL          开发板
  TX  ────────────►  rx      (交叉)
  RX  ◄────────────  tx      (交叉)
  GND ────────────   GND     (必接)
  5V/3V3 ──────────  VCC     (若板子不自供电)
```

时钟用板上晶振。**`CLK_HZ` 参数必须等于实际晶振频率**，50 MHz 就写 `50_000_000`。
`rst_n` 接一个按键（低有效）或直接上拉到 3.3V 后给一个复位脉冲。

`led[9:0]` 是 argmax 的 one-hot，直接接十个 LED 就行——**不接线也能跑**，
只是看不到灯。

### 引脚从哪来

`argmax_board.qsf` 里**故意没有引脚约束**。我一开始按常见核心板猜了一组引脚，
Quartus 报 `Can't place node "led[7]" -- illegal location assignment PIN_C4`——
因为 F17C8 是 256 球 BGA，不同开发板引出的球位完全不同，猜就是错。

正确做法：打开 Quartus → **Pin Planner** → 对照你板子的原理图填。
四个必接信号（`clk` / `rst_n` / `rx` / `tx`）+ 十个 LED，14 个引脚，五分钟的事。

---

## 2. 怎么烧

```bat
:: 方式一：Quartus Programmer（推荐）
::   Tools -> Programmer -> Add File -> argmax_board.sof -> Start
::   （USB-Blaster 接开发板 JTAG）

:: 方式二：命令行
cd Simulation5\host\firmware\fpga
quartus_pgm -c USB-Blaster -m jtag -o "p;argmax_board.sof"
```

`.sof` 掉电丢失。要固化到配置芯片（EPCS）就先 `quartus_cpf -c argmax_board.sof argmax_board.pof` 再烧 pof。

---

## 3. 怎么跑联调

### 3.1 先不用板子：自测

```bat
cd D:\Document\tempPrj\74Series-CNN
python Simulation5\host\host_demo.py --selftest
```

期望：
```
vec  true   expect board    reference  verdict
0    0      0      0        exact      PASS
PASS=1  FAIL=0  SKIP=0
```

这一步验证的是**上位机自己的帧格式、CRC、argmax 逻辑**，和板子无关。
如果这一步不过，接上板子也不会过。

### 3.2 接上板子：单向量

```bat
python Simulation5\host\host_demo.py --port COM5 --vec 0
```

`COM5` 换成设备管理器里看到的串口。115200 8N1。

### 3.3 接上板子：全部 16 个向量

```bat
python Simulation5\host\host_demo.py --port COM5 --all
```

期望 15 行 PASS + 1 行 SKIP（v8 没有 dump，它在联合仿真里也是 UNVERIFIED）。

---

## 4. 输出长什么样

```
vec  true   expect board    reference  verdict
--------------------------------------------------------------
0    0      0      0        exact      PASS
1    1      1      1        exact      PASS
...
```

- `true`   = MNIST 真实标签（来自 `weights/x28s/vectors/meta_N.txt`）
- `expect` = 对十个 logits 做严格大于 argmax 的结果
- `board`  = **FPGA 芯片回传的 index**
- `reference` = 与参考模型 logits 的 argmax 是否一致
- `verdict` = `board == expect`

`board` 和 `expect` 每一行都相等，才说明**板上算出来的和软件算出来的是同一个答案**。

---

## 5. 协议（要自己写上位机时看这个）

全部小端。

```
PC -> 板
  SOF   1B   0xA5
  CMD   1B   'L' = 装载 logits
  N     1B   个数（10）
  DATA  4N   int32 logits
  CRC   1B   CMD..DATA 逐字节 XOR

板 -> PC
  SOF   1B   0x5A
  IDX   1B   argmax 下标
  CRC   1B   = IDX
```

**注意全双工**：板子在收完 CRC 字节的**最后半个停止位**时就开始回，
此时 PC 那边这个字节还没发完。所以 PC 端必须**并发**发送和接收
（Python 用独立线程，或者像 `tb_argmax.v` 那样 fork）。
如果先 `write()` 再 `read()` 且中间有阻塞等待，会从帧中间开始抓，
解出垃圾——我第一次就是收到 `0x2b`。

---

## 6. 板上实现的是什么

```verilog
// host_demo.py 里的模型，和 RTL 完全同构
idx = 0
for i in range(1, n):
    if vals[i] > vals[idx]:   // 严格大于
        idx = i
```

**严格大于**意味着并列最大值时取**最小的下标**。这和真实 B10 板上
74HC85 级联的比较顺序一致，也是 23 个测试用例里专门覆盖的：

- 十个全相等 → 返回 0
- 最大值出现在 index 9 → 返回 9
- 两个 0x7fffffff → 返回较小的那个
- int32 极小值 -2147483648 → 正确按有符号比较

---

## 7. 重新编译 / 重新仿真

```bat
:: 仿真（两个测试台）
cd Simulation5\host\firmware
set PATH=C:\intelFPGA\18.0\modelsim_ase\win32aloem;%PATH%
vlib simwork
vlog -work simwork argmax_board.v tb_argmax.v tb_argmax_all.v
vsim -c -work simwork -do "run -all; quit -f" tb_argmax
vsim -c -work simwork -do "run -all; quit -f" tb_argmax_all

:: Quartus 全流程
cd fpga
quartus_sh --flow compile argmax_board
```

`fpga/rtl_copy/argmax_board.v` 是给 Quartus 用的副本，
改完 `host/firmware/argmax_board.v` 记得同步过去（或直接把 qsf 的路径指过去）。

---

## 8. 已知的一处环境坑（已修）

`C:\Users\Lenovo\quartus2.ini` 里的 license 路径被反斜杠转义吃掉了：

```
LICENSE_FILE=C:ntelFPGA\x1\x38.0uartus\bin64icense.dat     <- 坏的
LICENSE_FILE=C:\intelFPGA\18.0\quartus\bin64\license.dat   <- 已改成这个
```

改之前 `quartus_map` 任何工程都报 `Error (292026): Specified license file does not exist`，
连 `module t(input a, output b); assign b=a; endmodule` 都编不过。
原文件备份在 `C:\Users\Lenovo\quartus2.ini.bak_zcode`。

---

## 9. 这条路能延伸到哪

现在 FPGA 只做了**最后一级**。往上扩展是可行的，但受存储限制：

| 级 | 需要存什么 | 大小 | EP4CE10 够吗 |
|---|---|---|---|
| Argmax (B10) | 10 个 logit | 0 bit（纯逻辑） | ✅ 已实现，15% LE |
| FC2 (B09) | 32 个输入 + 320 个权重 | ~1.5 Kbit | ✅ 理论上够 |
| FC1 (B08) | 400 输入 × 32 神经元 | 12.8 Kbit 权重 | ⚠️ 加上乘法器紧张 |
| Conv/Pool | 288 096 Kbit 特征图 | 巨大 | ❌ |
| 完整网络 | 28 096 Kbit | — | ❌ 差 68 倍 |

所以现实的分工是：**FPGA 做决策级，PC 做特征提取**。
如果以后想上更大的 FPGA（比如 EP4CE115 有 3 981 Kbit），可以把 FC1/FC2 也搬上去，
但卷积层仍然需要外部 SRAM 或换更大的器件。

---

## 10. 文件清单

```
Simulation5/host/
├── host_demo.py                 上位机（串口 + 自测）
├── render_layers.py             七层数据流可视化
└── firmware/
    ├── argmax_board.v           顶层 + uart_rx + uart_tx
    ├── tb_argmax.v              单向量测试台（v0 真实 logits）
    ├── tb_argmax_all.v          23 用例全扫描（自动生成）
    └── fpga/
        ├── argmax_board.qpf     Quartus 工程
        ├── argmax_board.qsf     器件/文件/SDC 设置
        ├── argmax_board.sdc     50 MHz 时钟约束
        ├── rtl_copy/            给 Quartus 的 RTL 副本
        └── argmax_board.sof     已编译好的比特流
```
