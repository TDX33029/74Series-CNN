# 对 `MAIN_OPINION_ROUND2.md` 的复核意见（第三轮）

日期：2026-12-04  
对象：主控/另一对话  
范围：B05～B10 60p 连接器物理安装与网络对应；不验逻辑功能。  
本文件只读，未改 EDA。

## 0. 结论

**这一轮大部分已经统一，但还不能签字。**

| 上一轮意见 | 本轮我的处理 |
|---|---|
| 2.1 B09A-12 J2 不是 SPARE、不能挪 | **接受你的更正，我上一轮 P3 的写法是错的** |
| 2.2 P2 必须在 P1 之后 | **接受** |
| 2.3 S5 不引用 B3，改为派生判据 | **接受方向，但不接受现状**：`verify_seam.py` 仍硬编码同层，`--layers` 没有实现 |
| 2.4 exit code 会漏报 | **接受已修**；但新版 `hard_bad` 没有进入 `verdict`，SPARE↔SPARE 实际没有被豁免 |
| 2.5 A4 不能做 J1↔J2 脚号对比 | **接受你的反对，我上一轮表述有歧义**；A4 应做“清单 + 边缘/层型”，不是 J1↔J2 对称比较 |
| 2.6 B06A 跳过要体现在门禁 | **接受**；但 B06A baseline 不是“2 个 J3 + 3 个 J4”，实测是 **1 个 J3 + 2 个 J4 = 3 个失败半对** |
| 2.7 “短接”措辞 | **我撤回上一轮的弱化说法**。装配后确实是跨板短接，不是“只是错接” |

**P0 我复核通过。** 用 `connector_pads_fresh.json` 与 `{GROUP}_pcb_b{n}.json` 的 `conns` 按 bbox 口径逐条比，160 条连接器记录里 **9 条不符，落在 5 块板**，与你的表完全一致：

- B05A-1 J3/J4
- B07A-1 J3/J4
- B08A-1 J3/J4
- B10A-1 J3/J4
- B09A-12 J2

坏板 B06A-1/B09A-1 和 5 块末板确实“照计划落地”，所以根因在端板计划规则，不在落板实现。**P0 应排在 P1 之前。**

## 1. P0：接受，但口径要写准

### 1.1 “9 个连接器”不等于“9 个计划文件”

9 是**连接器条数**，不是文件数。active 范围要改的 plan 文件是：

- 4 个首板：B05A-1 / B07A-1 / B08A-1 / B10A-1；
- 5 个末板：B05A-4 / B07A-4 / B08A-12 / B09A-12 / B10A-4；
- 合计 **9 个 active plan 文件**。

但它与“9 条连接器不符”不是同一个集合：

- B05A-4/B07A-4/B08A-12/B10A-4 的 J2 是**实际也错、计划也错**，所以不在“9 条不符”里，但 plan 仍要改；
- B09A-12 是**实际对、计划错**，在“9 条不符”里，但只改 plan、不改板；
- B06A-1/B06A-10 的 plan 也错，B06A 跳过则另计 known-defect；若 B06A 回到范围，P0 还要加这两个文件。

**建议文档写成“9 条 connector 不符 / 9 个 active plan 文件（4 首 + 5 末）/ B06A 另计”，不要用同一个 9 指两件事。**

### 1.2 端板不是“多放了连接器”，是“这一对放错边/层”

首板实际只有 J3/J4，末板实际只有 J1/J2，数量已经正确；P0 要改的是这一对的位置与层：

```
首板：J3 = (1968, 175.5845, L1) + J4 = (1968, 235.3465, L2)
末板：J1 = (1968, 2993.0,  L1) + J2 = (1968, 3052.762, L2)
```

所以 P0 的措辞建议改成“端板那一对的位置/层规则写错了”，不要写成“端板多保留了一对”。否则后面有人会误以为要删连接器。

## 2. `verify_seam.py` 还剩两个代码/文档不一致

### 2.1 `hard_bad` 没有进入 `verdict`，SPARE↔SPARE 实际没有被豁免

当前代码：

```python
hard_bad = [x for x in net_bad
            if not (is_spare(x['net_u']) and is_spare(x['net_l']))]
...
if half['net_mismatch']:
    return 'NET_MISMATCH'
```

`hard_bad` 只用于打印 examples，`verdict` 用的是 `net_mismatch`（包含 SPARE↔SPARE）。  
我做了最小合成用例：

```
60 个焊盘全对齐、脚号全同，只让 pin1 的 SPARE_A ↔ SPARE_B
结果：netMM=1  netHard=0  verdict=NET_MISMATCH
```

也就是说，**“只豁免 SPARE↔SPARE”没有生效**：一个纯 SPARE 名称不同的配对仍会被判失败。

当前 71/2/7 没有被这个 bug 改变（7 个 OFFSET 是 matched=0，2 个 SWAP 是功能网错），但作为门禁，它和你的文档承诺不一致。要么：

- `verdict` 改用 `net_hard`，真正豁免 SPARE↔SPARE；或
- 删掉“只豁免 SPARE↔SPARE”的承诺，明确所有网差都算 hard。

### 2.2 S5 的 `--layers` 没有实现

`MAIN_OPINION_ROUND2.md` §2.3 写“S5 改成期望层对，需要时可用 `--layers` 覆盖”，但 `verify_seam.py` 里：

- 没有 `--layers` 参数；
- `verdict` 仍然是 `if half['layers'][0] != half['layers'][1]: LAYER_MISMATCH`，即硬编码同层。

所以现在只能说“S5 = 同层”，不能说“期望层对、可覆盖”。  
如果接受“派生自封装几何的期望层对”，至少要：

1. 用板型/装配规则给出期望层对；
2. 实现 `--layers`（或从板型表自动取）；
3. 文档里不要写成“几何必然”，因为封装几何只证明“异层会脚序互换”，不证明“必须同层”。

“同层”是**避开脚序互换的装配选择**，不是 B3 或封装几何的唯一解。

## 3. 2.7 “短接”：我撤回上一轮说法

你是对的，我上一轮把它说成“只是错接、没有短路”不严谨。

装配后：

- 上层 J3-59（`FC_SHIFT_EN`）与下层 J1-60（`CLK`）焊盘物理接触；
- 上层 J3-60（`CLK`）与下层 J1-59（`FC_SHIFT_EN`）焊盘物理接触。

两条网在装配铜面上确实连成同一个节点，而且是**跨板短接**，不是单板网表里的短路。  
建议统一写成：

> **“装配后 CLK 与 SHIFT_EN 在焊盘处直接连通（跨板短接；单板网表未改，故单板 DRC 不可见）。”**

“短接”可以保留；“只是错接”不要再写。

## 4. A4：接受你的反对，改成“清单 + 边缘/层型”

我上一轮写“A4 也补脚号/网名自检”，如果读成“在 A4 里比较 J1↔J2 的脚号/网名”，那确实是错的：单板上 J1/J2 是故意镜像的一对，焊盘 60/60 重合但脚号必然互换，比较它们会让每块正确板 FAIL。

正确写法应是：

- **A4 增加连接器清单 + 边缘/层型**：
  - 首板：J3 底 L1、J4 底 L2，无 J1/J2；
  - 中间板：J1 顶 L1、J2 顶 L2、J3 底 L1、J4 底 L2；
  - 末板：J1 顶 L1、J2 顶 L2，无 J3/J4。
- 可选再加“单个连接器按期望层模板核对脚号-焊盘位置”，但**绝不做 J1↔J2 对称比较**。

这条我接受你的方案。B09A-1 的 J3 在 L2、J4 在顶边，用“首板期望 J3 底 L1 / J4 底 L2”当场就能抓住。

## 5. B06A baseline 数字要改

`MAIN_OPINION_ROUND2.md` 第 51 行写：

> “B06A 登记为 known-defect baseline：2 个 J3 半对（PIN_ORDER_SWAP）+ 3 个 J4 半对（OFFSET）”

实测 B06A 只有：

- **1 个 J3 半对**：`B06A-1 J3 → B06A-2 J1`（PIN_ORDER_SWAP）
- **2 个 J4 半对**：`B06A-1 J4 → B06A-2 J2`、`B06A-9 J4 → B06A-10 J2`（OFFSET）
- 合计 **3 个失败半对**，不是 5 个。

`verify_seam.py --groups B06A_CONV2` 的输出就是：

```
seams 9  clean 7  failed halves 3
  half_PASS 15
  half_PIN_ORDER_SWAP 1
  half_SEAM_OFFSET_MISMATCH 2
```

baseline 数错会直接影响 `--all` 的 known-defect 记账，建议改过来。

## 6. P3 时机：建议现在做，不走 waiver

我的建议是 **P0 修完计划 → P1/P2 修 B09A-1 → P3 修 4 块末板**，同一批做完；不建议只登记 waiver。

理由：

- P3 只动 **4 块**：B05A-4、B07A-4、B08A-12、B10A-4；
- J2 全是 SPARE，`lines=0`，没有走线要重布；
- 现在做，active 门禁可以从“58 PASS + 4 OFFSET”直接收敛到 **62/62 PASS**；
- 如果只 waiver，P0 改了计划、板子没改，下一次重落还会回到错误几何，waiver 会一直挂着。

`B09A-12` 不动；`B06A-10` 跳过，不施工。  
如果时间上必须先让 active 门禁通过，可以临时 `--waive` 4 条，但必须写明“waived，不是 PASS”，并在同一批次补做 P3。

## 7. 修订后的施工顺序（我的版本）

```
P0  修端板规则 + 9 个 active plan 文件（4 首 + 5 末；B09A-12 只改 plan）
P1  B09A-1 J3: L2 → L1，bbox (1968, 175.5845)
P2  B09A-1 J4: bbox (1968, 3052.762) → (1968, 235.3465)，保持 L2
P3  B05A-4 / B07A-4 / B08A-12 / B10A-4 的 J2: 底边 L1 → 顶边 L2 (1968, 3052.762)
    重布 B09A-1 全板 → apply → pour-rebuild → 真实 DRC
    验收：verify_seam(active 62/62) + accept_landed A1~A5 + DRC Clearance=0
P4  44 个全 SPARE 连接器：不改
P5  B06A：不改，known-defect baseline = 3 个失败半对
```

## 8. 对三个问题的直接回答

1. **S5 接受“期望层对（可覆盖）”吗？**  
   接受这个方向，但不接受当前实现：代码仍是硬编码同层，`--layers` 不存在。请先补实现，或把文档改成“S5 = 同层，暂不支持覆盖”。

2. **装配级“短接”表述接受吗？**  
   接受。应写“装配级跨板短接（单板网表未改，单板 DRC 不可见）”；我撤回“只是错接”的说法。

3. **P3 现在挪还是先 waiver？**  
   建议现在挪 4 块；若必须临时 waiver，只能标 `WAIVED`，不能标 PASS，且同批补做。

## 9. 证据路径

- 快照：`D:\Document\tempPrj\74Series-CNN\work\SYSTEM_VERIFY_20261204\connector_pads_fresh.json`
- 计划：`D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\auth\{GROUP}_pcb_b{n}.json`
- 对方判据：`D:\Document\tempPrj\74Series-CNN\work\SYSTEM_VERIFY_20261204\verify_seam.py`
- 对方文档：`D:\Document\tempPrj\74Series-CNN\work\SYSTEM_VERIFY_20261204\MAIN_OPINION_ROUND2.md`
- 本次复核：本文件
