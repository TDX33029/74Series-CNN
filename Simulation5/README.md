# Simulation5 —— 严格网表 ModelSim 仿真（2026-12-07）

本目录是**独立的、可直接用 ModelSim 打开**的仿真工程集合，与 Simulation4 并存，
数据全部来自 2026-12-06 官方桥导出的 **Protel2 严格网表**。

---

## 1. 你要求的三件事，对应到目录

| 要求 | 落地位置 |
|---|---|
| 各模块的 ModelSim 仿真 | `projects/b01 … b12/`（每个都是独立 `.mpf` 工程） |
| 整个联合系统的仿真 | `projects/joint/joint.mpf`（72 板，B13 排除） |
| 能用 ModelSim 打开 | 13 个 `.mpf` 全部实测 `project compileall` → **0 失败** |

---

## 2. 数据来源（严格网表，逐组对应你的指定）

全部来自 `netlists/20261206-031426-B05-B10-latest/`（`netlists/LATEST.txt` 指向它），
格式 **Protel2**，由官方桥 `getNetlistFile("nl","Protel2")` 导出，
每块板带 sha256 + 来源 schematic/page UUID（见 `INDEX.json`）。

| 组 | 板数 | 来源工程 | 说明 |
|---|---:|---|---|
| B01 Supervisor | 1 | `74CNN-BRD` | |
| B02 Timing | 1 | `74CNN-BRD` | |
| B03 Memory | 8 | `74CNN-BRD` | |
| **B04R Conv1** | **11** | **`74CNN-BRD-1129`** | 更新过的版本，符合你的指定 |
| B05 Pool1 | 4 | `B05A_POOL1`（独立工程） | |
| B06 Conv2 | 10 | `B06A_CONV2`（独立工程） | |
| B07 Pool2 | 4 | `B07A_POOL2`（独立工程） | |
| B08 FC1 | 12 | `B08A_FC1`（独立工程） | |
| B09 FC2 | 12 | `B09A_FC2`（独立工程） | |
| B10 Argmax | 4 | `B10A_ARGMAX`（独立工程） | |
| B11 BusFab | 2 | `74CNN-BRD` | |
| B12 HostIO | 3 | `74CNN-BRD` | |
| B13 LUT | 1 | — | **不参与**（孤立板，见 NETLIST_DELIVERY 第六节） |

工程 UUID 取自 `tools/split_rebuild_20261126/.work/auth/split_projects.json`：

```
B04R_CONV1  = f915e75a7ef6476a9362d994bfcd2727
B05A_POOL1  = 2a6c04d9a5634c1a9af943051daac1b3
B06A_CONV2  = e454e80a3103434389e53635d4a89db0
B07A_POOL2  = 78a055e2e4a14292a593ca57aec5a066
B08A_FC1    = 197637d5cdfa4d5cbfd230d61ead03b7
B09A_FC2    = dd45b3642e5d47e3ac763f4cfff3b711
B10A_ARGMAX = 5e8116b7091c4a7cbbeb685238d0ff3b
```

---

## 3. 怎么用（两种方式）

### 3.1 ModelSim 图形界面（推荐）

1. 打开 `projects/bXX/bXX.mpf`（或 `projects/joint/joint.mpf`）
2. **Compile All**
3. **Simulate → Simulate Without Optimization**（或直接双击 `sim0`）
4. Transcript 里输入 `run -all`

### 3.2 命令行（一次跑完）

```bat
cd Simulation5\projects\b10
C:\intelFPGA\18.0\modelsim_ase\win32aloem\vsim.exe -c -do run.do
```

`run.do` 已随每个工程生成，内容是 `vlib / vlog / vsim / run -all`。

### 3.3 联合系统 16 向量

```bat
cd Simulation5\projects\joint\run_v0
vsim.exe -c -do run.do          :: run.do 里带 +nvec/+vfirst
```

`+nvec=1 +vfirst=<N>` 控制跑哪个向量；`+wbase=` 必须指向
`weights/x28s/` 的**绝对路径**（末尾带斜杠）。

---

## 4. 判据（这是"模拟数据输入→检查数字结果"的实现）

### 4.1 单组（12 个模块级测试台，自动生成）

| 编号 | 判据 | 意义 |
|---|---|---|
| T1 | 所有 input 端口都被驱动 | 避免"输入悬空导致的假通过" |
| T2 | 有复位脚的组会脉冲复位 | 让寄存器进入确定态 |
| T3 | 200 个随机周期后至少一个输出变化 | **证伪"死板"**：输出永不变化不算 PASS |
| T4 | X 普查 + 各输出不永久卡 X | 上电 X 是 TTL 正常现象；**永久**卡 X 才是缺陷 |

实测结果：**12/12 组 T3 通过，残余 stuck-X 全部为 0**。

> 为什么不用"输出必须无 X"当判据：74 系列寄存器上电状态未知，
> 裸板没有完整复位序列时 X 必然存在。真正的功能正确性由联合系统
> 的 16 向量仿真判定。

### 4.2 联合系统（功能判据）

| 判据 | 工具 | 覆盖 |
|---|---|---|
| 7 层逐字节 | `Simulation4/work/cmp_layers.py` | v0–v7（有金标准） |
| FC2 logits 10 个数逐位 | `Simulation4/work/cmp_logits.py` | v9–v15 |
| 阶段时间戳逐 ns | `Simulation4/work/cmp_timing.py` | v0–v7 |
| 数据体检 | `Simulation4/work/check_vectors.py` | 全部，v8 报全零缺陷 |

---

## 5. 目录说明

```
Simulation5/
├── rtl/                        # 生成的 DUT（不要手改，改生成器）
│   ├── models_eda.v            # 器件模型（26 个 74 系列 + 存储器）
│   ├── b01_dut.v … b12_dut.v   # 12 个组级平面 DUT
│   └── init/                   # 存储器初值 hex（12 个）
├── tb/                         # 12 个自动生成的测试台
├── projects/                   # 13 个 ModelSim 工程（每个含 work/ + run.do）
│   ├── b01/ … b12/
│   └── joint/
├── work/                       # 生成器 + 报告原料
│   ├── gen_group_duts.py       # 按组切片（只选择器件，不重连）
│   ├── gen_testbenches.py      # 按端口自动生成测试台
│   ├── gen_mpf.py              # 生成 .mpf
│   ├── verify_group_duts.py    # 结构自检（12/12 PASS）
│   ├── verify_all_mpf.sh       # 13 工程编译验证
│   └── run_all_groups.sh       # 12 组串行仿真
└── reports/                    # 结论报告
```

---

## 6. 关键设计决定（为什么不重写网表）

**只选择器件，不重建连接。** `gen_group_duts.py` 读
`Simulation4/work/merged_72.json`（就是那份严格网表合并结果），
按组挑出 `comps`/`pins`，其余拓扑原样输出。因此：

- 不存在"手工重画引入错误"的风险；
- 每个组 DUT 的器件集合与 `INDEX.json` 的 `components` 逐块对得上；
- 联合 DUT 与组 DUT 用的是**同一份**网表数据，不会出现两套不一致。

**边界网提为端口**：与组外共享的 net 变成模块端口，方向按"组内是否有
输出脚驱动它"自动判定（B12 因此从 63 个 inout 修正为 83 input + 8 inout），
否则纯组合板的输入会悬空、所有输出塌成 X。

---

## 7. 已验证的事实

| 项 | 结果 |
|---|---|
| 12 组 DUT 结构自检（器件/端口/重名） | **12/12 PASS** |
| 12 组 DUT ModelSim 编译 | **12/12 OK** |
| 13 个 `.mpf` 工程 `project compileall` | **13/13 OK，0 failed** |
| 12 组模块仿真 | **12/12 PASS，stuck-X 全 0** |
| 联合系统向量 0 | 见 `reports/RESULTS.md` |

---

## 8. 已知限制（必须如实登记）

1. **ModelSim ASE 10.5b 不支持 `-g2012`**。联合测试台用了
   `fork...join_any`（SystemVerilog），必须用 `-sv` 编译。
   组级 DUT 是纯 Verilog-2001，不需要。
2. **联合测试台模块名是 `tb_numeric`，不是文件名 `tb_numeric_current`**。
   `.mpf` 里已按 `tb_numeric` 配置。
3. **`init/` 目录必须与运行目录同级**。DUT 里写的是相对路径
   `.INIT("init/xxx.hex")`，缺了不会报错，只会静默全零（AGENTS.md K141c）。
4. **LED / 三极管 / 连接器不建模**：它们不参与数字数据通路。
   这会让"驱动件是否接对"无法由仿真判定，但功能正确性不受影响。
5. **组级测试台是结构性/活性验证，不是功能验证**。真正的功能判据是
   联合系统的 16 向量逐层比对。
