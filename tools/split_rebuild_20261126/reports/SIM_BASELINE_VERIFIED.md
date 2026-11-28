# 联合仿真基线已验证（2026-11-28 05:00）

## 结论：仿真环境完全可用

| 项 | 结果 |
|---|---|
| ModelSim | **可用** — `vsim 10.5b ALTERA STARTER EDITION 2016.10` |
| 路径 | `C:/intelFPGA/18.0/modelsim_ase/win32aloem/` |
| 黄金 DUT 编译 | **0 错误**（`cnn74_top_eda.v` 473 KB + `models_eda.v` + `tb_numeric.v`）|
| 单向量仿真 | **`VECTOR 0: PASS`**，`NUMERIC RESULT: 1/1 vectors pass, 0 total errors` |
| 耗时 | 约 5 分钟/向量（16 向量并行约 5-10 分钟）|

## 可用资源

| 资源 | 位置 |
|---|---|
| 黄金 DUT | `Simulation/final_sim_20261121/rtl_eda/cnn74_top_eda.v` |
| 器件模型 | `Simulation/final_sim_20261121/rtl_eda/models_eda.v` |
| 16 向量 TB | `Simulation/final_sim_20261121/rtl_eda/tb_numeric.v` |
| 结构 TB | `Simulation/final_sim_20261121/rtl_eda/tb_cnn74.v` |
| 权重 | `weights/x28s/*.hex` |
| 存储器初值 | `Simulation/final_sim_20261121/rtl_eda/init/` |
| 16 向量脚本 | `Simulation/final_sim_20261121/run_numeric16.sh` |
| 逐层比对 | `Simulation/final_sim_20261121/verify_layers.py` |
| 网名映射 | `Simulation/eda_export/net_name_map.json`（4313 条）|
| 端口映射 | `Simulation/eda_export/tb_port_map.json` |
| 47 板黄金网表 | `Simulation/eda_export/boards/*.txt` |
| 合并工具 | `Simulation/eda_export/merge_boards.py` |
| DUT 生成器 | `Simulation/eda_export/gen_eda_dut.py` |

## 验收判据（来自 SIM_PROTOCOL.md §4.3）

| 证据 | 通过标准 |
|---|---|
| `verify_sim_equivalence.py` | VERDICT: PASS，退出码 0 |
| DUT 静态 diff | 与黄金 `cnn74_top_eda.v` 逐字节一致 |
| `run_numeric16.sh` | 16 行 `vK exit=0` |
| `tb16_verdicts.log` | 16 条 `VECTOR k: PASS` |
| `verify_layers_16.log` | `ALL LAYERS BYTE-EXACT: True`，分类 `0,1,2,3,4,5,6,7,0,8,8,8,9,8,9,8` |
| `tb_cnn74` | `DONE=1 ERROR=0`，`TB RESULT: PASS` |

## 复现命令

```bash
export PATH="/c/intelFPGA/18.0/modelsim_ase/win32aloem:$PATH"
cd D:/Document/tempPrj/74Series-CNN/Simulation/final_sim_20261121
bash run_numeric16.sh
python -I verify_layers.py
```

## 关键约束（SIM_PROTOCOL.md §1）

1. **全局网名逐字不可改** — `G::name` 决定 Verilog 线名，改了会破坏 TB 的 `dut.<name>` 分层探针
2. **`$` 网不得跨板拆分** — `$` 网按板隔离（`<board>::$name`），拆到两板会变成两条独立网，功能必坏
3. **连接器被 DUT 跳过** — `ref.startswith("J")` / `"CONN" in parttype` 都跳过，所以新增 64 针连接器不影响 DUT
4. **连接器不得引入新全局网名** — 否则 `nets` 多一条键，改变生成的 wire 列表
