# Simulation4 — 72 板联合门级仿真

> 2026-12-06 重建的 72 板数字孪生。目标：16 个测试向量逐层位精确。
> 规则源：仓库根目录 `AGENTS.md`。

## 范围

| 项 | 值 |
|---|---|
| 仿真器 | ModelSim ASE 10.5b |
| 时序 | 零延迟功能仿真（用户 2026-12-06 授权的口径） |
| 板数 | **72**（`B13A_LUT_REF_b1` 已确认是孤立死板，排除在外，见 AGENTS.md K123） |
| 器件 | 5257（含 36 个 30p 板间连接器） |
| 网 | 7353 |
| 引脚 | 32111 |
| 接缝 | 47 道，全部网名一一对应 |

## 目录

```
Simulation4/
├── work/                       离线工具（不碰 EDA / 不碰 ModelSim）
│   ├── merge_72.py             72 板 Protel2 网表合并 → merged_72.json
│   ├── patch_b06_gap.py        补齐 B06 三块板丢失的 61 个器件（见 reports/B06_MISSING_DEVICES.md）
│   ├── build_parttype_fix.py   从 11-21 权威导出恢复 43 处错误型号 → parttype_fix.json
│   ├── gen_current_dut.py      生成扁平结构化 DUT（902 实例 / 3812 网）
│   ├── find_driver_conflicts.py 多驱动网扫描
│   ├── cmp_layers.py           逐层对金标准做字节比对
│   └── accept_model.py         离线验收闸门 G1~G6
├── rtl_eda/
│   ├── models_eda.v            24 个 74 系列/存储器/晶振行为模型
│   ├── cnn74_top_eda.v         生成的 72 板结构化顶层（勿手改）
│   └── tb_numeric_current.v    自检测试台（载荷/启动/读回/逐层 dump）
├── sim_smoke/                  单向量冒烟（向量 0）
├── sim_v1_8/                   向量 1-8 批次
├── sim_v9_16/                  向量 9-16 批次
└── reports/
    ├── PROGRESS_20261206.md    进度与实测数据
    ├── B06_MISSING_DEVICES.md  上游缺件报告（需要 EDA 侧跟进）
    └── accept_model_20261206.log  验收闸门原始输出
```

## 快速开始

### 1. 离线验收（秒级，不碰任何外部程序）

```bash
python Simulation4/work/accept_model.py
```

六道闸门全部 PASS 才允许往下走。判据见脚本头部注释。

### 2. 重新生成 DUT

```bash
cd Simulation4/work
python gen_current_dut.py          # 读 merged_72.json + parttype_fix.json
```

### 3. 编译

```bash
cd Simulation4/sim_smoke
vlib work
vlog -sv -work work ../rtl_eda/models_eda.v \
                    ../rtl_eda/cnn74_top_eda.v \
                    ../rtl_eda/tb_numeric_current.v
```

### 4. 仿真

**必须严格单实例**（AGENTS.md K131）：

```bash
cd Simulation4/sim_smoke
printf 'run -all\nquit -force\n' > run.tcl
vsim -c -voptargs="+acc" work.tb_numeric \
     +nvec=1 +vfirst=0 \
     +wbase=D:/Document/tempPrj/74Series-CNN/weights/x28s/ \
     -do run.tcl
```

`+nvec=N +vfirst=K` 选向量区间。权重目录用**绝对路径**，相对路径会因
cwd 不同而 `$readmemh` 失败、模型静默装载全零。

### 5. 逐层比对

```bash
python Simulation4/work/cmp_layers.py Simulation4/sim_smoke +vfirst=0 +nvec=1
```

金标准是 `Simulation/rtl/dump_*.hex`（2026-11-21 那批 16/16 PASS 的产物）。

## 已知上游缺陷（需要 EDA 侧修，非仿真可解）

**B06 Conv2 组 b8/b9/b10 缺 61 个器件**，含 C2 的 16 个 CD74HC283 加法器。
详见 `reports/B06_MISSING_DEVICES.md`。仿真侧已用权威模型补齐，
但 EDA 工程里的原理图/PCB 仍然是缺的。

## 关键约束（来自 AGENTS.md）

- **CPU < 30%**：只允许一个 vsim 进程（K131）。
- **零延迟仿真**：不建时序模型，只验功能。
- **B13 排除**：它是孤立板，不影响主数据通路（K123）。
- **型号必须用权威导出**：分割重建的导出有 43 处 74HC04/08/02 混淆（K88 类）。
- **接缝判据是焊盘坐标**，不是脚号（K121）。
