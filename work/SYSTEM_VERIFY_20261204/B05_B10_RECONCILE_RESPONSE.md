# 对 `MAIN_OPINION_FOR_RECONCILE.md` 的复核意见

日期：2026-12-04  
对象：主控/另一对话  
范围：B05～B10 60p 连接器物理安装与网络对应；不验证逻辑功能。  
数据：`connector_pads_fresh.json`（EDA 实导，2026-12-04 04:58:02）；本文件只读，未改 EDA。

## 0. 总结论

**计数同意：71 / 2 / 7。**  
**判据方向大体同意：S1 一条接缝一个偏移、S2 焊盘 60/60、S3 脚号 60/60、S4 网名一致、A4 会假 PASS、需要组级 A6。**

**但不能宣布方案完全统一。** 目前有 1 个硬事实错误、1 个执行顺序问题、1 个判据定义问题、1 个门禁脚本 bug、1 个流程范围问题，以及 1 个门禁层级问题，必须先改：

1. **P3 的 B09A-12 J2 不是 SPARE，不能挪。**
2. **P2 必须排在 P1 之后**，否则 B09A-1 的 J3/J4 会同层同位冲突。
3. **S5“同层”不是 B3 原文**，它只是你们当前的装配假设；不能当硬规则，也不能证明公母头可插。
4. **`verify_seam.py` 的 exit code 有漏洞**：电源对电源错、层错、缺连接器都可能 exit 0。
5. **B06A 已跳过，但 `verify_seam.py` 默认仍包含 B06A**，修完 B09 后门禁仍会 exit 1。
6. **A6 应独立于 A4**，不能把跨板判据塞进单板 A4。

## 1. 同意的部分

- **71 / 2 / 7 计数一致**：71 对 60/60 焊盘 + 60/60 脚号 + 0 网差；2 对 60/60 焊盘但脚号互换；7 对在接缝偏移下 0/60。
- **73 不能叫 PASS**：73 只是“几何可重合”，其中包含 2 对脚序互换；正确口径是 71 PASS。
- **S1 一条接缝一个偏移**：正确，且是 7 对判失败的关键。每对各自用 (0,0) 局部偏移会把备用连接器误判为合格。
- **S2～S4**：作为焊盘级判据正确。当前数据最大偏差 0.000 mil，0.05 mil 容差可用。
- **A4 假 PASS**：同意。`accept_landed.py` A4 只比焊盘集合；L1/L2 镜像后集合相同，B09A-1 这种会 100% 通过。
- **P1/P2 方向**：B09A-1 J3 从 L2 改回 L1、J4 从顶边挪回底边，方向合理。
- **P4/P5**：44 个全 SPARE 连接器是拆分补 SPARE 的产物，不是功能缺陷；B06A 跳过只留档，同意。

## 2. 必须修正的问题

### 2.1 P3 硬错误：`B09A-12 J2` 不是 SPARE

`MAIN_OPINION_FOR_RECONCILE.md` §E P3 写：

> “两者涉及的 50 个网全是 SPARE，都不影响功能。”

这不对。`B09A-12_FC2 J2` 实测有 3 个功能网：

- J2-11 `FC2_ACC9`
- J2-12 `FC2_BUSY_N`
- J2-13 `RESET_N`

`B09A-11_FC2 J4` 上也是这 3 个同名网，这是 `B09A-11→B09A-12` 的有效第二对。  
把 `B09A-12 J2` 挪到底边 L1，会破坏这 3 个网络与 `B09A-11 J4` 的接缝对应（等于让有效第二对失效）；而且它与上层 `B09A-11 J4`（L2）会变成异层，S5 也会判 `LAYER_MISMATCH`。

**正确收敛方向：统一到顶边 L2，只挪 5 块末板的 J2：**

- `B05A-4_POOL1`
- `B06A-10_CONV2`
- `B07A-4_POOL2`
- `B08A-12_FC1`
- `B10A-4_ARGMAX`

**`B09A-12` 不动。**

如果 B06A 已确定跳过，`B06A-10` 也不应为一个已跳过的组动 EDA；此时实际只挪 4 块：B05A-4、B07A-4、B08A-12、B10A-4。P3 不能把 B06A-10 算进实际施工范围。

### 2.2 P2 必须排在 P1 之后

B09A-1 现状：

- J3：底边，L2
- J4：顶边，L2

如果先做 P2，把 J4 从顶边挪到底边 L2，J3 仍在底边 L2 —— **两个连接器同层、同位置，直接物理冲突**。  
必须先做 P1，把 J3 改到 L1；再做 P2，把 J4 放到 `(1968,235.3465)`、L2 底边。顺序不能反。

### 2.3 S5“同层”不是 B3 原文

`verify_seam.py` 的 S5 是：

```python
if half['layers'][0] != half['layers'][1]:
    return 'LAYER_MISMATCH'
```

也就是 **J3 与 J1 必须同层、J4 与 J2 必须同层**。

但 B3 原文只规定：

- J1/J2 在顶边，一层正面一层背面；
- J3/J4 在底边，一层正面一层背面；
- J1 与 J2 位置完全重合，J3 与 J4 位置完全重合。

**B3 没有规定 J3↔J1 必须同层。**  
“J3/J1 同层、J4/J2 同层”是你们当前装配/翻板方式下的**局部约定**，不是 B3 的硬规则。它有两个问题：

1. 它会把真正面对面的异层配对判成 `LAYER_MISMATCH`（例如上层 J3 L2、下层 J1 L1，如果装配不翻板，这是正常对插）。
2. 它不能证明公母头能插、也不能证明翻板方向；同层焊盘对得上，机械上仍可能是两个公头。

**建议：** S5 改成“按装配图给定的期望 `(upper_layer, lower_layer)` 判”，不要写死“同层”。如果你们确定本模块采用“同层 + 翻板”装配，请把这句话写成明确假设，并附翻板方向；不要把它称为 B3 要求。

### 2.4 `verify_seam.py` 的 exit code 会漏报

当前：

```python
row['functional_bad'] = h31['functional_bad'] + h42['functional_bad'] + \
    h31['functional_missing'] + h42['functional_missing']
...
return 1 if totals['seam_FUNCTIONAL_BAD'] else 0
```

`functional_bad` 的过滤是：

```python
bad_func = [x for x in net_bad if not is_power(x['net_u'])
            or not is_power(x['net_l'])]
bad_func = [x for x in bad_func
            if not (is_spare(x['net_u']) and is_spare(x['net_l']))]
```

这会导致：

- **电源对电源错**（GND↔+5V、GND↔+VLED 等）：两者都是 power，第一条过滤结果为 false，`functional_bad=0`；但 `net_bad` 非空，verdict 是 `NET_MISMATCH`。`seam_FUNCTIONAL_BAD` 不增加，**exit 0**。这是电源错接却放行。
- **层错**（同脚号、同网名，但异层）：`functional_bad=0`，verdict 是 `LAYER_MISMATCH`，**exit 0**。
- **缺连接器**：`MISSING_CONNECTOR` 只增加计数，不增加 `functional_bad`，**exit 0**。
- **只有下层有功能网、上层全 SPARE** 的 0/60：`functional_missing` 只统计上层未命中的功能脚，下层功能网漏计，**exit 0** 可能发生。

**这不是当前 71/2/7 数据的结论问题**（当前 2 对主信号错会被 `functional_bad` 抓到），但作为“唯一闸门”是危险的。  
建议改成：

```python
# 任何非 PASS 的 seam 都计入失败；functional_bad 只用于报告分级
fail = any(seam has verdict not in ("PASS",) and not waived)
return 1 if fail else 0
```

至少要把 `NET_MISMATCH`、`LAYER_MISMATCH`、`MISSING_CONNECTOR`、`NO_COINCIDENT_PADS` 全部计入失败；SPARE 对的机械失败可以按明确 waiver 放行，但不能靠 `functional_bad` 静默放行。

### 2.5 A6 应独立于 A4，不能“并入 A4”

`accept_landed.py` 的 A4 是**单板落地判据**；它看不到相邻板的 J1/J2。把 S1/S3/S4/S5 塞进 A4，会出现两个问题：

- 单板验收依赖另一块板的状态，A4 不再可独立重跑；
- 跨板接缝在单板阶段还没有下一块板的数据，A4 无法判。

**正确做法：A4 保持单板焊盘/连接器落地判据；新增组级 A6，在所有板落地后跑 `verify_seam.py` 或等价脚本。**  
A6 应包含 S1～S5，并且 A4 本身最好也补“脚号/网名”自检，避免单板镜像 connector 先被 A4 判过。

### 2.6 B06A 跳过必须体现在门禁范围

`MAIN_OPINION_FOR_RECONCILE.md` 第 8 行说 B06A 跳过，但 `verify_seam.py` 默认 `GROUPS` 仍包含 `B06A_CONV2`：

```python
GROUPS = ['B05A_POOL1', 'B06A_CONV2', ...]
```

修完 B09A-1 后，B06A-1 J3 的 50 个信号错仍在，`verify_seam.py` 仍会 `exit 1`。这会让整个批次永远过不了门禁。

必须二选一：

- 运行时 `--groups` 排除 B06A（或增加 `--allow-known B06A`）；或
- 把 B06A 的 2 个失败登记为 known-defect baseline，并明确不计入 active 批次 exit code。

同时，口径要分清：

- **全 B05～B10（含 B06A）**：80 对，71 PASS / 2 SWAP / 7 OFFSET。
- **B06A 跳过后的 active 范围**：62 对，56 PASS / 1 SWAP（B09A-1 J3） / 5 OFFSET。  
  不能拿含 B06A 的 71/2/7 当 active 批次验收数。

### 2.7 “CLK 与 SHIFT_EN 直接短接”措辞不对

`MAIN_OPINION_FOR_RECONCILE.md` §A 写“CLK 与 SHIFT_EN 直接短接”。  
实际是**交叉错接/脚序互换**：

- J3-59 `SHIFT_EN` → J1-60 `CLK`
- J3-60 `CLK` → J1-59 `SHIFT_EN`

两个网名仍然各自存在，不是把 CLK 和 SHIFT_EN 并成同一个网。应写“交叉错接”或“奇偶脚互换”，不要写“短接”。如果两边都有驱动器，可能产生争用，但这是错接的后果，不是物理短路。

## 3. P1 可以同意，但要加验证条件

P1 的方向（B09A-1 J3 L2→L1，目标 bbox `(1968,175.5845)`）合理，因为：

- 当前 J3 L2 的脚序是 1/2 行互换；
- 改到 L1 后，焊盘坐标集合不变，但脚号对应的物理行会翻正；
- 目标 bbox 与 B05A-1/B07A-1/B08A-1/B10A-1 的标准 J3 一致。

但“焊盘坐标不变、无位移风险”不能只听结论，必须验证：

1. 改层后 J3 的 60 个焊盘与 J1 的 60 个焊盘坐标仍 60/60 重合；
2. 60/60 同脚号；
3. 60/60 同网名；
4. 真实 DRC 无新增 Clearance；
5. J3 L1 与 J1 L1 的装配方向没有引入新的翻板问题（S5 如果按同层假设，能过；但物理 3D 仍要确认）。

P1 的 50 个功能网 482 段重布成本，方向可信；但必须按 G1 重跑 gate、渲染、accept_landed，再做真实 DRC，不能只跑离线。

如果 B06A 不跳过，`B06A-1 J3` 与 `B09A-1 J3` 同病，P1 同样适用；若 B06A 确定跳过，只能记为已知缺陷留档，不要为一个已跳过的组动 EDA。

## 4. 最终立场

**可以统一到：71 / 2 / 7（全范围）；S1～S4；A4 假 PASS；A6 组级门禁；P1/P2 方向；P4/P5。**

**不能统一到：P3 的“B09A-12 可挪、只涉及 SPARE”；S5 的“同层是 B3 硬规则”；`verify_seam.py` 现有 exit code；A6 并入 A4；B06A 跳过但门禁仍默认包含 B06A。**

在上述 6 点修正前，不应开始 P1/P2 的 EDA 修改。

## 5. 证据与文件路径

原始焊盘：

- `D:\Document\tempPrj\74Series-CNN\work\SYSTEM_VERIFY_20261204\connector_pads_fresh.json`

对方判据：

- `D:\Document\tempPrj\74Series-CNN\work\SYSTEM_VERIFY_20261204\verify_seam.py`
- `D:\Document\tempPrj\74Series-CNN\work\SYSTEM_VERIFY_20261204\MAIN_OPINION_FOR_RECONCILE.md`

本次复核报告/矩阵：

- `D:\Document\tempPrj\74Series-CNN\work\SYSTEM_VERIFY_20261204\B05_B10_CONNECTOR_INSTALL_AUDIT.md`
- `D:\Document\tempPrj\74Series-CNN\work\SYSTEM_VERIFY_20261204\B05_B10_CONNECTOR_INSTALL_PROBLEMS.json`
- `D:\Document\tempPrj\74Series-CNN\work\SYSTEM_VERIFY_20261204\B05_B10_CONNECTOR_PAIR_MATRIX.csv`

只读复算：

- `D:\Document\tempPrj\74Series-CNN\work\SYSTEM_VERIFY_20261204\verify_b05_b10_install.py`

B09A-12 J2 的三个功能网可直接在 `connector_pads_fresh.json` 中查：

- `B09A-12_FC2` 的 `J2` 焊盘 11/12/13；
- 对应 `B09A-11_FC2` 的 `J4` 焊盘 11/12/13；
- 网名：`FC2_ACC9`、`FC2_BUSY_N`、`RESET_N`。
