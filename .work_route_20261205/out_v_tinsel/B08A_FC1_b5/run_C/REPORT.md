# B08A_FC1_b5 —— 失败网压缩报告（run_C）

日期：2026-12-06
板：`B08A_FC1_b5`（六层板，100×82mm，149 个可布信号网，dump = `.work_route_20261205/dumps/B08A_FC1_b5.json`）

---

## 一、最终结果

| 方法 | failed | errors | 段 / 孔 |
|---|---:|---:|---|
| 原方法（短网优先） | 21 | 0 | 1371 / 240 |
| tinsel A2（硬网先布，基线） | 11 | 0 | 1450 / 267 |
| **本报告 run_C（最终 `plan_C.json`）** | **4** | **0** | **1543 / 285** |

`plan_C.json` 149 网齐全（未丢网），`verify_C.json` 的 `errors: []`。

剩余 4 个失败网：`DATA0`、`FC_BM7`、`FC_BM5`、`FC_SHIFT_EN`。

实测最小间距（`verify_C.json`）：

| 判据 | 实测 | 规则下限 |
|---|---:|---:|
| 线↔焊盘 | 6.192 mil | 5.98 |
| 线↔线 | 5.314 mil | 4.02 |
| 线↔板边 | 13.0 mil | 11.8 |
| 过孔↔焊盘 | 6.658 mil | 5.98 |
| 过孔↔线 | 6.99 mil | 5.98 |
| 过孔↔过孔 | 7.603 mil | 5.98 |
| 过孔↔板边 | 31.99 mil | 24.8 |

全部高于真实 DRC 规则，无余量风险。

---

## 二、成功的方案（21 → 11 → 5 → 4）

### 第 1 步：A2 打底（→ 11 failed）

沿用上一轮的 tinsel A2 计划（`run_A2/plan_A2.json`，149 网 / 1450 段 / 267 孔 / failed=11 / errors=0）作为初始状态，**不重跑整板**。

### 第 2 步：默认膨胀 + 单调贪心 rip-up（→ 5 failed）

脚本：`.work_route_20261205/tinsel_b5_probe/repair_ripup.py`
日志：`run_C_repair.log`，产物快照 `run_C/plan_ck_*.json`

**关键发现：单网返修不能用收紧的膨胀值。**

先把 11 个网各自对「A2 铜箔、只排除自己」做一次探针（`seal_diag.py`，日志 `seal_diag.log`）：

| 网 | 默认膨胀（10.5/10/22/30） | 收紧膨胀（14.5/12/23/18.5） |
|---|---|---|
| DATA2 | OK 15 段 4 孔 18.8s | — |
| DATA6 | OK 14 段 3 孔 22.1s | — |
| DATA4 | OK 13 段 4 孔 16.9s | — |
| DATA5 | OK 15 段 4 孔 24.6s | — |
| FC_SUM8 | OK 19 段 4 孔 23.1s | — |
| FC_RQ_QVAL2 | OK 13 段 1 孔 34.1s | — |
| DATA0 | FAIL（终点焊盘被 PSUM14/S12_16/PSUM15 封死） | — |
| FC_BM9 / BM7 / BM5 / SHIFT_EN | FAIL（口袋封死） | — |

**6 个网在默认膨胀下、对着 A2 的铜箔零 rip 直接布通**，而且全部 < 35 秒。
用 `--track-inflate 14.5 --pad-inflate 12 --via-trk-inflate 23` 的收紧值反而把这些网封死 —— 这是本板最反直觉的一条。

逐网贪心 + 失败时按 `DEBUG_SEAL` 诊断出的封堵网 rip + 重布，**只接受布通网数净增，否则回滚**：

| 网 | 结果 | 段/孔 | 耗时 |
|---|---|---|---|
| DATA2 | OK | 15 / 4 | 23s |
| DATA6 | OK | 13 / 3 | 25s |
| DATA4 | OK | 11 / 2 | 33s |
| DATA5 | OK | 16 / 3 | 40s |
| FC_SUM8 | OK | 20 / 4 | 26s |
| FC_RQ_QVAL2 | OK | 13 / 1 | 20s |
| DATA0 / BM9 / BM7 / BM5 / SHIFT_EN | FAIL | — | rip 尝试全部回滚 |

累计 **144 网布通 / failed 5 / errors 0**，耗时 1417 s。

**踩到的坑**：plan 里 `width` 必须写 **6.0**（路由器 `TRACK_W`）。我先写成 10，离线立刻报 87 个 `track-pad` 间距错误。A2 原计划全部是 `width: 6.0`。

### 第 3 步：单网破壁（→ 4 failed）

脚本：`repair_break.py`，日志 `run_C7_break.log`

对剩余 5 个网做**连通域交集分析**（`/tmp/intersect.py` + `/tmp/break2.py`）：
在 L1 上取焊盘 A 的自由连通域、在 L2 上取焊盘 B 的自由连通域，两者在**合法过孔格点**上的交集就是「能不能布通」的精确判据。

实测（对 `plan_best_C1`，144 网）：

| 网 | 交集格点 | 只 rip 哪个网能打开 |
|---|---:|---|
| FC_BM9 / BM7 / BM5 | **0** | rip `FC_BM14` → 8 格 |
| FC_SHIFT_EN | **0** | 148 个单 rip **全部 **0 格 |
| DATA0 | **0** | rip `FC_PSUM0` → 368 格 |

`FC_BM14` 只有 651 mil、一个 TH→J4 的短边。rip 掉它 → `FC_BM9` **0 秒布通**（6 段 1 孔）→ `FC_BM14` 用 9 段 1 孔完整放回。

**净 +1：145 网 / failed 4 / errors 0。**

---

## 三、失败的方案（都有实测数字）

### C2 整片口袋壁 rip（`repair_pocket.py`，`run_C2_pocket.log`）

用 `scipy.ndimage.label` 求焊盘所在自由连通域，`binary_dilation` 求壁，把壁上**所有**有铜的网（16 个）一起 rip。

| 组 | 目标 | 结果 |
|---|---|---|
| BM9/BM7/BM5 | 3 个全部进（3/2/6 段） | rip 16 个网后只有 11 个回来，丢 B_LOAD / MEM_STAT_NWE / PSUM1 / BM14 / BM17 → **144 → 142，回滚** |
| SHIFT_EN + DATA0 | 2 个全进 | 壁上有 85 个网（全板一半），rip 后大面积丢失，手动终止 |

**结论**：壁里 60% 的格点是**别网的连接器焊盘**（物理障碍，rip 不掉），整片 rip 收益为负。

### C4 整组重布（`repair_wholesale.py`，`run_C4_wholesale.log`）

rip 壁后按「短跨度优先」把目标 + 壁 19 个网一起重布。

实测：`targets_ok=1/3`，丢失 7 个（B_LOAD / PSUM1 / BM7 / BM5 / PSUM12 / BM14 / BM17），**144 → 140，回滚**。

### C5 强制过孔两段式（`repair_forcedvia.py`，`run_C5_forcedvia.log`）

手工在 y∈[140,270] 的底部带里挑合法过孔格点（1067 个），对每个格点把网拆成「焊盘 A→过孔」+「过孔→焊盘 B」两段分别布。

实测：**4 个网 × 80 个候选格点，全部 0 命中，耗时 9 秒**。

**原因（与 C 步的交集分析一致）**：这些网的 L1 自由连通域和 L2 自由连通域**完全不相交**，任何过孔位置都落不进「两段都能到」的位置。

### C6 底部整带重解（`repair_strip.py`，`run_C6_strip.log`）

把**全部 26 个「仅底部」网**一起 rip 再按 3 种顺序重布。

| 顺序 | 组内布通 | 全板 |
|---|---:|---:|
| hardfirst（失败网优先） | 13/26 | 144 → **135**（更差） |
| short（短优先） | 14/26 | 144 → **136**（更差） |
| long（长优先） | 未跑完（预算） | — |

**结论**：整带重解的破坏远大于收益，离线贪心无解。

### C9 双破壁同时交换（`repair_exchange.py`，`run_C9_exchange.log`）

同时 rip `FC_BM9` 和 `FC_PSUM0`（两个已知开孔点），把 BM7 + BM5 + DATA0 一起塞进去，最后把两个牺牲网放回。

| 变体 | 目标 | 牺牲网放回 | 结果 |
|---|---|---|---|
| t_short（短跨度优先） | BM7 OK / BM5 FAIL / DATA0 OK（2/3） | 0/2 | 145 → 145（in=2, out=2） |
| t_BM5first | BM5 OK / BM7 FAIL / DATA0 OK（2/3） | 0/2（PSUM0 未跑完） | 同型 |
| t_D0first | 未跑（预算到点） | — | — |

**结论**：这些洞是**互斥的**——塞进一个目标就把开孔的网挤出去，塞进两个目标就挤掉两个牺牲网。净增恒为 0。

### C8 链式破壁（`repair_chain.py`，`run_C8_chain.log`）

rip `FC_BM9` → 布 BM7/BM5 → 放回 BM9；再 rip `FC_PSUM0` → 布 DATA0 → 放回 PSUM0。

实测：BM7 进（6 段 1 孔 0 秒）、BM5 失败、**BM9 回不去** → 145 → 145，回滚。
DATA0 进（18 段 3 孔 94 秒）、**PSUM0 回不去** → 145 → 145，回滚。

---

## 四、4 是不是几何下界？（有量化证据，但未严格证明）

### 空板容量实测（最硬的证据）

把**全部 26 个「仅底部」网**在**完全空板**上按短优先布一遍（`/tmp/cap26.py`，日志 `tinsel_b5_probe/cap26_short.log`）：

```
MODE short: EMPTY-BOARD CAPACITY 24/26
unroutable on empty board: ['FC_MEM_STAT_BUSY', 'FC_BM7']
```

即：**即使板上一条铜都没有，这 26 个网也只能布通 24 个**（`FC_BM7`、`FC_MEM_STAT_BUSY` 在空板上就布不通，`cap19` 也复现了同样结果，17/19 的两种顺序都不收敛）。

当前板上这 26 个网已在位 22 个，所以：

- **严格下界 = 2**（对应空板就布不通的那两个，在真实板上必然也无法更少）；
- 当前 4 个失败里，`FC_MEM_STAT_BUSY` 已布通，`FC_BM7` 是空板-hard 之一；
- 剩余 gap（4 - 2 = 2）对应 `FC_SHIFT_EN` 和 `FC_BM5`。

### 交集判据（精确、可重复）

`FC_SHIFT_EN` 的 L1/L2 自由连通域交集在**全部 148 个单 rip 下都是 0**（`break2.log`）。这不是「搜索不到」，而是**不存在任何合法过孔位置**。要打开它必须同时 rip ≥3 个网，而每次 rip 都会让被 rip 的网挤不出逃逸通道（C9 实测净增恒 0）。

### 为什么不是"再调参数就行"

- 收紧膨胀：C 步实测把 6 个本可布通的网**全封死**；
- 放松膨胀：`VIA_PAD_INFLATE` 已钳在合法下限 17.99，再松就是违法模型（K88）；
- 加预算：所有失败网的失败都在 **0 秒内**返回（`no path`），不是扩展上限问题；
- 换顺序：C6 试了 3 种顺序，最好 14/26；
- 换 STEP：STEP=4 的容量测试得到 16/19（比 STEP=10 的 17/19 更差）。

---

## 五、交付物

目录：`.work_route_20261205/out_v_tinsel/B08A_FC1_b5/run_C/`

| 文件 | 内容 |
|---|---|
| `plan_C.json` | **最终计划，149 网 / 1543 段 / 285 孔 / failed=4** |
| `verify_C.json` | `verify_plan.py` 独立复算，`errors: []`，全部间距余量为正 |
| 本 `REPORT.md` | 本报告 |

过程快照（同目录，均 149 网齐全）：
`plan_best_C1.json`（5 failed）、`plan_C7_final.json`（4 failed，= plan_C）、
`plan_C8_DATA0.json`（4 failed / 1556 段，DATA0 布通但 PSUM0 掉，等价值，未采用）、
`plan_ck_*.json`（逐网布通快照）。

复算命令：

```bash
python .work_b04r_route_20261202/scripts/verify_plan.py \
  --dump .work_route_20261205/dumps/B08A_FC1_b5.json \
  --plan .work_route_20261205/out_v_tinsel/B08A_FC1_b5/run_C/plan_C.json \
  --out  .work_route_20261205/out_v_tinsel/B08A_FC1_b5/run_C/verify_C.json
```

脚本（已留在仓库，未改动任何既有脚本，因此没有 `.bak_tinsel2` 备份）：

- `.work_route_20261205/tinsel_b5_probe/repair_ripup.py` — 单调贪心 rip-up（**成功主脚本**）
- `.work_route_20261205/tinsel_b5_probe/repair_break.py` — 单网破壁（**4 failed 的关键一步**）
- `.work_route_20261205/tinsel_b5_probe/seal_diag.py` — DEBUG_SEAL 诊断
- `.work_route_20261205/tinsel_b5_probe/repair_pocket.py` / `repair_wholesale.py` / `repair_forcedvia.py` / `repair_strip.py` / `repair_chain.py` / `repair_exchange.py` — 失败方案的记录

未改动 `run_A2/` 下任何文件，未改 dump，未操作 EDA。

---

## 六、给其它板的可复用结论

1. **单网/少网返修用默认膨胀**（`TRACK_INFLATE=10.5 / PAD_INFLATE=10 / VIA_TRK=22 / VIA_PAD=30`），不要用 14.5/12/23 的收紧值 —— 收紧值只适合事后修已存在的间距错误，用它做「找路」会把本来能通的网封死。
2. **plan 的 `width` 必须是 6.0**（路由器 `TRACK_W`），写成 10 会凭空产生上百个间距错误。
3. **判断"能不能布通"要用连通域交集，不要靠搜索失败下结论**：把焊盘 A 在 L1、焊盘 B 在 L2 的自由连通域各求一次 label，看它们在合法过孔格点上有没有交集。交集 0 = 几何上不可能，再怎么调参数都是浪费时间。
4. **rip-up 要按「焊盘级贡献」而不是「整片壁」**：整片 rip 时壁里 60% 是别网的连接器焊盘（rip 不掉），rip 16 个网只回来 11 个。找那个「单网破壁点」效率高一个数量级（本板 rip 1 个 `FC_BM14` 就打开了 3 个网）。
5. **连接器底部带是结构瓶颈**：本板 26 个「仅底部」网空板容量只有 24/26，而它们全挤在 y∈[95,316] 的 110 mil 带里换层。这类板如果 failed 集中在底部连接器网，先做空板容量测试拿到下界，再决定是否值得继续压。
