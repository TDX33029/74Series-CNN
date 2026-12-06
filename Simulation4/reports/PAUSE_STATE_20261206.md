# 暂停点状态（2026-12-06 16:02）

用户指令：暂停仿真，等待恢复。

## 1. 已完成并可独立复核的结论

**向量 0-7 全部数字正确。** 判据双轨，均由主控脚本现场重跑，不采信自报：

| 判据 | 工具 | 结果 |
|---|---|---|
| 七层输出对 11-21 金标准逐字节比对 | `work/cmp_layers.py` | **8/8 向量，56 层全 0 差异** |
| 七阶段时间戳对金标准逐 ns 比对 | `work/cmp_timing.py` | **8/8 向量，56 个时间戳全 +0** |
| argmax 与 numpy 参考 | 测试台自带 | 0..7 全部 `argmax_got == argmax_exp`，`logits_match=yes` |
| 仿真器错误数 | ModelSim | `Errors: 0`，耗时 52 分 14 秒 |

时间戳逐 ns 相同是比 logits 更强的证据：说明每个时钟周期的 delta 周期数都一致，
不只是最终结果对。

原始日志：`Simulation4/sim_v1_8/sim_v1_8.log`

## 2. 向量 8-15 的状态：未验证，不是失败

- 第一次尝试 **无效**：目录缺 `init/`（状态机 ROM），输入写不进存储器，
  `INPUT nonzero=0`、`MAC pulses=0`，全部输出为零。
  这不是电路问题，是我建目录时漏拷。
- 已修复（`init/` 12 个文件齐备，编译 `Errors: 0`），第二批重新启动后
  **在向量 8 的 C1 阶段被用户要求暂停**，没有跑完，因此**没有任何结论**。

## 3. 同时修复的一个判据缺陷（重要）

`cmp_layers.py` 原逻辑：参考文件不存在时 `continue`，最后仍打印
"ALL LAYERS PASS"。**缺金标准会被当成通过** —— 这正是 8-15 那批假结果的来源。

已改为：无参考 ⇒ 记 `UNVERIFIED`，不计入通过，退出码非 0。
实测验证：`sim_v9_16 +vfirst=8` 现在正确输出
`0/1 vectors all-layers exact (1 vector(s) UNVERIFIED)`；
正常批次仍为 `8/8 exact`。

## 4. 恢复时怎么继续

```bash
cd Simulation4/sim_v9_16
# 目录已就绪（init/ 12 个文件 + run.tcl + work/ 已编译）
# 严格单实例启动（K131）：
powershell -NoProfile -Command "Start-Process -FilePath 'C:\intelFPGA\18.0\modelsim_ase\win32aloem\vsim.exe' \
  -ArgumentList '-c','-voptargs=+acc','work.tb_numeric','+nvec=8','+vfirst=8', \
               '+wbase=D:/Document/tempPrj/74Series-CNN/weights/x28s/','-do','run.tcl' \
  -WorkingDirectory 'D:\Document\tempPrj\74Series-CNN\Simulation4\sim_v9_16' \
  -RedirectStandardOutput '...\sim_v9_16.log' -RedirectStandardError '...\sim_v9_16.err' -NoNewWindow"
```

**必须知道的一点**：11-21 金标准只有 `dump_*_0..7.hex`，
**向量 8-15 没有金标准可比**。所以 8-15 的可验证判据只有：
1. 测试台自带的 `argmax_got == argmax_exp` 与 `logits_match`
2. `weights/x28s/vectors/logit_8..15.hex`（numpy 参考 logits）存在，可新增一个
   "logits 对 numpy 参考" 的独立比对器来补上这个缺口

第 2 条在恢复后应先做，否则 8-15 只能靠测试台自报。

## 5. 当前进程状态

`vsim / vsimk / vish` 全部为 0，无残留进程，无后台等待任务。

---

## 6. 暂停期间新发现的两件事（2026-12-06 16:10）

### 6.1 向量 8 的参考数据整份是零 —— 它本来就无法验证

`weights/x28s/vectors/` 里 v8 的全部七个文件都是全零：

| 文件 | 行数 | 非零行 |
|---|---:|---:|
| img_8.hex | 784 | **0** |
| exp_c1_8.hex | 4608 | **0** |
| exp_p1_8.hex | 1152 | **0** |
| exp_c2_8.hex | 1600 | **0** |
| exp_p2_8.hex | 400 | **0** |
| exp_fc1_8.hex | 32 | **0** |
| logit_8.hex | 10 | **0** |

其余 15 个向量的对应文件全部非零。所以 v8 的
`argmax_exp=0 argmax_got=0 logits_match=yes` 是**两个零互相比对**，没有验证意义。

**结论：向量 8 是测试数据缺陷，不是电路问题。** 如果必须覆盖 16 个向量，
需要重新生成 v8 的 numpy 参考；否则有效覆盖面是 **15 个向量**。

### 6.2 新增两个独立工具（都已实测，不依赖测试台自报）

| 工具 | 作用 | 实测 |
|---|---|---|
| `work/check_vectors.py` | 跑前数据体检：任一参考文件全零 ⇒ 标 `unusable` | 15/16 可用，v8 标红 |
| `work/cmp_logits.py` | FC2 logits 对 numpy 参考 `logit_v.hex` 逐字比对 + argmax | 用已通过的 v1_8 批次验证：**v0-v7 全部 10/10 精确** |

`cmp_logits.py` 是向量 8-15 的**唯一独立判据**（因为金标准只覆盖 0-7）。
它已经用 v0-v7 做过交叉验证：在已有逐层金标准的前提下，
「logits 对 numpy」和「逐层对金标准」同时 PASS —— 两条独立证据互相印证。

## 7. 恢复后的最短路径

```bash
# 1. 数据体检（秒级）
python Simulation4/work/check_vectors.py

# 2. 只跑有效向量 9-15（v8 无参考，跳过）
#    sim_v9_16 目录已就绪：init/ 12 个文件 + work/ 已编译
#    启动时改 +vfirst=9 +nvec=7

# 3. 双判据验收
python Simulation4/work/cmp_logits.py Simulation4/sim_v9_16 +vfirst=9 +nvec=7
```

**注意**：`+nvec` 在测试台里有 `if (nvec > 8) nvec = 8;` 的钳位，
所以 nvec=7 是安全的。
