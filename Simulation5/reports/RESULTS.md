# Simulation5 结果登记（2026-12-07 定稿）

> 规则：只登记**实测**数据。测试台自报与独立工具复核分开列，不互相替代。
> 本文件由 `work/accept_joint.py` 的输出直接抄录，未做人工加工。

---

## 1. 组级仿真（12 个模块）

| 组 | 项目来源 | 实例 | 端口 | 结果 | 永久卡 X |
|---|---|---:|---:|---|---:|
| B01 | 74CNN-BRD | 26 | 73 | **PASS** | 0 |
| B02 | 74CNN-BRD | 11 | 60 | **PASS** | 0 |
| B03 | 74CNN-BRD | 56 | 249 | **PASS** | 0 |
| B04 | **74CNN-BRD-1129** | 161 | 94 | **PASS** | 0 |
| B05 | B05A_POOL1 | 46 | 104 | **PASS** | 0 |
| B06 | B06A_CONV2 | 161 | 94 | **PASS** | 0 |
| B07 | B07A_POOL2 | 46 | 104 | **PASS** | 0 |
| B08 | B08A_FC1 | 158 | 94 | **PASS** | 0 |
| B09 | B09A_FC2 | 158 | 95 | **PASS** | 0 |
| B10 | B10A_ARGMAX | 50 | 77 | **PASS** | 0 |
| B11 | 74CNN-BRD | 19 | 119 | **PASS** | 0 |
| B12 | 74CNN-BRD | 10 | 93 | **PASS** | 0 |

判据：T1 输入全驱动 / T2 复位 / T3 输出活性 / T4 X 普查 + 无永久卡 X。
原始日志 `work/sim_bXX.log`，汇总 `work/group_sim_results.txt`。

结构自检（独立于生成器）：`python work/verify_group_duts.py` → **12/12 PASS**。

---

## 2. 严格网表一致性（关键证据）

```
$ python work/verify_same_netlist.py
joint DUT instances : 902
12 groups (union)   : 902
in joint but not in any group : 0
in groups but not in joint    : 0
RESULT: PASS -- group and joint models instantiate the SAME 902 components
```

组级 DUT 与联合 DUT 的实例集合**完全相等**，证明两者用的是同一份
`Simulation4/work/merged_72.json`（= 2026-12-06 官方桥 Protel2 导出，
72 块板，B13 排除）。

---

## 3. 联合系统 16 向量（本机 ModelSim）

```
$ python work/accept_joint.py
vec  verdict      detail
---  -------      ------
0    PASS         7/7 layers byte-exact
1    PASS         7/7 layers byte-exact
2    PASS         7/7 layers byte-exact
3    PASS         7/7 layers byte-exact
4    PASS         7/7 layers byte-exact
5    PASS         7/7 layers byte-exact
6    PASS         7/7 layers byte-exact
7    PASS         7/7 layers byte-exact
8    UNVERIFIED   upstream reference all zero (img/exp_*/logit_8)
9    PASS         10/10 logits exact  argmax 8
10   PASS         10/10 logits exact  argmax 8
11   PASS         10/10 logits exact  argmax 8
12   PASS         10/10 logits exact  argmax 9
13   PASS         10/10 logits exact  argmax 8
14   PASS         10/10 logits exact  argmax 9
15   PASS         10/10 logits exact  argmax 8

PASS=15  UNVERIFIED=1  FAIL=0  (of 16)
RESULT: ACCEPTED -- every verifiable vector matches its reference
```

### 判据分层（为什么这样判）

| 向量范围 | 判据 | 依据 |
|---|---|---|
| v0–v7 | **7 层逐字节**（INPUT 784 / C1OUT 4608 / P1OUT 1152 / C2OUT 1600 / P2OUT 400 / FC1OUT 32 / FC2LOG 40） | `Simulation/rtl/dump_*_N.hex`（2026-11-21 金标准，当年 16/16 逐字节通过） |
| v8 | **UNVERIFIED** | 七个参考文件全为零，无可比内容 |
| v9–v15 | **10 个 FC2 logits 逐位 + argmax** | `weights/x28s/vectors/logit_N.hex`（numpy 参考模型，独立于 Verilog） |

### v8 的数据缺陷（如实登记）

`weights/x28s/vectors/` 下 `img_8` / `exp_c1_8` / `exp_p1_8` / `exp_c2_8` /
`exp_p2_8` / `exp_fc1_8` / `logit_8` **七个文件全部为 0**
（含 `Simulation/v1_verify_20261115/vectorset/` 的最早版本，说明是上游既有缺陷）。
两个零相等的 `argmax_exp=0 argmax_got=0` **不是通过**——这正是
`Simulation4/work/cmp_layers.py` 修掉的那类假 PASS（AGENTS.md K141b）。

---

## 4. CPU 占用（约束：全程 < 30%）

| 项 | 实测 |
|---|---|
| 逻辑核数 | 20 |
| `vsimk` 单进程 | 1 核满载 = **4.9% 全机** |
| 并发策略 | **严格串行**，任一时刻只有 1 个 `vsimk`（脚本内置 PID 文件互斥） |
| 峰值全机占用 | < 6% |

单向量耗时 4:20 – 7:42，16 向量累计约 85 分钟墙钟。

> 中途出现过两个批处理并发的情况（`vsimk` 计数 = 2），已定位为
> `vsim -c -do "vsim ..."` 启动子模拟器、`quit -f` 不杀子进程所致。
> 已改为把顶层单元直接写在 `vsim` 命令行、`-do` 只含 `run/quit`，
> 并加 PID 文件互斥。修复后 `vsimk` 恒为 1。

---

## 5. ModelSim 工程可用性

| 项 | 结果 |
|---|---|
| `.mpf` 数量 | 13（b01–b12 + joint） |
| `project compileall` | **13/13 OK，0 failed** |
| 每工程源文件 | 3（models_eda.v + DUT + 测试台） |

原始日志 `projects/<g>/compile_mpf.log`，汇总 `work/mpfs_verify.txt`。

---

## 6. 过程中发现并修掉的两个真实缺陷

### 6.1 MSYS 路径改写导致 `$readmemh` 静默全零

Git-Bash 的 `$ROOT` 是 `/d/Document/...`，直接拼进 `+wbase=` 后 ModelSim
打不开文件，`$readmemh` **不报错不中断**，payload 保持全零。
v1 首次跑出「7 层全部 00」就是这个原因，测试台还报
`argmax_exp=0 argmax_got=0`（两个零相等）。

修法：shell 内显式把 `/d/` 转成 `D:/`（`MSYS_NO_PATHCONV=1` **无效**，
因为变量值本身已是 POSIX 形式）。

### 6.2 `$readmemh` 无错误返回 → 加硬闸门

ModelSim 的 `$readmemh` 打不开文件时无任何提示。已给测试台加
`read_mem_or_die()`：先 `$fopen` 预检，失败 `$fatal` 中止。
12 处 payload 读取全部替换。现在"路径错"一定会炸，不会伪装成"数据全零"。

---

## 7. 尚未覆盖 / 限制（如实登记）

1. **LED / 三极管 / 连接器不建模**：不参与数字数据通路。
   因此"驱动件是否接对"无法由本仿真判定。
2. **组级测试台只证明结构活性，不证明功能正确**。
   功能判据是联合系统的 16 向量逐层/logits 比对。
3. **v8 无法验证**（上游数据全零）。
4. **B13_LUT_REF 未纳入**：它是孤立板，锁存器输入无驱动、输出无负载，
   不参与主数据通路（`NETLIST_DELIVERY_20261206.md` 第六节）。
