# 74CNN-BRD 拆板系统 · 第三方审查仿真说明

> 日期：2026-12-03  
> 范围：`Simulation3` 的 73 板网表联合仿真；B05～B10 的 30p 连接器/叠板物理审计；7 块连接器返工验收口径；B06 缺板问题另见独立文档  
> 方式：**只读审查**。不改 EDA、不改网表、不布线、不铺铜。  
> 本文件是审查入口，不替第三方下结论。

---

## 0. 一句话结论

**现在把模块内板子按顺序插起来、再插到底板，不能保证工作。**

- **逻辑仿真**：当前 73 板网表模型 16/16 向量 PASS、0 Errors。但这只是**网表级**结果。
- **物理叠板**：40 道接缝的主通道 40/40 可插；备用通道只有 28/40 可插，12 道插不上，其中 4 道带真实信号（直接涉及 54 个实网落点）。
- **B10 另有 9 个组内网**只走到 64p 排针，没有 30p 组内通路。
- **B06 实物组还缺 111 个器件 / 28 个 IC**（源板 B06-5_CONV2 未拆入 B06A 十板）；仿真模型已用 B06 源模型补上，所以仿真 PASS 不代表 B06A 实物完整。**B06 不在 7 块连接器返工范围内；缺板问题详见 `B06_MISSING_BOARD_ISSUE_20261203.md`。**
- **7 块返工方案已通过最新审阅，但尚未执行**。返工完成并重导网表、重跑仿真、重跑物理审计后，才能谈“模块内连通可用”。

一句话：**仿真过了，不等于板子插起来就能跑；现在离“能跑”还差返工、B06 补板、布线/DRC、背板和电源验证。**

---

## 1. 审查必须先分清的三层

| 层 | 做什么 | 能证明什么 | 不能证明什么 |
|---|---|---|---|
| A. 网表级功能仿真 | 73 板网表合并成扁平 RTL，跑 16 向量 | 逻辑功能、网表连接关系 | 实物板能不能插、铜有没有布通、电源/背板 |
| B. 物理叠板审计 | 连接器焊盘坐标、边沿、脚号、网名 | 焊盘重合、脚号/网名映射、边沿是否可插 | 逻辑功能、走线是否布通、DRC |
| C. 系统级 | 64p 背板、电源、DRC、实物装配 | 整机能不能工作 | 目前尚未完成 |

**“4800/4800”属于 B 层，“16/16”属于 A 层。不能用其中一个去证明另一个。**

---

## 2. 当前状态（审查基线）

### 2.1 逻辑仿真：PASS，但仅限当前网表

| 项 | 当前结果 | 证据 |
|---|---|---|
| 模型 | `current_full_compat_patch2.json` | 见 §8 哈希 |
| 板数 | 73 | 模型 meta |
| 16 向量 | **16/16 PASS，0 Errors** | 三份日志 |
| 修复路径一致性 | `patch1` 与 `patch2` 的 `comps/pins/nets` 逐项相等 | 本地复核 |
| 仿真模型 B06 | 已用 B06-1～B06-7 源模型替换 B06A 十板，**包含 B06-5 的 111 器件** | `make_b06_full_model.py` |
| 物理 B06 | **仍缺 B06-5 的 111 器件 / 28 IC** | `CURRENT_NETLIST_JOINT_SIM_STATUS.txt` |

> **关键区别**：仿真里的 B06 是完整的源模型；实物 B06A 十板不是。不要把仿真的 B06 PASS 当成 B06A 实物 PASS。

B06-5_CONV2 缺的 111 器件里有 28 个 IC，明确的有 `U8001 SN74HC161N`、`U8002 SN74HC688N`、18 个 `CD74HC283E`。这不是“少几个电阻”，而是 B06 运算链本身没上板。

**模型命名说明**：`patch1` 与 `patch2` 的 `comps/pins/nets` 逐项相等，功能等价；`patch1` 是 `CURRENT_NETLIST_JOINT_SIM_STATUS.txt` 里登记的正式名，`patch2` 是 16 向量日志和当前 DUT 实际生成时用的输入（patch2 时间 07:35:55，DUT 时间 07:36:00）。本说明统一用 `patch2` 作为复跑入口，因为它和现有日志同名；用 `patch1` 复跑应得到同一结果。若两者结果不一致，先查 DUT 是从哪个模型生成的，不要先怀疑仿真器。

### 2.2 物理叠板：主通道 OK，备用通道 FAIL

`SEAM_FIT_PHYSICAL_20261203.json` 的汇总：

```
seams=40, groups=80
main_pad_60=40, main_net_60=40
alt_pad_60=40,  alt_net_60=40
mirror_groups=12, translate_groups=68
cross_pin_groups=0
```

这组数字说明：**80 组 × 60 焊盘 = 4800 个物理焊盘对**，按“同层平移 / 异层绕上板连接器 bbox Y 中心镜像”的变换后，全部能对齐，且同网、同脚号、零跨脚。

`SEAM_EDGE_AUDIT_20261203.json` 的汇总：

```
seams=40
main_valid=40
alt_valid=28
alt_invalid=12
alt_invalid_with_real_nets=4
```

**这组数字才回答“能不能插”**：主通道 40/40；备用通道 28/40；12 道备用边插不上，其中 4 道带真实信号。

### 2.3 12 道插不上的备用边（逐道）

判定规则：上板 `J4` 必须在下边，下板 `J2` 必须在上边；否则就是顶对顶 / 底对底，物理插不上。

| # | 上板 → 下板 | 上板 J4 边 | 下板 J2 边 | J4 实网 | J2 实网 | 是否带真实信号 |
|---:|---|---|---|---:|---:|---|
| 1 | B05A-1_POOL1 → B05A-2_POOL1 | top | top | 1 | 1 | **是：RESET_N** |
| 2 | B05A-3_POOL1 → B05A-4_POOL1 | bottom | bottom | 0 | 0 | 否 |
| 3 | B06A-1_CONV2 → B06A-2_CONV2 | top | top | 0 | 0 | 否 |
| 4 | B06A-9_CONV2 → B06A-10_CONV2 | bottom | bottom | 0 | 0 | 否 |
| 5 | B07A-1_POOL2 → B07A-2_POOL2 | top | top | 1 | 1 | **是：RESET_N** |
| 6 | B07A-3_POOL2 → B07A-4_POOL2 | bottom | bottom | 0 | 0 | 否 |
| 7 | B08A-1_FC1 → B08A-2_FC1 | top | top | 49 | 49 | **是：FC1 链内 49 网** |
| 8 | B08A-11_FC1 → B08A-12_FC1 | bottom | bottom | 0 | 0 | 否 |
| 9 | B09A-1_FC2 → B09A-2_FC2 | top | top | 0 | 0 | 否 |
| 10 | B09A-11_FC2 → B09A-12_FC2 | bottom | bottom | 3 | 3 | **是：FC2_ACC9 / FC2_BUSY_N / RESET_N** |
| 11 | B10A-1_ARGMAX → B10A-2_ARGMAX | top | top | 0 | 0 | 否（B10 另有 9 网问题，见 §2.4） |
| 12 | B10A-3_ARGMAX → B10A-4_ARGMAX | bottom | bottom | 0 | 0 | 否 |

**4 道带真实信号的备用边，直接涉及 54 个实网落点：1 + 1 + 49 + 3 = 54。**

### 2.4 B10 的 9 个网：只有 64p，没有 30p 组内通路

B10 组内 9 个网：

```
RESET_N
ARGMAX_DONE
ARGMAX_BUSY_N
SCORE_RD
SCORE_ADDR3 / SCORE_ADDR4 / SCORE_ADDR5
RESULT_IN2 / RESULT_IN3
```

现状：这 9 个信号在 `B10A-1 → B10A-2` 段存在，但到 `B10A-2 → B10A-3` 断了；它们的另一端只出现在 `B10A-3` 的 64p `J20901` 上。**模块内部 B10A-2 与 B10A-3 之间没有 30p 通路。**

这会**被联合仿真掩盖**：合并模型按全局网名合并，`G::RESULT_IN2` 会把 B10A-1 的器件脚和 B10A-3 的排针脚并成一个网，仿真显示连通，实物是两段独立铜。

B10 9 网的脚位：

| 网 | B10A-2 `J3` | B10A-3 `J1` | B10A-3 64p `J20901` |
|---|---:|---:|---:|
| `RESET_N` | 50 | 50 | 39 |
| `ARGMAX_DONE` | 51 | 51 | 26 |
| `ARGMAX_BUSY_N` | 52 | 52 | 25 |
| `SCORE_RD` | 53 | 53 | 57 |
| `SCORE_ADDR3` | 54 | 54 | 47 |
| `SCORE_ADDR4` | 55 | 55 | 48 |
| `SCORE_ADDR5` | 56 | 56 | 49 |
| `RESULT_IN2` | 57 | 57 | 42 |
| `RESULT_IN3` | 58 | 58 | 43 |

B10A-1 侧：`J4.50 = RESULT_IN2`、`J4.51 = RESULT_IN3`；B10A-2 侧：`J2.50 → J3.57`、`J2.51 → J3.58`。

B10A-2 的 9 根 = `J1 → J3` 7 根（`RESET_N`、`ARGMAX_DONE`、`ARGMAX_BUSY_N`、`SCORE_RD`、`SCORE_ADDR3/4/5`）+ `J2 → J3` 2 根（`RESULT_IN2/3`）。

B10A-3 的 9 根 = `J1.50~58` → 64p `J20901` 的 39/26/25/57/47/48/49/42/43，一一对应。

### 2.5 为什么 4800/4800 仍会“插不上”

- `SEAM_FIT_PHYSICAL` 做的是**“假设两块板正对，把上板焊盘做平移/镜像后能否对齐下板”**。它证明的是**电气映射**。
- `SEAM_EDGE_AUDIT` 做的是**“这两个连接器是否真的在上板下边 / 下板上边”**。它证明的是**物理可插性**。
- 端板的第二个连接器可能在上边或下边；如果它和对面同边，焊盘映射再完美也插不上。
- 所以：**4800/4800 = 映射正确；28/40 = 现在只有 28 道备用边真的能插。**

### 2.6 装配方向：不能翻面、不能反插

同一块板上，`J1` 与 `J2` 的 60 个焊盘物理重合，但**只有 10 个电源脚同网**；其余 50 脚是不同信号。

因此：

- “面对面 / 背对背都能咬合”只说明**机械能碰上**；
- **电气上只有一种朝向正确**；
- 装板必须按 `BOARD_ASSEMBLY_ORDER.md` 的顺序和本审计的层别配对，**不能把板翻面后当等价**。

> 规则源里有一处过时句子：`PCB_LAYOUT_RULES.md` 规则 2 第 118 行写“上一层板下边 L2 ↔ 下一层板上边 L1”。这与同文件第 88～90 行的精确常量表（中间板 `J3=L1`、`J4=L2`）以及实测 40/40 主通道矛盾。**以第 88～90 行常量表 + `SEAM_FIT_PHYSICAL` 实测为准**；第 118 行不要照做。

---

## 3. 逻辑仿真怎么做

### 3.1 输入文件

| 文件 | 用途 |
|---|---|
| `Simulation3/current_full_compat_patch2.json` | 本说明采用的复跑模型（73 板，B06 完整源模型，B05A-4 修复） |
| `Simulation3/current_full_compat_patch1.json` | 与 patch2 的 comps/pins/nets 完全相同；`CURRENT_NETLIST_JOINT_SIM_STATUS.txt` 登记的正式名 |
| `Simulation3/merged_joint_current.json` | 73 板合并中间模型（B06A 十板版本）；不是最终仿真模型 |
| `Simulation3/sim_current/rtl_eda/cnn74_top_eda.v` | 扁平结构 DUT |
| `Simulation3/sim_current/rtl_eda/models_eda.v` | 74 系列 / 存储器 / 晶振模型 |
| `Simulation3/sim_current/rtl_eda/tb_numeric_current.v` | 16 向量测试台，模块 `tb_numeric` |
| `weights/x28s/` | 权重与 112 个 `img_*.hex` / `logit_*.hex` 向量 |
| `Simulation3/current_netlist_manifest.csv` | 逐板网表清单（板名、文件、器件数、SHA256） |

### 3.2 重新生成模型 / DUT（仅在重导网表后）

链路上游：

```
export_netlists.py          # 从 EDA 逐板导出 .net
merge_joint_current.py      # 73 板合并（B04～B12 新板 + B01～B03/B13 旧板）
make_b06_full_model.py      # 用 B06-1～B06-7 源模型替换 B06A 十板（含 B06-5 111 器件）
make_full_compat.py         # 生成唯一位号 + parttype 修正的 compat 模型
```

生成 DUT：

```powershell
$env:CNN74_MERGED = "D:\Document\tempPrj\74Series-CNN\Simulation3\current_full_compat_patch2.json"
python "D:\Document\tempPrj\74Series-CNN\Simulation3\sim_current\gen_current_dut.py"
```

输出：

```
Simulation3/sim_current/rtl_eda/cnn74_top_eda.v
Simulation3/sim_current/rtl_eda/instance_map_eda.csv
```

> `cnn74_top_eda.v` 文件头可能仍写 `current_compat_model.json`，那是生成器旧注释；实际以 `CNN74_MERGED` 环境变量指向的 patch2 为准。审查时请用哈希确认，不要只看注释。

### 3.3 编译与运行（ModelSim 10.5b）

本机 ModelSim：

```
C:\intelFPGA\18.0\modelsim_ase\win32aloem\vsim.exe
```

测试台内部 `nvec` 上限是 **8**，所以 16 向量必须分三段跑：

| 段 | `+vfirst` | `+nvec` | 覆盖 |
|---|---:|---:|---|
| 1 | 0 | 8 | 0～7 |
| 2 | 8 | 4 | 8～11 |
| 3 | 12 | 4 | 12～15 |

手工命令：

```powershell
$MS = "C:\intelFPGA\18.0\modelsim_ase\win32aloem"
cd "D:\Document\tempPrj\74Series-CNN\Simulation3\sim_current\rtl_eda"

& "$MS\vlib.exe" work_audit
& "$MS\vmap.exe" work_audit work_audit
& "$MS\vlog.exe" -sv -work work_audit models_eda.v cnn74_top_eda.v tb_numeric_current.v

& "$MS\vsim.exe" -c -work work_audit tb_numeric -do "run -all; quit" `
  "+vfirst=0" "+nvec=8" `
  "+wbase=D:/Document/tempPrj/74Series-CNN/weights/x28s/"
```

后两段把 `+vfirst` / `+nvec` 改为 `8/4`、`12/4`。

也可以直接运行本目录的：

```
Simulation3/verification_20261201/run_16vec_sim.ps1
```

该脚本已做过 `-CompileOnly` 验证（`Errors: 0, Warnings: 2`，`COMPILE ONLY: PASS`），会分三段跑并检查每段 `TB RESULT: PASS`、`Errors: 0` 和每个 `VECTOR n: PASS`。

### 3.4 期望结果（精确）

16 个向量应逐项满足：

| 向量 | 期望 argmax | 向量 | 期望 argmax |
|---:|---:|---:|---:|
| 0 | 0 | 8 | 0 |
| 1 | 1 | 9 | 8 |
| 2 | 2 | 10 | 8 |
| 3 | 3 | 11 | 8 |
| 4 | 4 | 12 | 9 |
| 5 | 5 | 13 | 8 |
| 6 | 6 | 14 | 9 |
| 7 | 7 | 15 | 8 |

每个向量还必须满足：

- `logits_match=yes`（10 个 logit 全匹配）；
- `argmax_exp == argmax_got`；
- `P1OUT` 非零、无 `x/z`；
- 该段末尾 `TB RESULT: PASS`；
- `Errors: 0`。

现有三份日志的实测：

| 日志 | 覆盖 | 结果 |
|---|---|---|
| `sim_16vec_patch2.log` | 0～7 | 8/8 PASS，`TB RESULT: PASS`，Errors 0 |
| `sim_16vec_patch2_v8.log` | 8～15（实际用到 8～13） | 8～13 PASS |
| `sim_16vec_patch2_v12.log` | 12～15 | 4/4 PASS，`TB RESULT: PASS`，Errors 0 |

> 日志里的 `Warnings: 974` 是模型端口宽度/缺连接等既有告警，不是错误。**只认 `Errors: 0` 和 `TB RESULT: PASS`**。

### 3.5 仿真边界

这个仿真**不包含**：

- 连接器实物接触电阻、针长、插拔、错位；
- PCB 走线是否布通、DRC、铜箔短路/开路；
- 电源分配、去耦、电流能力；
- 64p 背板 pinout、槽位映射；
- B06A 实物缺的 111 个器件（仿真用源模型补了，实物没有）。

所以：**16/16 PASS 不能回答“插起来能不能工作”。**

---

## 4. 物理叠板审计怎么做

### 4.1 数据快照

| 文件 | 内容 |
|---|---|
| `Simulation3/.audit_probe/pcb_<板名>.json` | 每块板的器件、连接器、焊盘 `x/y/padNumber/net/layer/bbox` |
| `Simulation3/.audit_probe/net_audit.json` | 40 道接缝的逐脚审计原始数据 |
| `Simulation3/verification_20261201/seam_fit_physical_20261203.py` | 焊盘级物理拟合，输出 80 组 |
| `Simulation3/verification_20261201/SEAM_FIT_PHYSICAL_20261203.json` | 80 组焊盘/网名结果 |
| `Simulation3/verification_20261201/seam_edge_audit_20261203.py` | 边沿感知审计，输出 40 道接缝 |
| `Simulation3/verification_20261201/SEAM_EDGE_AUDIT_20261203.json` | 主/备通道是否物理可插 |

### 4.2 两条审计的判定逻辑

`seam_fit_physical_20261203.py`：

1. 取上板 `J3/J4`、下板 `J1/J2` 焊盘；
2. 同层：纯平移；异层：绕上板连接器 bbox Y 中心镜像；
3. 按焊盘质心对齐；
4. 对每个下板焊盘找最近上板焊盘（容差 0.1 mil）；
5. 记录 `pad_match / net_match / cross_pin / max_error_mil`。

`seam_edge_audit_20261203.py`：

1. 看 `J3/J4` 在上板哪条边（`bottom/top/mid`）；
2. 看 `J1/J2` 在下板哪条边；
3. 只有 `上板 J3=bottom` 且 `下板 J1=top` 才是主通道有效；
4. 只有 `上板 J4=bottom` 且 `下板 J2=top` 才是备用通道有效；
5. 统计 `main_valid / alt_valid / alt_invalid / alt_invalid_with_real_nets`。

### 4.3 运行命令

```powershell
cd "D:\Document\tempPrj\74Series-CNN\Simulation3\verification_20261201"

# 这两个脚本会覆盖同名 JSON，先备份
Copy-Item SEAM_FIT_PHYSICAL_20261203.json SEAM_FIT_PHYSICAL_20261203.json.bak
Copy-Item SEAM_EDGE_AUDIT_20261203.json SEAM_EDGE_AUDIT_20261203.json.bak

python seam_fit_physical_20261203.py
python seam_edge_audit_20261203.py
```

期望输出：

```
{"seams": 40, "groups": 80, "main_pad_60": 40, "main_net_60": 40,
 "alt_pad_60": 40, "alt_net_60": 40, "mirror_groups": 12,
 "translate_groups": 68, "cross_pin_groups": 0}

{"seams": 40, "main_valid": 40, "alt_valid": 28, "alt_invalid": 12,
 "alt_invalid_with_real_nets": 4, "alt_invalid_real_upper_max": 49,
 "alt_invalid_real_lower_max": 49}
```

### 4.4 刷新快照（可选，需要 EDA）

当前 `.audit_probe` 是 2026-12-01 01:40 的冻结快照。若第三方要看返工后的实物板，必须重新抽取：

```powershell
cd "D:\Document\tempPrj\74Series-CNN\Simulation3\.audit_probe"
python extract_eda.py --all
python audit_netlist.py
```

注意：

- `extract_eda.py` 里的 connector windowId 是旧常量；重连后必须从 `easyeda health` 的 `Connected now:` 实时取，不能照抄。
- `audit_netlist.py` 用 `netlist_path()`，会优先选 `*.PATCHED.net`。`B05A-4_POOL1.PATCHED.net` 是旧补丁；刷新审计前必须确认它没有被误选。当前快照的 B05A-4 连接器网与当前 `.net` 逐脚一致，所以现有结论不受影响；返工后重跑必须重新确认。
- 不碰 EDA 也能审当前快照和 7 块方案；要审“返工后实物”，必须重新导出 `pcb_*.json` 和 `net_audit.json`。

---

## 5. 7 块返工方案与期望

方案文件：

```
Simulation3/verification_20261201/DISPATCH_REWORK_FINAL_20261203.md
```

最新审阅：

```
Simulation3/verification_20261201/REVIEW_REWORK_FINAL_20261203.md
```

审阅总判定：**通过，可以派发**。但迄今**未执行**。

### 5.1 7 块改什么

| 板 | 连接器改动 | 重布 | 解决什么 |
|---|---|---:|---|
| B05A-1_POOL1 | `J3`→L1 `(1968,175.5845)`；`J4`→下边 L2 `(1968,235.3465)` | 51 | 修 B05A-1→2 的 `RESET_N` |
| B07A-1_POOL2 | 同上 | 51 | 修 B07A-1→2 的 `RESET_N` |
| B08A-1_FC1 | 同上 | 99 | 修 B08A-1→2 的 49 个 FC1 链内网 |
| B09A-12_FC2 | `J2`→上边 L2 `(1968,3052.762)`；`J1` 不动 L1 `(1968,2993.000)` | 3 | 修 B09A-11→12 的 3 个 FC2 网 |
| B10A-1_ARGMAX | `J3`→L1 `(1968,175.5845)`；`J4`→下边 L2 `(1968,235.3465)` | 52 = 50 重布 + 2 新建 | 修 B10A-1→2，并给 B10 9 网做 30p 入口 |
| B10A-2_ARGMAX | 连接器不动；`J3.50~58` 补 9 网 | 9 | B10 9 网穿过 B10A-2 |
| B10A-3_ARGMAX | 连接器不动；`J1.50~58` 补 9 网 | 9 | B10 9 网到 64p |

其余 45 块不动。

B08A-1 的 99 根 = `J3` 50 根 + `J4` 49 根。49 个网明细（与 J3 的 50 网交集为 0）：

| 组 | 数量 |
|---|---:|
| `FC_P3_2~9` | 8 |
| `FC_P4_0~15` | 16 |
| `FC_PSUM12~15` + `PSUM_C0` + `PSUM_C3` | 6 |
| `FC_S12_4~15` | 12 |
| `FC_S34_0~3` + `S34_16` | 5 |
| `FC_SHIFT_EN` | 1 |
| `CLK` | 1 |
| **合计** | **49** |

B05A-1/B07A-1 的 51 = J3 的 50 个实网 + J4 的 1 个 `RESET_N`。B09A-12 的 3 = `FC2_ACC9` + `FC2_BUSY_N` + `RESET_N`。

B05/B07 的 `RESET_N` 路径（两块同构）：

```
B05A-1.J4.11 = RESET_N
B05A-2.J2.11 = RESET_N     # B05A-2.J1 没有 RESET_N；J2.11 是唯一入口
B05A-2.J3.38 = RESET_N     # 出口
B05A-1 64p J20401.52 = RESET_N
```

B07A-1 对应 `J4.11`、B07A-2 `J2.11/J3.38`、64p `J20601.52`。

B09A-12 3 网的落点：

| 网 | B09A-12 连接器脚 | 本板器件脚 |
|---|---|---|
| `FC2_ACC9` | `J2.11` | `U16207.2` |
| `FC2_BUSY_N` | `J2.12` | `R726.2`、`U9334.1`、`U9334.19` |
| `RESET_N` | `J2.13` | `U9330.1`、`U9330.13` |

### 5.2 返工后的几何预期（按 7 块方案推算）

- 主通道：**40/40** 不变。
- 备用通道：**33/40**，不是 40/40。
- `alt_invalid`：**7 道**，全部 **0 实网**。
- `alt_invalid_with_real_nets`：**0**。
- `alt_valid` 增加 5 道：
  - B05A-1→2（J4 搬下边）
  - B07A-1→2（J4 搬下边）
  - B08A-1→2（J4 搬下边）
  - B09A-11→12（J2 搬上边）
  - B10A-1→2（J4 搬下边）
- 剩余 7 道 0 实网无效备用边：
  - B05A-3→4
  - B06A-1→2
  - B06A-9→10
  - B07A-3→4
  - B08A-11→12
  - B09A-1→2
  - B10A-3→4

> **重要**：`REVIEW_REWORK_FINAL_20261203.md` 第七节写“预期 alt_valid 从 28/40 → 40/40”。按 7 块方案的范围，这是**做不到的**，也不应该作为验收判据。7 块方案只修 5 道备用边；剩下 7 道是端板只有单面两个连接器的结构结果，且 0 实网。正确判据是：
>
> **`alt_invalid_with_real_nets == 0`**，不是 `alt_valid == 40`。
>
> 如果第三方按 40/40 验收，会把正确返工判成 FAIL；如果确实要求每道接缝两条通道都物理压合，则 7 块不够，还要再动 7 块端板，并重新定义端板拓扑。按用户“中间 4 个、两端 2 个”的装配方式，后者没有必要。

### 5.3 返工后必须重跑的验收

1. 7 块逐板真实 DRC `Clearance=0`；
2. 搬过的连接器焊盘 60/60，偏差 ≤0.05 mil：
   - B05A-1/B07A-1/B08A-1/B10A-1：`J3/J4`；
   - B09A-12：`J1/J2`；
3. 逐脚同网：
   - B05A-1.J4 → B05A-2.J2：`RESET_N` 通；
   - B07A-1.J4 → B07A-2.J2：`RESET_N` 通；
   - B08A-1.J3→B08A-2.J1、J4→J2：50/49 全通；
   - B09A-11.J4→B09A-12.J2：3 通；
   - B10A-1.J3→B10A-2.J1、J4→J2：50/2 全通；
   - B10A-2.J3/B10A-3.J1：9 网全通；
4. 重导网表 → 重合并 → 重生成 DUT → 重跑 16 向量；
5. 重抽 `pcb_*.json` → 重跑 `seam_fit_physical` / `seam_edge_audit`；
6. 全部通过后才开下一阶段。

### 5.4 返工风险

- **B08A-1 99 根、B05A-1/B07A-1 各 51 根、B10A-1 52 根**，扇出/通道可行性**尚未做离线预评估**。布不下就不能算完成；B08A-1 布不下才考虑拆 B08A-1/B08A-2，不要先拆。
- **B10A-2/B10A-3 只补 9 网，不动旧铜**；必须确认旧铜没有占住 `J3.50~58` / `J1.50~58` 的通道。
- **清铜按网 rip-up，不全板清空**；B05A-1/B07A-1 两块全板清空会误清合计 118 个无关网（各 59 个）。
- **连接器定位用 `--center`（bbox 中心），不是焊盘中心**；验收必须焊盘级，不能只看 bbox。

---

## 6. 系统级还没过的闸门

即使 7 块返工完成、16 向量重跑 PASS，也**不能直接宣布整机可工作**。以下闸门至少还有这些：

| 闸门 | 现状 | 为什么卡 |
|---|---|---|
| B06 实物补板 | **缺 111 器件 / 28 IC** | B06-5_CONV2 未拆入 B06A 十板；仿真用源模型补了，实物没有 |
| 7 块返工 | 已批准，未执行 | 4 道带实网备用边 + B10 9 网仍未修 |
| 52 块真实 DRC | 未逐板跑完 | 有铜 ≠ 布通；Clearance 必须为 0 |
| B04～B10 逐板布线 | 大部分未完成 | 无铜/半成品板不能工作 |
| 64p 背板 | 未核对 | 19 个槽位 pinout 不同，不能 1:1 直通；B09 `J20801` 电源脚例外 |
| B11/B12 总线多驱动 | 未核对 | 仿真可能掩盖多驱动 |
| 电源 | 未验证 | 每个连接器 10 个电源脚；实际电流/压降/去耦未测 |
| 机械 | 未验证 | 焊盘重合不等于塑壳/针长/叠层高度/插拔力可插 |
| 51 个 parttype 错件 | 未全部处理 | BOM/符号问题；仿真不一定暴露 |

### 6.1 最关键的两个“仿真假 PASS”

1. **B10 9 网**：全局网名合并让仿真显示连通，实物 B10A-2→B10A-3 没有 30p 铜。
2. **B06 111 器件**：仿真用 B06 源模型补全，实物 B06A 十板没有；仿真 PASS 不代表 B06A 能跑。

---

## 7. 第三方审查步骤

### 第 0 步：只读

- 不改 EDA、不改网表、不布线、不铺铜、不删文件。
- 如需跑审计脚本，先备份会被覆盖的 JSON。
- 如需碰 EDA，必须单写锁、显式 window、不得自动布线、不得打扰用户窗口。

### 第 1 步：核对哈希

按 §8 的哈希表核对关键文件。重点：`current_full_compat_patch2.json`、`cnn74_top_eda.v`、`tb_numeric_current.v`、`SEAM_FIT_PHYSICAL_20261203.json`、`SEAM_EDGE_AUDIT_20261203.json`、`DISPATCH_REWORK_FINAL_20261203.md`。

### 第 2 步：复跑 16 向量

- 用 `run_16vec_sim.ps1`，或按 §3.3 手工跑三段。
- 预期：16/16 PASS、0 Errors、argmax 序列见 §3.4。
- 如果失败，先查：`CNN74_MERGED` 是否指向 patch2；`wbase` 是否带尾斜杠；`nvec` 是否超过 8；是否误用了旧 `merged_joint_73.json`。

### 第 3 步：复跑物理审计

- 备份两个结果 JSON。
- 跑 `seam_fit_physical_20261203.py`、`seam_edge_audit_20261203.py`。
- 预期：`4800/4800`、`cross_pin=0`、`main=40/40`、`alt=28/40`、`alt_invalid_with_real_nets=4`。

### 第 4 步：审 7 块方案

逐条回答：

1. 4 道带实网备用边是否都被对应板修到？
2. 54 个实网落点是否都能在新连接器对上找到同名网？
3. B10 9 网是否在 B10A-1/B10A-2/B10A-3 形成 30p 通路？
4. 有没有多改、少改、改错层/改错边？
5. 清铜是否按网，不是全板？
6. 验收是否用焊盘级，不是 bbox 中心？

### 第 4b 步：B06 缺板单独审（不属于 7 块）

B06A 实物只有 10 板，源 B06-5 的 111 器件/28 IC 未上板；7 块连接器返工不覆盖 B06。  
缺板事实、19 槽/21 槽问题、三条可选路线和未验证项，全部见 `B06_MISSING_BOARD_ISSUE_20261203.md`。  
系统级结论里 B06 只能写 **缺板/未验证**，不能因为 16 向量 PASS 写成 PASS。

### 第 5 步：审返工后的几何

按 §5.2 预期，重点确认：

- `main_valid=40`；
- `alt_invalid_with_real_nets=0`；
- `alt_valid=33`（不是 40；剩余 7 道 0 实网）；
- 7 块搬过的连接器焊盘 60/60、偏差 ≤0.05 mil；
- `J3/J4` 或 `J1/J2` 的 bboxCy 差 = 59.762 ±0.05（一正一反的几何证据）。

### 第 6 步：写结论

结论必须分三层写：

```
A. 网表级功能：PASS / FAIL（16 向量）
B. 物理叠板：PASS / FAIL（main/alt/pad/net/edge）
C. 系统级：PASS / FAIL / 未验证（B06、DRC、布线、背板、电源、机械）
```

不要把 A 的 PASS 写成 C 的 PASS。

---

## 8. 关键文件与哈希

根目录：

```
D:\Document\tempPrj\74Series-CNN
```

| 文件 | SHA256 |
|---|---|
| `Simulation3/current_full_compat_patch2.json` | `2a200c4a258b9eab3f216f758e6074a148686a8d9606a73fcabfa69d657cb90d` |
| `Simulation3/current_full_compat_patch1.json` | `e6ef34b3d73eed426429ce89e9446e5e96a6ba1a8968b4ac90f8804dbe6621d4` |
| `Simulation3/merged_joint_current.json` | `0d35c11cee32d66b40c202a5bcdb44866c112a4e75a7dc40eeba66d6a0c11d6b` |
| `Simulation3/sim_current/rtl_eda/cnn74_top_eda.v` | `1772f64c2422212bf2ff8da8cfb65d32a56df2243570a6b1b05d254c58b9a563` |
| `Simulation3/sim_current/rtl_eda/tb_numeric_current.v` | `7eba4cada5305e2ade679030f9aa3c523de9a1759af33c6efcfe09cbc93ca506` |
| `Simulation3/sim_current/rtl_eda/models_eda.v` | `30f0061ba3816235ec84f5f185395e9c40f6c8903739e42ec2761646cd17e893` |
| `Simulation3/sim_current/rtl_eda/sim_16vec_patch2.log` | `d8147890235a39dbba60b13a7b11d1b095df2108023bd7392767b4fa9a870f81` |
| `Simulation3/sim_current/rtl_eda/sim_16vec_patch2_v8.log` | `932f37a53ab7acbe507f94e848df41f7be11e62b05299655eebc58f5e123a380` |
| `Simulation3/sim_current/rtl_eda/sim_16vec_patch2_v12.log` | `b667bb06f55add968854c25c64c16569edae2338a99d8d4fb0bc7f89803a343f` |
| `Simulation3/verification_20261201/SEAM_FIT_PHYSICAL_20261203.json` | `228a90b913fb82cee25973268600019c037706a5a426fdd3bc1ce812abe8e141` |
| `Simulation3/verification_20261201/SEAM_EDGE_AUDIT_20261203.json` | `ac76c290e2946372e1fe2b73980926759ad58f467ebb007540ff86a479436eb3` |
| `Simulation3/verification_20261201/DISPATCH_REWORK_FINAL_20261203.md` | `54c194182bcc9f6eb6acb9e21aed31464452ee47d18b17f850d0b1de3fcef2db` |
| `Simulation3/verification_20261201/REVIEW_REWORK_FINAL_20261203.md` | `6bd2daeb2611c47dad803bcff9bcf683c2e84871429991f25ec2215651f8bf50` |
| `Simulation3/verification_20261201/CURRENT_NETLIST_JOINT_SIM_STATUS.txt` | `9338e7ddd8c555288e97f57e964f4a0b90973ea4f156f3efdfaa0c59bdac60c9` |
| `Simulation3/verification_20261201/B06_MISSING_BOARD_ISSUE_20261203.md` | `170778cd6a4449b5846fe6c91127ac015636b1d7bc05cb088de126cbe6b55824` |
| `Simulation3/verification_20261201/run_16vec_sim.ps1` | `cf9ab8197c57992edeb87e0ba9434077aef33eae278918c37e8c4202b33e5ad8` |

### 8.1 必读文件

| 用途 | 路径 |
|---|---|
| 唯一规则源 | `AGENTS.md` |
| 连接器规则 | `tools/split_rebuild_20261126/docs/PCB_LAYOUT_RULES.md` 规则 2 |
| 装配顺序 | `tools/split_rebuild_20261126/docs/BOARD_ASSEMBLY_ORDER.md` |
| 联合仿真说明 | `Simulation3/JOINT_SIM.md` |
| Simulation3 总说明 | `Simulation3/README.md` |
| 当前仿真状态 | `Simulation3/verification_20261201/CURRENT_NETLIST_JOINT_SIM_STATUS.txt` |
| 最终返工方案 | `Simulation3/verification_20261201/DISPATCH_REWORK_FINAL_20261203.md` |
| 最终方案审阅 | `Simulation3/verification_20261201/REVIEW_REWORK_FINAL_20261203.md` |
| 连接器审计推导 | `Simulation3/verification_20261201/CONNECTIVITY_VERDICT_20261203.md` |
| 仿真队问答 | `Simulation3/verification_20261201/ANSWER_TO_SIMULATION_TEAM_20261203.md` |
| 审计脚本 | `Simulation3/verification_20261201/seam_fit_physical_20261203.py`、`seam_edge_audit_20261203.py` |
| 审计快照 | `Simulation3/.audit_probe/pcb_<板名>.json`、`net_audit.json` |
| 逐板网表 | `Simulation3/B04`～`B12` 下的 `*.net` |
| 网表清单 | `Simulation3/current_netlist_manifest.csv`、`Simulation3/MANIFEST.csv` |
| 64p 排针表 | `tools/split_rebuild_20261126/.work/auth/ext_headers.json` |
| 背板槽位 | `Simulation3/connectivity/`、`Simulation3/BOARD_CONNECTIONS.md` |

### 8.2 明确不要用的旧文件

| 旧文件 | 原因 |
|---|---|
| `Simulation3/merged_joint_73.json` | 修复前旧模型；禁止再用 |
| `Simulation3/merged_b04_b10.json` | 修复前旧模型 |
| `Simulation3/eda_export/merged_system.json` | 修复前旧模型 |
| `Simulation3/B05/B05A-4_POOL1.PATCHED.net` | B05A-4 修复前的旧补丁；现行用 `B05A-4_POOL1.net` |
| `DISPATCH_REWORK_SIMPLE_20261203.md` | 5 块旧方案，已标“作废” |
| `DISPATCH_REWORK_20261203.md` | 旧 7 块方案，已标“暂停执行” |
| `SEAM_FIT_CORRECTED_20261203.json` | 早期拟合，已被物理坐标版取代 |
| 任何 4 块 / 5 块 / “只搬 J4 一根”方案 | 已被审阅推翻 |

---

## 9. 如果第三方不在本机

打包这些即可复现：

```
AGENTS.md
Simulation3/                     # 包含 net、模型、日志、审计快照、脚本
weights/x28s/                    # 权重 + 112 个向量
tools/split_rebuild_20261126/docs/PCB_LAYOUT_RULES.md
tools/split_rebuild_20261126/docs/BOARD_ASSEMBLY_ORDER.md
tools/split_rebuild_20261126/.work/auth/ext_headers.json
```

不要打包整个 `Cache/CNN_74xx_System` 或 EDA 工程；第三方不需要改 EDA。

环境要求：

- Python 3.8+（审计脚本只用标准库）；
- ModelSim 10.5b 或兼容 Verilog 仿真器（复跑 16 向量用）；
- 约 1 GB 磁盘、单次 16 向量约 30～60 分钟。

---

## 10. 可直接复制给第三方的开场语

> 你是独立第三方审查，只读。项目 `D:\Document\tempPrj\74Series-CNN`。  
> 入口文件：`Simulation3/verification_20261201/SIMULATION_AUDIT_HANDBOOK_20261203.md`。  
> 任务：按该文件复跑 16 向量网表仿真、复跑 40 道接缝的物理审计、审 7 块返工方案是否覆盖全部带真实信号的无效备用边。  
> 重点：`4800/4800` 只是焊盘映射，不等于物理可插；`alt_invalid_with_real_nets` 才是硬判据。  
> 不要用 `merged_joint_73.json`、`B05A-4_POOL1.PATCHED.net`、4/5 块旧方案。  
> 结论必须分 A 网表级 / B 物理叠板 / C 系统级三层写，不要把 A 的 PASS 写成 C 的 PASS。

---

## 11. 给两个对话各传一句话

**给仿真对话：**

> 请按 `SIMULATION_AUDIT_HANDBOOK_20261203.md` 第 3 节复跑 16 向量；只认 `current_full_compat_patch2.json`；7 块返工后必须重导网表、重生成 DUT、重跑；不要拿旧 PASS 当新板结果。

**给绘图/连接器对话：**

> 7 块方案已批准，但验收判据是 `alt_invalid_with_real_nets=0`，不是 `alt_valid=40/40`；7 块只修 5 道备用边，剩余 7 道是端板结构性的 0 实网无效边。B06 实物还缺 B06-5 的 111 器件，必须先补。

---

## 12. 审查结论模板

```
A. 网表级：
   73 板模型哈希：____
   16 向量：__/16 PASS，Errors=__
   与 patch2 一致性：____

B. 物理叠板：
   4800/4800：____
   main_valid：__/40
   alt_valid：__/40
   alt_invalid_with_real_nets：__
   7 块方案覆盖：____
   返工后预期 alt_valid=33（剩余 7 道 0 实网）：____

C. 系统级：
   B06 111 器件：已补/未补
   52 块 DRC：__/52 Clearance=0
   布线：__/__
   64p 背板：已核/未核
   电源/机械：已核/未核

最终判定：A PASS / FAIL；B PASS / FAIL；C PASS / FAIL / 未验证。
```

---

**本文件不声称“系统已经能工作”。它只给出可复核的仿真方法、当前结果和返工验收口径。**
