# 74CNN-BRD 门级网表仿真终验报告（JLCEDAPro 4.1.105 升级后）

日期：2026-11-21
仿真器：ModelSim ASE 10.5b（`C:\intelFPGA\18.0\modelsim_ase\win32aloem\vsim.exe`，已确认存在）
数据源：当前嘉立创 EDA 在线工程 `74CNN-BRD`，经 localhost:49620 桥接实时逐板导出（只读，未修改任何原理图/PCB）
本轮全部产物目录：`Simulation/final_sim_20261121/`（未覆盖旧 `Simulation/eda_export/`、`Simulation/rtl_eda/`）

---

## 0. 结论总表

| 任务 | 内容 | 结论 | 关键证据 |
|---|---|---|---|
| 1 | 从当前 EDA 重新导出 47 板网表 → 合并 → 生成门级 DUT | **PASS** | `eda_export/export.log`（47/47）、`eda_export/merge.log`、`eda_export/gen_dut.log`、`rtl_eda/cnn74_top_eda.v` |
| 2 | 正确数据 16 向量全层位精确 + tb_cnn74 握手 | **PASS** | `verify_layers_16.log`、`tb16_verdicts.log`、`rtl_eda/sim_cnn74.log` |
| 3 | 错误数据（3 类 × 3 seed）硬件行为 vs numpy 参考 | **PASS** | `verify_layers_corrupt.log`、`tb_corrupt_verdicts.log`、`gen_corrupt_vectors.py` |
| 4 | 32 kHz / 100 kHz / 500 kHz / 1 MHz / 2 MHz 时钟扫描 | **PASS**（功能仿真口径） | `freq_scan_summary.txt`、`freq_numeric_verify.log`、`freq_timing.log` |

**总体建议：网表功能层面无阻塞问题，可以进入 Layout 走线。**
但前轮报告第 5 节的非仿真类遗留项（去耦电容 H3、晶振跳线 H4、背板及跨板信号清单 H5、B04-6/B08-5 的 PCB 同步 H6）不属于门级仿真可验证范围，须在 Layout 阶段/投产前逐项关闭；它们不改变本轮仿真结论。

---

## 1. 任务 1：真实网表导出（PASS）

### 1.1 执行链

```
当前 EDA (47 板 / 94 图页)
  └─ eda_export/export_all_boards.py → boards/*.txt            (47/47 成功)
  └─ eda_export/merge_boards.py       → merged_system.json      (同名网跨板合并)
  └─ eda_export/gen_eda_dut.py        → rtl_eda/cnn74_top_eda.v  (门级 DUT, 无 --eco)
```

桥接探活：`1+1 → 2`、`getAllBoardsInfo()` 正常返回 47 板；`getCurrentDocumentInfo()` 在无打开文档时返回 HTTP 500（属正常现象），导出脚本内部先 `openDocument` 再取网表，47/47 全部成功。

### 1.2 器件/引脚统计与对比

| 指标 | 前轮 11-14 正文 | 前轮 11-14 附录 A（真硬件） | 本轮 2026-11-21 |
|---|---|---|---|
| 导出板数 | 47 | 47 | **47/47** |
| 器件（comps） | 3139 | 3147 | 3246 |
| 引脚（pins） | 27968 | 28064 | 28057 |
| 全局网 | 4399 | 4415 | **4415** |
| 逻辑器件 | — | 900 | **916**（按本脚本口径） |
| DUT 实例 | — | 908 | **908** |

差异说明（已逐项核对，非硬件逻辑变化）：
- 新增/减少的器件与引脚**全部是 LED/测试点等参考设计ator 重编号**（如旧 `LED1001` → 新 `LED_BUSY`）与 4 个自动生成的板内 `$` 网（B04-4、B12-3 的 LED/三极管局部网）。
- 逐项比对：逻辑器件集合 **916 个完全一致、parttype 零变化**；两轮网表集合仅差 4 个 LED 局部 `$` 网；
- 决定性证据：本轮生成的 `cnn74_top_eda.v` 与上一轮真硬件 DUT **逐字节完全相同（diff 无输出）**。
- 结论：EDA 4.1.105 升级未改变硬件网表逻辑；H1 XOR3 修复（8 片 74HC86）仍正确落在网表中，DUT 生成器未施加任何仿真 ECO。

### 1.3 DUT 生成日志

`gen_dut.log` 中无 ERROR。仅有 `!! U400x/U1100x: no INIT (mem zeros)` 提示，为 28C256 EEPROM 由主机在运行时装载（前轮同样现象，属预期），非缺陷。

---

## 2. 任务 2：正确数据严格仿真（PASS）

### 2.1 编译与运行

- DUT：`rtl_eda/cnn74_top_eda.v`（本轮新生成）+ `rtl_eda/models_eda.v`
- 数值 TB：`rtl_eda/tb_numeric.v`，16 个向量按每进程 1 向量并行（`run_numeric16.sh`，`sim_v0..sim_v15/`），`+wbase` 指向工程 `weights/x28s/`
- 编译：16/16 进程 `Errors: 0`（仅 2 条既有的 unterminated-string 警告）
- 握手 TB：`rtl_eda/tb_cnn74.v`，`vlib/vlog` 0 errors（`rtl_eda/vlog_cnn74.log`）

### 2.2 16 向量逐字节全层结果（`verify_layers_16.log`）

对 INPUT / Conv1 / Pool1 / Conv2 / Pool2 / FC1 / FC2 共 7 组输出逐字节比对 numpy 参考：

| 向量 | INPUT | Conv1 | Pool1 | Conv2 | Pool2 | FC1 | FC2 | 硬件分类 | 参考分类 | 判定 |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 | OK | OK | OK | OK | OK | OK | OK | 0 | 0 | PASS |
| 1 | OK | OK | OK | OK | OK | OK | OK | 1 | 1 | PASS |
| 2 | OK | OK | OK | OK | OK | OK | OK | 2 | 2 | PASS |
| 3 | OK | OK | OK | OK | OK | OK | OK | 3 | 3 | PASS |
| 4 | OK | OK | OK | OK | OK | OK | OK | 4 | 4 | PASS |
| 5 | OK | OK | OK | OK | OK | OK | OK | 5 | 5 | PASS |
| 6 | OK | OK | OK | OK | OK | OK | OK | 6 | 6 | PASS |
| 7 | OK | OK | OK | OK | OK | OK | OK | 7 | 7 | PASS |
| 8 | OK | OK | OK | OK | OK | OK | OK | 0 | 0 | PASS |
| 9 | OK | OK | OK | OK | OK | OK | OK | 8 | 8 | PASS |
| 10 | OK | OK | OK | OK | OK | OK | OK | 8 | 8 | PASS |
| 11 | OK | OK | OK | OK | OK | OK | OK | 8 | 8 | PASS |
| 12 | OK | OK | OK | OK | OK | OK | OK | 9 | 9 | PASS |
| 13 | OK | OK | OK | OK | OK | OK | OK | 8 | 8 | PASS |
| 14 | OK | OK | OK | OK | OK | OK | OK | 9 | 9 | PASS |
| 15 | OK | OK | OK | OK | OK | OK | OK | 8 | 8 | PASS |

**16/16 全层逐字节一致，分类 16/16 与 numpy 参考一致。**（`tb16_verdicts.log` 中 16 条 `VECTOR k: PASS`、`NUMERIC RESULT: 1/1 vectors pass, 0 total errors`。）

### 2.3 板级握手 TB（`rtl_eda/sim_cnn74.log`）

```
#   [727151313000] run finished: DONE=1 ERROR=0
# PASS @727152313000: DONE pulsed at end of chain
# PASS @727152313000: no error reported
# PASS @727152313000: RESULT_VALID latched
# PASS @727152313000: ARGMAX returns class 0
# TB RESULT: PASS
```

DONE 时刻 727.151313 ms（$time 以 1 ps 精度报告），与上一轮 727.151313 ms 完全一致；ERROR=0。

---

## 3. 任务 3：错误数据（模拟错误输入）仿真（PASS）

### 3.1 方法

- 扩展脚本 `gen_corrupt_vectors.py` **复用 `Simulation/gen_vectors.py` 的 numpy 参考模型**（`gv.model` / `gv.write_bytes`），以正确向量 0 为基准生成 9 个 corrupted 向量（3 类 × 3 seed，id 20–28），权重六文件原样复制到 `corrupt_ws/x28s/`；
- 每个 corrupted 向量的全层期望 dump 与 logit 由 numpy 模型重新计算并写入 `corrupt_ws/x28s/vectors/`；
- 用同一门级 DUT + 原 `tb_numeric.v` 仿真（`run_corrupt.sh`，`corrupt_v20..corrupt_v28/`），硬件 dump 再与 numpy 期望逐字节比对（`verify_layers_corrupt.log`）。

三类错误：
- (a) 少量像素噪声：随机翻转/篡改 10 个像素为随机 0–255 值（id 20/21/22）；
- (b) 大面积遮挡：10×10 区域置 0 或 255（id 23/24/25）；
- (c) 完全随机噪声图：784 像素全随机 0–255（id 26/27/28）。

### 3.2 结果（`verify_layers_corrupt.log`，`tb_corrupt_verdicts.log`）

| id | 错误类别 | INPUT | Conv1 | Pool1 | Conv2 | Pool2 | FC1 | FC2 | 硬件分类 | numpy 分类 | 判定 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 20 | 噪声 10 px | OK | OK | OK | OK | OK | OK | OK | 0 | 0 | PASS |
| 21 | 噪声 10 px | OK | OK | OK | OK | OK | OK | OK | 0 | 0 | PASS |
| 22 | 噪声 10 px | OK | OK | OK | OK | OK | OK | OK | 0 | 0 | PASS |
| 23 | 遮挡 10×10→0 | OK | OK | OK | OK | OK | OK | OK | 2 | 2 | PASS |
| 24 | 遮挡 10×10→255 | OK | OK | OK | OK | OK | OK | OK | 8 | 8 | PASS |
| 25 | 遮挡 10×10→0 | OK | OK | OK | OK | OK | OK | OK | 7 | 7 | PASS |
| 26 | 全随机 | OK | OK | OK | OK | OK | OK | OK | 8 | 8 | PASS |
| 27 | 全随机 | OK | OK | OK | OK | OK | OK | OK | 8 | 8 | PASS |
| 28 | 全随机 | OK | OK | OK | OK | OK | OK | OK | 8 | 8 | PASS |

**9/9 全层逐字节一致，分类 9/9 一致；9 个向量 TB 均 `VECTOR k: PASS`。**

说明：少量像素噪声未改变分类（网络对 10 px 扰动鲁棒），遮挡与全随机噪声使分类真实改变（变为 2/8/7/8）。本项验证的是"硬件对任意输入严格实现 CNN 数学"，并不要求错误输入仍被正确识别——系统对错误数据的反应与数学期望完全一致。

---

## 4. 任务 4：32 kHz – 2 MHz 时钟频率扫描（PASS，功能仿真口径）

### 4.1 时钟生成方式与参数化

- DUT 中晶振实例 `X10001` 为 `m_Osc_ACH`（`rtl_eda/cnn74_top_eda.v:4956`），模型在 `rtl_eda/models_eda.v:779` 以 `parameter HALF_NS = 62.5`（8 MHz）产生 `always #(HALF_NS) clk = ~clk;`；
- `gen_freq_scan.py` 生成 5 份**参数化 TB 副本**（不改原 TB），仅在模块头插入 `defparam dut.X10001.HALF_NS = <value>;`；`X10001.OUT → OSC_OUT → JP10001 桥接 → CLK`。

| 频点 | HALF_NS (ns) | 时钟周期 |
|---|---|---|
| 32 kHz | 15625 | 31.25 µs |
| 100 kHz | 5000 | 10 µs |
| 500 kHz | 1000 | 2 µs |
| 1 MHz | 500 | 1 µs |
| 2 MHz | 250 | 0.5 µs |

### 4.2 结果（`freq_scan_summary.txt`、`freq_timing.log`）

| 频点 | tb_cnn74 | DONE=1 ERROR=0 | 数值向量 0 全层 | DONE $time (ps) | 折合秒 | 相对 8 MHz 比值（期望） |
|---|---|---|---|---|---|---|
| 32 kHz | PASS | 是 | 全层精确 | 181,787,828,125,000 | 181.79 s | 250.00（250） |
| 100 kHz | PASS | 是 | 全层精确 | 58,172,105,000,000 | 58.17 s | 80.00（80） |
| 500 kHz | PASS | 是 | 全层精确 | 11,634,421,000,000 | 11.63 s | 16.00（16） |
| 1 MHz | PASS | 是 | 全层精确 | 5,817,210,500,000 | 5.82 s | 8.00（8） |
| 2 MHz | PASS | 是 | 全层精确 | 2,908,605,250,000 | 2.91 s | 4.00（4） |

每点均运行 tb_cnn74 全链路 + 1 个数值向量；`freq_numeric_verify.log` 显示 5 点均 `ALL LAYERS BYTE-EXACT: True`。DONE 时刻与频率成严格反比，说明 defparam 真正改变了时钟周期，状态机在各周期数下稳定。

**重要口径说明：** 本 DUT/模型为**零延迟/单元功能仿真**（`models.v` 中门与 ROM 为行为级，无布线延时、无建立/保持时间、无晶振抖动模型）。因此本频扫验证的是"协议/握手/状态机在不同时钟周期数下是否稳定、是否有周期数相关的死锁或竞争"，**不是** 32 kHz–2 MHz 的真实时序收敛/信号完整性验证。真实 74HC 在该频段的时序裕度须在 PCB Layout 后由实物/STA 另行确认。

---

## 5. 验证纪律与方法学说明

- 本轮**未发现硬件 bug**。四大项无 FAIL，无掩盖。
- 验证脚本自身出现过两处问题，均已定位修正（**非硬件问题**）：
  1. `run_numeric16.sh` 初版 `pwd -W || pwd` 的 shell 优先级导致 `WBASE` 变成两行；首次 16 进程已终止并杀净 vsim 进程后修正重跑，上表数据全部来自修正后的有效运行（`run_numeric16.log` 中 WBASE 为单行正确路径）。
  2. `verify_layers.py` 初版分类统计按无符号 32 位取 argmax，与 TB 的 `$signed` 口径不一致；层逐字节比对不受影响，分类列已改为有符号并重算，现与 16 个 `meta_*.txt` 的 argmax 完全一致。
- 关键证据均为本轮新生成的仿真日志，路径见下。

---

## 6. 证据文件索引（均相对 `Simulation/final_sim_20261121/`）

**任务 1**
- `eda_export/export.log`（47/47 导出）、`eda_export/boards/*.txt`（47 份 Protel2 网表）
- `eda_export/merge.log`、`eda_export/merged_system.json`
- `eda_export/gen_dut.log`、`rtl_eda/cnn74_top_eda.v`、`rtl_eda/instance_map_eda.csv`

**任务 2**
- `run_numeric16.sh` / `run_numeric16.log`、`sim_par_status.txt`（16/16 exit=0）
- `sim_v0/…/sim_v15/sim.log`、`verify_layers_16.log`、`tb16_verdicts.log`
- `run_tb_cnn74.sh`、`rtl_eda/vlog_cnn74.log`、`rtl_eda/sim_cnn74.log`

**任务 3**
- `gen_corrupt_vectors.py`、`corrupt_ws/x28s/vectors/*`（img/exp/logit/meta 20–28）
- `run_corrupt.sh`、`corrupt_sim_status.txt`、`corrupt_v20/…/corrupt_v28/sim.log`
- `verify_layers_corrupt.log`、`tb_corrupt_verdicts.log`

**任务 4**
- `gen_freq_scan.py`、`run_freq_scan.sh`、`run_freq_scan.log`、`freq_scan_summary.txt`
- `freq_scan/f{32000,100000,500000,1000000,2000000}/`：`tb_*.v`（含 defparam）、`sim_cnn74.log`、`sim_num.log`、`dump_*.hex`
- `freq_numeric_verify.log`、`freq_timing.log`

---

## 7. 进入 Layout 的最终意见

**可以进入 Layout。** 理由：
1. 当前 EDA 升级后的真实网表逐板导出成功，合并与 DUT 生成无 ERROR，DUT 与前轮已验收真硬件 DUT 逐字节一致；
2. 16 个正确向量 7 组输出全层逐字节精确、分类 16/16 一致；板级握手 DONE=1 ERROR=0；
3. 9 个错误向量（3 类错误）硬件行为与 numpy 参考全层一致，系统对错误输入反应符合数学期望；
4. 32 kHz–2 MHz 五个频点协议/状态机全稳定，数值向量全层精确。

**但 Layout 放行前请同步确认前轮报告遗留的非仿真项**（H3 去耦电容、H4 晶振跳线连接、H5 背板与新跨板信号清单、H6 B04-6/B08-5 PCB 更新；以及 A000 残留板、LED 位号跨板重号、BOM 增补 8 片 SN74HC86N）。这些不是本轮发现的网表功能缺陷，也不改变门级仿真结论，但属于实物能否正常工作的投产前必办事项。
