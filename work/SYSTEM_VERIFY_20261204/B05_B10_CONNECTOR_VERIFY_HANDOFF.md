# B05～B10 60p 连接器复核交接说明

> 用途：给另一个对话做独立复核。不要先相信结论，先按下面路径从原始焊盘快照重算。
> 范围：只验物理安装与焊盘级网络对应；**不验证逻辑功能**。

## 1. 结论摘要（待复核）

- 46 块板，160 个 60p 连接器，40 道接缝，80 个上下配对（40 个 J3→J1 + 40 个 J4→J2）。
- 按“先按坐标找物理重合焊盘，再比该焊盘上的脚号和网名”：
  - **71/80 完全正确**：60/60 焊盘重合、60/60 同脚号、60/60 网名一致。
  - **2/80 焊盘重合但脚序互换，网络错**：B06A-1→2 J3→J1、B09A-1→2 J3→J1。
  - **7/80 完全不能重合**：全部是 J4→J2 备用对，两侧信号均为 0。
- 73/80 对在几何上可重合（71 正确 + 2 脚序互换）。
- 有实际信号的配对 58 个，其中 56 个正确，2 个错误。
- 160/160 个连接器电源脚满足 1-4 GND、5-8 +5V、9-10 +VLED；0 空焊盘。
- 44/160 个连接器除电源外全是 SPARE（无信号）。
- B3“J1/J2 上边、J3/J4 下边”违规 7 处，正好对应 7 对不能重合的备用对。

按模块：

| 模块 | 板数 | 配对数 | 完全正确 | 脚序互换 | 不能重合 | 有信号配对 | 有信号且正确 |
|---|---:|---:|---:|---:|---:|---:|---:|
| B05 | 4 | 6 | 5 | 0 | 1 | 4 | 4 |
| B06 | 10 | 18 | 15 | 1 | 2 | 12 | 11 |
| B07 | 4 | 6 | 5 | 0 | 1 | 4 | 4 |
| B08 | 12 | 22 | 21 | 0 | 1 | 17 | 17 |
| B09 | 12 | 22 | 20 | 1 | 1 | 17 | 16 |
| B10 | 4 | 6 | 5 | 0 | 1 | 4 | 4 |

## 2. 两个核心问题及理由

### P0：B06A-1→2、B09A-1→2 的主信号对“焊盘重合但脚序互换”

配对：

- `B06A-1_CONV2 J3 → B06A-2_CONV2 J1`
- `B09A-1_FC2 J3 → B09A-2_FC2 J1`

事实：

- 在统一平移 `dy=-2817.4 mil` 下，**60/60 个焊盘坐标重合**。
- 但 **0/60 个焊盘同脚号**。J3 的 n 脚落在 J1 的 n±1 脚上，是**奇偶脚成对互换**，不是整体平移一位。
- 50 个信号网全部接错；10 个电源脚仍是 GND/+5V/+VLED 同名，0 个电源脚错位，所以不会电源短路。
- 典型致命点：
  - J3-59 `SHIFT_EN` ↔ J1-60 `CLK`
  - J3-60 `CLK` ↔ J1-59 `SHIFT_EN`

原因：

- B06A-1、B09A-1 的 J3 在 **L2**（bottom layer），下层 J1 在 **L1**；从焊盘脚序看，L2 的封装相对 L1 发生了奇偶镜像，导致奇偶脚互换（需再查封装旋转/镜像设置确认）。
- 其余正常板 J3 在 L1，J1 也在 L1，所以同脚号对齐。

为什么旧报告漏了：

- 旧 `CONNECTOR_60P_AUDIT.md` / `audit_connectors.py` 只比较**同脚号**的网名：`J3[k] == J1[k]`。
- 它没有先按坐标找“物理上重合的焊盘”，所以 60/60 同脚号网名一致被误判为通过。
- 旧结论“73/80 可装、0 脚差”不能作为电气验收；新结论是 **71/80 完全正确**。

### P1：7 对 J4→J2 完全不能重合

配对：

- `B05A-3_POOL1 J4 → B05A-4_POOL1 J2`
- `B06A-1_CONV2 J4 → B06A-2_CONV2 J2`
- `B06A-9_CONV2 J4 → B06A-10_CONV2 J2`
- `B07A-3_POOL2 J4 → B07A-4_POOL2 J2`
- `B08A-11_FC1 J4 → B08A-12_FC1 J2`
- `B09A-1_FC2 J4 → B09A-2_FC2 J2`
- `B10A-3_ARGMAX J4 → B10A-4_ARGMAX J2`

事实：

- 在 `dy=-2817.4 mil` 下，**0/60 个焊盘重合**。
- 两侧信号脚都是 **0**，属于备用连接器，不是功能网络断点。
- 但两个连接器都在**同一板边**：要么都在 BOTTOM（末端板 J2 放错边），要么都在 TOP（B06A-1/B09A-1 的 J4 放错边）。
- 把下层板按实际叠板方向平移后，它们反而被拉开；最近焊盘距离约 **2817.4–3037.9 mil**。

原因：

- B05A-4、B06A-10、B07A-4、B08A-12、B10A-4 的 J2 在下边（应为上边）。
- B06A-1、B09A-1 的 J4 在上边（应为下边）。
- 这 7 处正好是 B3 边位违规的全部 7 处。

结论：

- 如果只装“有信号的有效对”，这 7 对可以留空（DNP），不影响功能连接。
- 如果把 160 个连接器全部装上，这 7 对物理上不能同时咬合。

## 3. 机械层面还需要复核的点

1. 160 个 60p 连接器全部是同一个封装名 `HDR-SMD_60P-P2.54-V-M-R2-C30-S7.4`。各模块是各自导入的副本，footprint uuid/libraryUuid 不同，但封装名和几何相同。如果板卡是直接上下对插，两个公头不能咬合；必须有中间母座、雌雄转接件或排线转接。PCB 焊盘数据不能证明这个中间件存在，必须查 BOM/装配图。
2. 71 个“完全正确”的配对全部是同层对同层：J3/J1 为 L1/L1（38 对），J4/J2 为 L2/L2（33 对）。本次焊盘重合是“纯平移、不翻板”模型；真实面对面叠板如果要求翻一块板，脚序会镜像，同脚号网络对应就不再成立。必须用装配图/3D 确认翻板方向。
3. 本文件只算焊盘，不含连接器本体包络；层2连接器本体可能超出板框（历史实测约 19.65 mil 量级），装配前要用 3D/外壳复核。

## 4. 数据来源和边界

- 本轮没有操作 EDA；焊盘坐标/网名来自 EDA PCB 焊盘快照。
- 快照文件：`D:\Document\tempPrj\74Series-CNN\work\SYSTEM_VERIFY_20261204\connector_pads_fresh.json`
- 快照 mtime：**2026-12-04 04:58:02**
- 生成脚本：`D:\Document\tempPrj\74Series-CNN\work\SYSTEM_VERIFY_20261204\export_fresh_20261204.py`
- 生成方式：通过 EDA 官方桥打开每个 PCB 文档，调用 `pcb_PrimitiveComponent.getAll()` + `getAllPinsByPrimitiveId()`，逐焊盘读取 `getState_PadNumber()`、`getState_Net()`、`getState_X()`、`getState_Y()`、`getState_Layer()`。
- 如果 2026-12-04 04:58 之后改过 B05～B10 的 PCB，这份快照就是旧的；必须重跑 `python export_fresh_20261204.py pads` 再复核。
- B06 当前是 **B06A 10 板**；B06R-8/9/10 尚未 EDA 落地，没有 PCB 焊盘数据，B06R 不在本结论内。
- 逻辑功能未验证。

## 5. 给复核对话的路径

原始数据：

- `D:\Document\tempPrj\74Series-CNN\work\SYSTEM_VERIFY_20261204\connector_pads_fresh.json`
- `D:\Document\tempPrj\74Series-CNN\work\SYSTEM_VERIFY_20261204\connector_audit.json`（旧同脚号审计；**不能作为最终判据**）
- `D:\Document\tempPrj\74Series-CNN\work\SYSTEM_VERIFY_20261204\connector_edges_fresh.json`（B06 边实际是 B06R-1..10，**不能用它代表 B06A**）

本次结论与证据：

- `D:\Document\tempPrj\74Series-CNN\work\SYSTEM_VERIFY_20261204\B05_B10_CONNECTOR_INSTALL_AUDIT.md`
- `D:\Document\tempPrj\74Series-CNN\work\SYSTEM_VERIFY_20261204\B05_B10_CONNECTOR_INSTALL_PROBLEMS.json`
- `D:\Document\tempPrj\74Series-CNN\work\SYSTEM_VERIFY_20261204\B05_B10_CONNECTOR_PAIR_MATRIX.csv`

可复现脚本：

- `D:\Document\tempPrj\74Series-CNN\work\SYSTEM_VERIFY_20261204\audit_b05_b10_install.py`（会重写报告/JSON/CSV）
- `D:\Document\tempPrj\74Series-CNN\work\SYSTEM_VERIFY_20261204\verify_b05_b10_install.py`（只读独立复算，不写文件）

板序来源：

- `D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\auth\split_projects.json`

旧报告（已加修正警告，不再作为验收依据）：

- `D:\Document\tempPrj\74Series-CNN\work\SYSTEM_VERIFY_20261204\CONNECTOR_60P_AUDIT.md`

## 6. 独立复核步骤（只读，不写 EDA）

先跑只读复算：

```powershell
cd D:\Document\tempPrj\74Series-CNN
python work\SYSTEM_VERIFY_20261204\verify_b05_b10_install.py
```

预期输出：`pairs 80`、`PASS 71`、`PIN_ORDER_SWAP 2`、`NO_GEOMETRY 7`、`MISSING 0`，并打印 B06/B09 的 J3-59/60 互换和 7 对 0/0 备用对。

然后按下面步骤手工抽检：

1. 读 `connector_pads_fresh.json`，筛 B05A/B06A/B07A/B08A/B09A/B10A 的 60 脚连接器，确认 46 板、160 连接器。
2. 从 `split_projects.json` 取每组板序；对相邻板做 `J3→J1`、`J4→J2` 共 80 对。
3. 对每一对，把下板焊盘按 `dy=-2817.4 mil` 平移，对每个上板焊盘找最近的下板焊盘；距离 ≤0.5 mil 记为物理重合。
4. 对每个重合焊盘对，比较 `n`（脚号）和 `net`（网名）：
   - 60/60 重合、60/60 同脚号、60/60 同网名 → PASS；
   - 60/60 重合但同脚号 <60 → PIN_ORDER_SWAP；
   - 重合 <60 → NO_GEOMETRY。
5. 预期：71 PASS、2 PIN_ORDER_SWAP、7 NO_GEOMETRY；有信号配对 58，正确 56。
6. 重点手查：
   - `B06A-1_CONV2 J3` vs `B06A-2_CONV2 J1`：J3-59/60 是否分别落到 J1-60/59。
   - `B09A-1_FC2 J3` vs `B09A-2_FC2 J1`：同样检查。
   - 7 对 NO_GEOMETRY：确认两侧 `upper_sig=0`、`lower_sig=0`，且 `upper_edge == lower_edge`。
7. 如果结果与上面不一致，先查：是否误用了同脚号旧审计、是否误用了 B06R 边文件、是否用了不同 dy、是否把 B06A 当成 B06R。

## 7. 复核时不要做的事

- 不要用 `connector_audit.json` 的 `diff=0` 直接判 PASS；它只比较同脚号。
- 不要用 `connector_edges_fresh.json` 代表 B06A；它的 B06 边是 B06R-1..10。
- 不要把“60/60 焊盘重合”当成“网络对应正确”；B06/B09 正好是反例。
- 不要把 7 对备用件的 0/60 说成“功能网络断了”；它们两侧信号都是 0，只是连接器位置错、不能全装。
- 不要在不了解翻板方向的情况下宣布 71 对“物理可装”；同层对同层需要装配图确认。
