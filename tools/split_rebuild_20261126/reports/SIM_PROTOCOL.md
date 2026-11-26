# 74CNN-BRD 拆分重组后 16 向量仿真等价性协议（离线版）

日期：2026-11-26
适用范围：B04-2+3、B06-1..7、B07-1、B08-1..6、B09-1..6、B10-1..2 的 PCB 拆分。
原则：**只读/写 `tools/split_rebuild_20261126/` 和临时仿真沙箱；不运行 `easyeda`、不访问 localhost、不打开/关闭 EDA；任何 Python 用 `python -I` 执行。**

---

## 1. 什么决定 DUT 逻辑（必须逐字保留的字段）

黄金链：
`Simulation/eda_export/boards/*.txt` → `merge_boards.py` → `merged_system.json` → `gen_eda_dut.py` → `Simulation/rtl_eda/cnn74_top_eda.v` → `tb_numeric` 16 向量 + `tb_cnn74`。

`merged_system.json` 中 gen_eda_dut.py 实际消费的字段：

| 字段 | 用途 | 拆分时必须保持 |
|---|---|---|
| `comps[ref].parttype` | `logic_class()` 决定实例型号/是否跳过 | **逐字相同**（R/RP 的上拉/串联判定也依赖 parttype） |
| `pins["<board>\|<ref>.<pin>"]` → net key | 每个实例管脚连到哪个网 | **逐脚一致**（板名前缀可变，见下） |
| `nets` 的键（G:: / `<board>::$...`） | `ident()` → Verilog 线名；`net_name_map.json` 再决定 TB 分层探针名 | **全局网名逐字不变**；局部网名可保留，但必须整网同板迁移 |
| `comps[ref].board` | 实例排序、`instance_map_eda.csv` | 可随板迁移变化（不影响逻辑） |
| `comps[ref].footprint` | 生成 DUT **未使用** | 不影响仿真（仅 PCB） |
| `dup_refs` | 生成 DUT **未使用**（R/RP 用 `(board,ref)` 单独处理） | 允许随拆分变化，但不得出现新逻辑 ref 重号 |

两个关键等价性陷阱：

1. **全局网 `G::name` 用全名合并**：47 块物理板原理图独立，同名网在合并模型中是一个节点（背板同命连接）。拆分后任何全局网名字变化（拼写、大小写、路径前缀 `G::/B04_S07_CONV1/...`）都会生成不同 Verilog 线名，破坏 `tb_numeric.v`/`tb_cnn74.v` 中的 `dut.<name>` 分层探针（例如 `dut._B04_S07_Conv1_C1_ST0`、`dut.C1_S12_16`）。**网名不可重命名、不可加板后缀。**
2. **板内 `$` 网按板隔离**：`merge_boards.net_key()` 对 `$` 开头网返回 `<board>::$name`。黄金模型中 3079 个 `$` 网全部只属于一块板（0 个跨板）。拆分时若同一 `$` 网的两只脚被分到两块新板，合并模型会变成两条独立网（不同 Verilog 线名、不同驱动），功能必坏。整网必须随其 LED/Q/R 模块一起迁移。

验证器：`tools/split_rebuild_20261126/verify_sim_equivalence.py`。

### 新增 64 针连接器是否影响 DUT

`gen_eda_dut.py` 明确跳过连接器：`ref.startswith("J")`、`"X6522" in parttype`、`"CONN" in parttype` 都归入 `skip_counts["conn"]`；当前黄金网表有 46 个 J 位号（目标 24 块板各 1 个），全部跳过，没有生成任何实例/线。因此新板各加一个 64 针 `HDR-TH_64P`、其脚接到全局网（G::+5V / G::GND / G::+VLED / 信号网）**不改变 DUT**。注意：
- 连接器必须仍用 `J*` 位号或含 `CONN`/`X6522` 的 parttype，否则会被当成未知器件；
- 64 针脚位表只影响物理背板，不进入仿真；
- 新连接器不得引入新的全局网名（若原理图给某脚命名了新网，即使无负载，也会让 `nets` 多一条键、改变生成的 wire 列表——等价性工具的 pins/parttype 检查不会捕获“纯新增网”，可用 `--strict-nets` 之外的网表集合比较补充，方法见 §5）。

### 其它被 DUT 跳过的器件
LED（HLMP）、Q（S8050）、C、LED 链电阻（含 `+VLED` 或全局↔局部 `$` 串联）、以及任何无法匹配 `CLASS2MODEL` 的器件都不实例。LED/Q/R 跟随驱动 IC 迁移即可；其网变化允许（等价工具默认忽略，可用 `--include-passives` 严格检查）。

---

## 2. 拆分网表的生成协议（从分区 JSON 到 .txt）

分区 JSON 推荐结构（放在 `tools/split_rebuild_20261126/partitions/`）：

```json
{
  "B06-1_CONV2": {
    "B06-1A_CONV2": ["U8066", "R1001", "LED1001", "Q1001"],
    "B06-1B_CONV2": ["U8067", "R1002", "LED1002", "Q1002"]
  }
}
```

生成规则（离线，按 `merge_boards.parse_protel2` 的同一格式写出）：

1. 每个新板 `.txt` 以 `PROTEL NETLIST 2.0` 开头；每个器件一个 `[ ... ]` 块，至少含连续行：`DESIGNATOR` / `<ref>` / `PARTTYPE` / `<原 parttype>` / `FOOTPRINT` / `<原 footprint>`，保留其余属性行可照抄；块以 `]` 结束。
2. 每个网一个 `( ... )` 块：首行 **原网名**（不得改写），随后每行 `<ref>-<pin> <parttype>-<pinname> <type>`，最后 `)`。只写归属该新板的管脚。
3. 器件按分区表**恰好分配一次**：`union(new refs) == old refs`，`intersection == ∅`。跨板 ref 重号（LED/RP 等）按 `(旧板, ref)` 归属处理，保持其 board-qualified pin key 对应的网名不变。
4. 全局网可跨任意多块新板（背板同名汇流）；`$` 网不得拆分（整网的所有管脚必须在同一新板）。同一 `$` 名在不同旧板本就是不同网，允许在不同新板复用。
5. 新板的排针只写连接器块 + 其脚所在全局网；脚名/编号按 64 针表（1–4 GND、5–8 +5V、9–10 +VLED、11–64 信号）。连接器不会进入 DUT。
6. 被替换的旧板 `.txt` **不得**出现在合并目录里（新板是全新文档；旧板保留为只读参考，但必须排除）。未涉及板照原样复制。

生成后先跑离线门禁（见下），通过后才允许进入仿真链。

---

## 3. 离线等价性门禁（本任务可实际执行）

```bash
cd /d/Document/tempPrj/74Series-CNN
python -I tools/split_rebuild_20261126/verify_sim_equivalence.py \
  --split-dir <新分区 .txt 目录> \
  --replaced B04-2_CONV1 B04-3_CONV1 B06-1_CONV2 B06-2_CONV2 B06-3_CONV2 \
             B06-4_CONV2 B06-5_CONV2 B06-6_CONV2 B06-7_CONV2 B07-1_POOL2 \
             B08-1_FC1 B08-2_FC1 B08-3_FC1 B08-4_FC1 B08-5_FC1 B08-6_FC1 \
             B09-1_FC2 B09-2_FC2 B09-3_FC2 B09-4_FC2 B09-5_FC2 B09-6_FC2 \
             B10-1_ARGMAX B10-2_ARGMAX \
  --partition tools/split_rebuild_20261126/partitions/<分区>.json \
  --json-out tools/split_rebuild_20261126/reports/<组>_equivalence.json
```

- `PASS` + 退出码 0：每个 ref 的 parttype 与非连接器管脚→网名（板名归一化后）与黄金一致，且 `$` 网未跨新板拆分。
- `FAIL` + 退出码 1：按报告定位 `refs_missing` / `refs_added` / `refs_duplicated` / `parttype_changes` / `pins_missing` / `pins_added` / `pins_net_mismatched` / `split_local_nets`。
- `--include-passives` 可把 LED/Q/C/LED 链电阻也纳入逐脚比较（比 DUT 需要更严格；正常人工作不必）。
- `--partition` 同时支持简单映射与工程中 `partitions/*_partition.json` 的 `new_boards[].source/members` 结构。当前 `B04_2_3_partition.json` / `B06_partition.json` 是**规划草稿**：同一 U ref 被列进多个候选新板（共享器件尚未定案），因此 `--partition` 会报 `refs in >1 new board`；这是 planning 输入，不是最终 netlist 分区。生成 `.txt` 前必须把每个器件固定到一个新板。
- 自检（黄金目录应当 PASS）：
  `python -I tools/split_rebuild_20261126/verify_sim_equivalence.py --split-dir Simulation/eda_export/boards --replaced B06-1_CONV2`
  自检结果留存在 `tools/split_rebuild_20261126/reports/selfcheck_golden.json`。

离线还有一项“整体网表集合”检查（推荐在同目录用一次性 `python -I -c` 完成）：比较新目录重建模型的 `set(comps)`、`set(pins)`、`Counter(net names)`、局部变量网计数与黄金；等价性工具已覆盖前两项与逐脚网名，但纯新增无负载全局网需靠网集合/计数发现。

---

## 4. 16 向量回归的精确命令（在可运行 ModelSim 的环境）

⚠️ 当前环境有 `vsim.exe`（`C:/intelFPGA/18.0/modelsim_ase/win32aloem/vsim.exe`）但**本任务为离线禁止使用**；以下命令是给后续具备 EDA/仿真许可的环境执行的标准序列，本任务未运行。

### 4.1 历史命令原文

`74CNN-BRD_EDA_NETLIST_SIM_VERIFICATION_REPORT_2026-11-14.md` §6「复现入口」：

```
python eda_export/export_all_boards.py        # 需嘉立创EDA在桥接状态
python eda_export/merge_boards.py
python eda_export/compare_eda_vs_kicad.py
python eda_export/gen_eda_dut.py
cd Simulation/rtl_eda && vsim -c -voptargs=+acc tb_cnn74 -do "run -all; quit -f"
bash Simulation/rtl_eda/run_par_eda.sh 0 1 … 15
python Simulation/rtl/compare_par.py 0 … 15
```

`Simulation/final_sim_20261121/FINAL_SIM_REPORT.md` §1.1 执行链（数据来源为 47 板 EDA 在线工程）：

```
eda_export/export_all_boards.py → boards/*.txt (47/47)
eda_export/merge_boards.py       → merged_system.json
eda_export/gen_eda_dut.py        → rtl_eda/cnn74_top_eda.v (无 --eco)
```

实际 16 向量链（`run_numeric16.sh` + `verify_layers.py`）：

```bash
cd /d/Document/tempPrj/74Series-CNN/Simulation/final_sim_20261121
bash run_numeric16.sh          # 16 进程并行，sim_v0..sim_v15，WBASE=/…/weights/x28s/
python -I verify_layers.py     # 7 组输出逐字节 + argmax 分类
bash run_tb_cnn74.sh           # 可选：tb_cnn74 结构/握手
```

### 4.2 从新分区重建并回归（完整顺序）

```bash
cd /d/Document/tempPrj/74Series-CNN

# 0) 离线门禁（先做，见 §3；FAIL 则停止）

# 1) 在沙箱生成新 merged_system.json（不要在原位改黄金文件）
python -I -c "import sys,json;sys.path.insert(0,'Simulation/eda_export');import merge_boards as m;m.BOARDS='<新 .txt 目录>';m.OUT='tools/split_rebuild_20261126/baseline/merged_system_split.json';m.main()"

# 2) 复制生成链所需固定资源到沙箱（models_eda.v / tb_numeric.v / tb_cnn74.v /
#    init/ / net_name_map.json / tb_port_map.json / analysis/memories.csv），
#    把 gen_eda_dut.py 的 MERGED 指向 (1) 的输出、OUTDIR 指向沙箱 rtl_eda，
#    PROJ 仍指 D:/Document/tempPrj/74Series-CNN/Cache/CNN_74xx_System
python -I tools/split_rebuild_20261126/<沙箱>/gen_eda_dut_copy.py   # 或按上述路径改写后的副本

# 3) 生成 DUT 后先做静态对比（最强离线证据）
diff -u Simulation/rtl_eda/cnn74_top_eda.v <沙箱>/cnn74_top_eda.v
# 无输出 = 逐字节一致（历史两轮真硬件 DUT 即以此判定通过）

# 4) ModelSim 回归（仅在允许调用仿真器的环境）
cd tools/split_rebuild_20261126/<沙箱>/final_sim
bash run_numeric16.sh          # 需 PATH 含 /c/intelFPGA/18.0/modelsim_ase/win32aloem
python -I verify_layers.py     # 期望 ALL LAYERS BYTE-EXACT: True，16/16 PASS
bash run_tb_cnn74.sh           # 期望 TB RESULT: PASS，DONE=1 ERROR=0

# 5) 创建后（EDA 中生成新板并重新导出网表）再走一遍 §1→§4，确认与创建前一致
```

### 4.3 结果判读

| 证据 | 通过标准 |
|---|---|
| `verify_sim_equivalence.py` | `VERDICT: PASS`，退出码 0，所有 `FAIL` 行消失 |
| DUT 静态 diff | 逐字节无差异（若仅有 wire 顺序差异，需要人工确认连接等价） |
| `run_numeric16.log` / `sim_par_status.txt` | 16 行 `vK exit=0` |
| `tb16_verdicts.log` | 16 条 `VECTOR k: PASS`、`NUMERIC RESULT: 1/1 vectors pass, 0 total errors` |
| `verify_layers_16.log` | 每向量 INPUT/Conv1/Pool1/Conv2/Pool2/FC1/FC2 全 OK，末行 `ALL LAYERS BYTE-EXACT: True`，分类与 numpy ref 一致（黄金分类：0,1,2,3,4,5,6,7,0,8,8,8,9,8,9,8） |
| `rtl_eda/sim_cnn74.log`（或沙箱同名） | `DONE=1 ERROR=0`、`RESULT_VALID latched`、`TB RESULT: PASS` |

历史实测（`FINAL_SIM_REPORT.md` 2026-11-21）：916 逻辑器件、908 DUT 实例、3898 线、90 个上拉/串联；16/16 全层逐字节精确、分类 16/16；tb_cnn74 DONE 时刻 727.151313 ms，与上一轮逐字节相同的 DUT 一致。DUT 生成无 ERROR；`!! U400x/U1100x: no INIT (mem zeros)` 为 EEPROM 运行时装载的预期提示。

---

## 5. 当前环境的局限与替代证据

- `which vsim` 解析到 `/c/intelFPGA/18.0/modelsim_ase/win32aloem/vsim`（存在 `vsim.exe`，2016 版）。但本任务硬性离线：**不调用 vsim / vlog / vlib、不访问 localhost、不操作 EDA**，因此 16 向量回归在此无法实际运行。
- 可产生的离线等价证据（按强度递减）：
  1. `verify_sim_equivalence.py` PASS：parttype + 每条非连接器管脚→网名（板名归一化）+ `$` 网不拆分（最强结构证据）；
  2. 重建 `merged_system.json` 与黄金的 ref/pin/net 集合与计数比对（捕获纯新增无负载网）；
  3. 在沙箱生成新 DUT 并与黄金 `Simulation/rtl_eda/cnn74_top_eda.v` 做 `diff -u`（若逐字节相同，则现有 16 向量 PASS 结果对新分区必然成立——同一 Verilog 源、同一 TB、同一权重）；
  4. 引用历史回归日志作为“黄金 DUT 已通过”的证据（`Simulation/final_sim_20261121/verify_layers_16.log`、`tb16_verdicts.log`、`run_numeric16.log`）。
- 若静态 diff 不一致：先查 `net_name_map.json` 映射是否因新网名改变、`tb_port_map.json` 的 `G::` 端口网是否仍存在、局部 `$` 网是否被拆分；回到 §2 修正分区后重跑门禁，不得直接上仿真碰运气。

---

## 6. 特别注意的两个历史坑

1. 2026-11-14 曾因串联电阻把全局 `ADDR1` 与板内 `$4N2319` 短接形成 X 环，读回丢 bit1；生成器已按“网键含 `::` 且 `$` 开头”跳过这类电阻。拆分时不得把这类电阻跨板重连，也不得把 `$` 网改成全局网。
2. `net_name_map.json` 有 4313 条 `net key → KiCad 名` 映射；若重建后新增全局网没有映射，`ident()` 会退化为直接清洗网名，可能生成与黄金不同的 Verilog 标识符。保持网名原样即可保留映射命中。
