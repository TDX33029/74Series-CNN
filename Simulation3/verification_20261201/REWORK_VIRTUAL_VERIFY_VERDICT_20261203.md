# 返工方案虚拟预验证报告（7 块）

> 时间：2026-12-03
> 依据：`VERIFY_REWORK_PLAN_REQUEST_20261203.md`
> 对象：`DISPATCH_REWORK_FINAL_20261203.md`
> **本轮全程只读：未动 EDA、未搬连接器、未写板、未清铜。**
> 证据目录：`Simulation3/verification_20261201/rework_verify/`

---

# 一、总判定

**方案在虚拟目标上 PASS，可以进入实物返工。**

有一处方案文字需要补，一处验证边界必须记住，均不阻断。

| 判据（请求文件 §三） | 结果 |
|---|---|
| 1. 目标 manifest 与 §1 完全一致 | ✅ 7/7 一致 |
| 2. 板级几何 60/60、≤0.05 mil、无重叠 | ✅ 全 PASS |
| 3. main 40/40、alt 33/40、alt_invalid_with_real_nets=0 | ✅ 40 / 33 / 0 |
| 4. 5 块搬连接器板 comps/pins/nets 不变；受影响网精确 | ✅ 51/51/99/3/52 |
| 5. B10 只改九网、SPARE 清零、64p 脚位正确、无多驱动 | ✅ 22 处改名，脚位 9/9 |
| 6. 16 向量 PASS，argmax 符合预期 | ✅ 16/16 PASS，Errors 0 |

---

# 二、第 1 步：基线冻结

7 块板返工前状态（`REWORK_BASELINE_20261203.json`）：

```
板                 comps  nets  pins  netlist_sha256(前16)
B05A-1_POOL1        114   221   626   bafe3300e59d0455   J3 L2 235.3460  J4 L2 3052.7620
B07A-1_POOL2        114   221   626   0531eb6a363069e0   J3 L2 235.3460  J4 L2 3052.7620
B08A-1_FC1          100   206   564   b566dc72bc174a07   J3 L2 235.3460  J4 L2 3052.7620
B09A-12_FC2          99   209   558   fc692fa03b34ce0b   J1 L1 2993.0000 J2 L1 175.5845
B10A-1_ARGMAX       121   228   527   c39f3a92399c7b5a   J3 L2 235.3465  J4 L2 3052.7620
B10A-2_ARGMAX        55   203   606   e3edc6be07b122fb   J1 L1 2993  J2 L2 3052.762  J3 L1 175.5845  J4 L2 235.3465
B10A-3_ARGMAX        91   197   619   a31b1fe2069a5e84   J1 L1 2993  J2 L2 3052.762  J3 L1 175.5840  J4 L2 235.3465
```

所有连接器 `rotation=0`，各 60 焊盘。这些是**改前基线**，不用来判断方案 FAIL。

---

# 三、第 2 / 3 步：目标 manifest 与板级几何

## 3.1 目标与 §1 逐项一致

| 板 | 目标 | 核对 |
|---|---|---|
| B05A-1 / B07A-1 / B08A-1 / B10A-1 | `J3`→L1 `175.5845`；`J4`→L2 `235.3465` | ✅ |
| B09A-12 | `J1` 不动 L1 `2993.0000`；`J2`→L2 `3052.7620` | ✅ |
| B10A-2 | 连接器几何不动；`J3.50~58` 九网 | ✅ |
| B10A-3 | 连接器几何不动；`J1.50~58` 九网 → 64p `J20901` | ✅ |

焊盘行坐标（焊盘 y 只由边决定，与层无关）：

```
BOT 边 padY = [95.2, 315.7]        TOP 边 padY = [2912.6, 3133.1]
BOT L1: pin1 在下行(95.2)          BOT L2: pin1 在上行(315.7)
TOP L1: pin1 在下行(2912.6)        TOP L2: pin1 在上行(3133.1)
```

## 3.2 板级几何结果（`REWORK_TARGET_GEOMETRY_20261203.json`）

```
板                焊盘60/60  同层连接器对重叠  与其它器件重叠
B05A-1_POOL1        True           0               0
B07A-1_POOL2        True           0               0
B08A-1_FC1          True           0               0
B10A-1_ARGMAX       True           0               0
B09A-12_FC2         True           0               0
B10A-2_ARGMAX       True           0               0
B10A-3_ARGMAX       True           0               0
```

**搬位顺序约束已确认**：B05A-1/B07A-1/B08A-1/B10A-1 的 `J3` 现状 `L2@235.3460`，与 `J4` 目标 `L2@235.3465` 仅差 **0.0005 mil** —— 必须先 `J3→L1`，再 `J4→L2`，反序会物理重叠。方案 §开头已写明，正确。

B09A-12 的 `J1` 保持 L1@2993 不动，只搬 `J2`，符合 §3 第 5 条。

---

# 四、第 4 步：接缝虚拟审计

## 4.1 变换规则（本轮的关键修正）

40 道接缝的跨板配对必须按**层关系**选变换，不是统一一种：

```
同层（L1↔L1 或 L2↔L2）  →  恒定 dy 平移
异层（L1↔L2）            →  y' = BOARD_H − y        ★
```

`BOARD_H = 3228.3465`。**不是 `y' = 2*ya − y`** —— 我最初用了后者，
两道异层接缝的焊盘交集是 **0**；改成 `H−y` 后是 **60/60**。

## 4.2 结果（`REWORK_TARGET_SEAM_AUDIT_20261203.json`）

```
main_valid                 = 40/40     期望 40   ✅
alt_valid                  = 33/40     期望 33   ✅
alt_invalid_with_real_nets = 0         期望 0    ✅
alt_invalid_zero_nets      = 7         期望 7    ✅
```

7 道 alt 无效但**零实网**的接缝（预期内，顶对顶 / 底对底，两侧该通道都没有真实信号）：

```
B05A-3 → B05A-4     BOT/BOT
B06A-1 → B06A-2     TOP/TOP
B06A-9 → B06A-10    BOT/BOT
B07A-3 → B07A-4     BOT/BOT
B08A-11 → B08A-12   BOT/BOT
B09A-1 → B09A-2     TOP/TOP
B10A-3 → B10A-4     BOT/BOT
```

## 4.3 5 道预期新增有效的接缝

`B05A-1→2`、`B07A-1→2`、`B08A-1→2`、`B09A-11→12`、`B10A-1→2` —— 全部进入 main 40/40。

4 道带实网的旧无效边全部归零：`B05A-1→2`(1/1)、`B07A-1→2`(1/1)、`B08A-1→2`(49/49)、`B09A-11→12`(3/3)。

---

# 五、第 5 步：网表 diff

## 5.1 五块搬连接器的板：comps/pins/nets 不变

搬连接器只改坐标/层，**不改任何引脚的网络归属**，所以这 5 块的目标网表与当前逐项相等。

| 板 | comps | nets | pins | 受影响实网 | 期望 | 判定 |
|---|---:|---:|---:|---:|---:|---|
| B05A-1_POOL1 | 114 | 221 | 626 | 51 | 51 | ✅ |
| B07A-1_POOL2 | 114 | 221 | 626 | 51 | 51 | ✅ |
| B08A-1_FC1 | 100 | 206 | 564 | 99 | 99 | ✅ |
| B09A-12_FC2 | 99 | 209 | 558 | 3 | 3 | ✅ |
| B10A-1_ARGMAX | 121 | 228 | 527 | **50 现有 + 2 新建 = 52** | 52 | ✅ |

`B10A-1` 的 52 = `J3` 50 根**重布** + `J4` 2 根**新建**（`J4.50/51` 现在是 `SPARE_50/51`，干净可用）。

## 5.2 逐网核对

```
B05A-1.J4.11 = RESET_N   ↔  B05A-2.J2.11 = RESET_N    ✅
B07A-1.J4.11 = RESET_N   ↔  B07A-2.J2.11 = RESET_N    ✅
B08A-1  J3 实网 50 + J4 实网 49 = 99                   ✅
B09A-12 J2 实网 = FC2_ACC9 / FC2_BUSY_N / RESET_N      ✅
B10A-1  J3 实网 50, J4 实网 0 (+2 新建)                ✅
```

## 5.3 B10 九网

### ⚠️ 方案 §五 少写了一步（需补，不阻断）

方案写 `B10A-2` 走线「`J2.50/51` → `J3.57/58`：2 根」，但 `J2.50/51` 现在是 `SPARE_50/51`，
**必须先改名成 `RESULT_IN2/RESULT_IN3`**，否则这两根线没有源。同理 `B10A-1.J4.50/51`。

实际改名总数是 **22 处**，不是表面上的 9+9：

| 板 | 改名处数 | 内容 |
|---|---:|---|
| B10A-1_ARGMAX | 2 | `J4.50/51`: SPARE → RESULT_IN2/IN3 |
| B10A-2_ARGMAX | **11** | `J2.50/51`: SPARE → RESULT_IN2/IN3（2）+ `J3.50~58`: SPARE → 九网（9） |
| B10A-3_ARGMAX | 9 | `J1.50~58`: SPARE → 九网（9） |

建议在派发文件 §五 补一句：
> `B10A-1.J4.50/51` 和 `B10A-2.J2.50/51` 需先从 `SPARE_50/51` 改名为 `RESULT_IN2/RESULT_IN3`，
> 共 4 处额外改名，方案总改动 22 处。

### 其他核对

```
B10A-3 的 64p J20901 九网脚位 9/9 正确：
  RESET_N .39  ARGMAX_DONE .26  ARGMAX_BUSY_N .25  SCORE_RD .57
  SCORE_ADDR3/4/5 .47/48/49   RESULT_IN2/3 .42/43         ✅
九网在改前都不是 SPARE（B10A-2 的 7 根已在 J1，B10A-3 的 9 根已在 J20901） ✅
无同一网多驱动 ✅
```

---

# 六、第 6 步：16 向量仿真

## 6.1 做法

```
输入模型：current_full_compat_patch2.json
          → 虚拟返工版 current_full_compat_patch2_VIRTUAL_REWORK.json（22 处改名）
DUT：用官方 gen_current_dut.py 经 CNN74_MERGED 重生成，未手改任何 .v / .json
仿真：ModelSim ASE 18.0，三段 vfirst/nvec = 0/8、8/4、12/4
```

## 6.2 结果：16/16 PASS

```
段        argmax_exp → argmax_got                      TB RESULT  Errors
0..7      0,1,2,3,4,5,6,7 → 0,1,2,3,4,5,6,7  全 logits_match=yes   PASS       0
8..11     0,8,8,8         → 0,8,8,8          全 logits_match=yes   PASS       0
12..15    9,8,9,8         → 9,8,9,8          全 logits_match=yes   PASS       0
```

与 `SIMULATION_AUDIT_HANDBOOK` §3.4 的期望序列逐项一致。`Warnings: 974` 是既有模型端口告警，不是错误。

日志：`REWORK_TARGET_SIM_20261203.log` + `Simulation3/sim_current/rtl_eda/review_sim_v0_7.log`
/ `review_sim_v8_11.log` / `review_sim_v12_15.log`。

## 6.3 🚨 必须说清的边界：16 向量检验不到连接器

DUT 生成器把**全部连接器 skip**（`skipped: conn: 35`），网是按**名字全局合并**的。
我做了严格 A/B 对照：

```
返工前网表 → DUT_BEFORE_patch2.v   sha256 1772f64c2422212bf2ff8da8cfb65d32a56df2243570a6b1b05d254c58b9a563
返工后网表 → DUT_AFTER_virtual.v   sha256 1772f64c2422212bf2ff8da8cfb65d32a56df2243570a6b1b05d254c58b9a563
                                    → 字节级完全一致
```

即：**这次 16 向量 PASS，说明的是「22 处改名没有破坏逻辑网表」，
不是「连接器搬位后接缝通了」。** 接缝成立与否，只能由第 3、4 步的焊盘级几何审计回答。

（另注：第一次生成时 DUT 曾有 1 行差异，是 `FC2_REQ_BUSY` 与
`B09_S17_FC2/FC_RQ_BUSY1` 的 ident 冲突后缀 `_2` 归属翻转 —— 原因是我重建 nets 时改变了
字典顺序。改为保序后归零。这属于工具副作用，与方案无关。）

---

# 七、结论与下一步

## 7.1 结论

```
方案在虚拟目标上 PASS。

- 基线：返工前 7 块实测已冻结（REWORK_BASELINE_20261203.json）。
- 目标：J3/J4/J2 目标位置与 §1 一致。
- 板级几何：60/60，无重叠。
- 接缝：main 40/40；alt 33/40；alt_invalid_with_real_nets=0。
- 网表：5 块搬连接器板 comps/pins/nets 不变；
       受影响网 51/51/99/3/52 对；
       B10 九网补接正确（22 处改名，非 18）。
- 16 向量：16/16 PASS，argmax 0-7 / 0,8,8,8 / 9,8,9,8 全对，Errors 0。
- 边界：以上是虚拟目标验证，不代表实物 DRC/机械/背板/电源已通过。
- 下一步：允许进入实物返工。
```

## 7.2 派发前建议补的两句（不阻断）

1. §五 补 `B10A-1.J4.50/51` + `B10A-2.J2.50/51` 共 4 处 SPARE→RESULT_IN2/IN3 的改名，
   总改动 22 处。
2. §七 验收补一条几何自检：改完后 `J3/J4`（或 `J1/J2`）的 `bboxCy` 差应为
   **59.762±0.05 mil** —— 一眼能看出有没有踩 K45 的 59.76 陷阱。

## 7.3 不能证明（原文重申）

- 实物搬位后 EDA DRC 一定 `Clearance=0`；
- 焊盘/塑壳/针长/叠高/板厚/插拔力一定可插；
- 背板、电源、机械装配一定成立；
- **B06 缺板问题未解决**（本报告不涉及，仍为独立未决项）。

实物返工后必须：重导 57 板网表 → 真 DRC → 重跑 16 向量 → 物理审计，缺一不可。

---

# 附录：证据文件

| 文件 | 内容 |
|---|---|
| `REWORK_BASELINE_20261203.json` | 第 1 步，7 块板改前基线 |
| `REWORK_TARGET_MANIFEST_20261203.json` | 第 2 步，逐板连接器目标 + 九网/64p 脚位 |
| `_target_geometry.json` | 第 3 步，四类参考焊盘 pattern |
| `REWORK_TARGET_GEOMETRY_20261203.json` | 第 3 步，60/60 + 零重叠结果 |
| `REWORK_TARGET_SEAM_AUDIT_20261203.json` | 第 4 步，40 道接缝逐通道结果 |
| `REWORK_NETLIST_DIFF_20261203.json` | 第 5 步，受影响网与跨板核对 |
| `current_full_compat_patch2_VIRTUAL_REWORK.json` | 第 6 步，虚拟返工模型（22 处改名） |
| `DUT_BEFORE_patch2.v` / `DUT_AFTER_virtual.v` | A/B 对照（字节级一致） |
| `REWORK_TARGET_SIM_20261203.log` | 16 向量主日志 |
| `build_virtual_netlist.py` / `make_virtual_compat.py` | 可复跑脚本 |
