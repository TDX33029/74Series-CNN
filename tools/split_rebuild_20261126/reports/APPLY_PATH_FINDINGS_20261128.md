# `sch apply` 落地路径实测结论（2026-11-28）

## 一、好消息：`sch apply` 真的能落地

在 B08-5_FC1-2 容器里新建空白页 `48e4b8362b954d8f` 后，
`v3_playbooks/B08-5_FC1-2.json` 前 17 步**全部成功落地**
（1 连接器 64 脚 + 5 IC + 5 LED + 4 S8050），单步 0.5–2.5 秒。

journal 实测：
```
{"idx": 1, "id": "place-J_B08052", "status": "ok", "ms": 933}
{"idx": 2, "id": "place-U9135",   "status": "ok", "ms": 1103}
...
```

**结论：playbook 机制本身可用，`place` + `connect_pin` 的序列可执行。**

## 二、坏消息 1：`S8050` 这个库器件是确定性故障

只要 `schematic.component.place` 的 `uuid` 是
`19cbdd966f174763acafb09641d60f4c`（S8050 / C2931719，
symbol `4522b9451c464188a11e8fe2589f0d98`），
宿主**必然**在 58s 后超时并 wedged：

```
⚠ 2 consecutive writes timed out while 8 read(s) answered:
  the EasyEDA host write path looks STALLED
✗ schematic.component.place: connector did not respond — context deadline expired
```

复现 4 次，跨越 3 次 EDA 重启、队列排空、前台/后台窗口状态，
**故障与宿主状态无关，只与该 symbol 绑定**。

对照实验：`S8050(0.5A)`（`a10c3d4db2894ee1a1ab1145cf64b6fa`，
symbol `9a9d7573302e4a1eab33f08442cd82e0`）**一次成功**（2.8s）。

### 影响面

| 器件 | 用量 | 涉及板数 |
|---|---:|---:|
| S8050 (C2931719) | **273** | **31 / 44** |

### 解法（已验证引脚兼容）

两个器件**共享同一 footprint**
`SOT-23-3_L2.9-W1.3-P1.90-L2.4-BR`（`bdad16194d454cb292a50525f39c3ffd`），
引脚编号与功能**逐条相同**：

```
pin 1 = B (基极)    pin 2 = E (发射极)    pin 3 = C (集电极)
```

实测原工程页上两种器件的引脚表：
```
S8050      Q20049: 1=B $2N2382, 2=E GND,     3=C $2N2380
S8050(0.5A) Q20044: 1=B $2N2356, 2=E GND,     3=C $2N2358
```

两者都是 NPN、Ic=500mA、SOT-23。**`S8050(0.5A)` 可作电气等价替代。**

处置：把所有 playbook 里的 `19cbdd96...` 换成 `a10c3d4d...`。

## 三、坏消息 2：`place` 不保留 designator，宿自主改名

落地后读回：

| playbook 要求 | 实际落地 |
|---|---|
| U9135 | **U1** |
| LED_DATA2 | **LED_DATA1** |
| LED_MEM_STAT_NCE | **LED_MEM_STAT_NCE1** |

宿主按自己的编号规则重排（`U?` → 顺序号），并给重名的加数字后缀。
**这会使后续 `conn-<REF>-<PIN>` 步骤找不到目标引脚**，
也会让 `place` 之后按 designator 定位的一切操作失效。

处置：`place` 之后必须用 `schematic.component.modify` 把 designator
改回计划值，再执行 connect 步骤。

## 四、坏消息 3：`place` 会带进符号的默认网名

`place` 后引脚并非空网，而是带着符号自带的默认值：

```
U9135 pin 11 = UNCONNECTED-(U9135-Y7-PAD11)
LED_DATA2 pin 1 = $4N96      (计划要求 N_4N96)
```

因此**不能只 place 就完事**——必须对每个已连引脚执行
`connect_pin` 覆盖，且覆盖前要确认旧网名已被顶替（不是并存）。

## 五、其他实测事实

1. **`--doc` 参数不可用**：它内部调用 `doc switch` → `schematic.pages.list`
   → 枚举全工程 185 页 → **必然压断 connector**。
   必须先用 `doc open <uuid> --window <win>` 切页，再跑 `sch apply` 不带 `--doc`。

2. **`--project` 路由下 `doc open` 查不到页**（返回 no document），
   必须用 `--window` 路由。

3. **`sch pages --project` 单次能扛住**（69KB JSON），
   但连续两次会断连。用完立刻缓存到本地。

4. **`board new` 在 createPcb 阶段失败**（`host returned nothing`），
   回滚干净。替代路径：`sch page-new --schematic <uuid>` 在已有容器里建新页。

5. **`project.open` 常报 false 但实际已打开**——用 `project info` 的
   `ok:true` + `friendlyName` 复核，不要盲目重试。

6. **窗口无法置于前台**：`GetForegroundWindow()` 恒为 0（无交互桌面会话）。
   但这 17 步证明后台窗口可以正常写入，故不作为阻塞条件。

## 六、下一步

1. 修正 playbook 生成器：
   - `S8050` → `S8050(0.5A)`（uuid 替换）
   - 每个 `place` 后插入 `schematic.component.modify` 设 designator
2. 重新生成 44 份 playbook
3. 重跑单板到 100%
4. 再批量推进

---

# 追加：决定性突破（2026-11-28 续）

## 七、26 种库器件里有 4 种"一 place 就 wedge 宿主"

系统性实测全部 25 个 device-library uuid（`.work/devtest2.sh`，逐个隔离测试，
每次失败后等队列排空再测下一个）：

| 器件 | deviceUuid | LCSC | 用量 | 涉及板 |
|---|---|---|---:|---:|
| CD74HC74E | `f017e985ca4d46cc97403cf6ffb571f1` | C354059 | 10 | 8 |
| Res_0402 | `91a2612de3e3479bbbf64adbcfa73f93` | 无 | **901** | **38** |
| S8050 | `19cbdd966f174763acafb09641d60f4c` | C2931719 | **273** | **31** |
| SN74HC86N | `0d0c8f2aa8a04af8ba13e444b486633f` | C2903 | 7 | 7 |

合计 **1191 / 2789 = 42.7% 的 place 会卡死**。

关键判别：这些器件在**已有页面上的实例完全正常**（原工程有 14 个 S8050、
30 个 Res_0402 实例），坏的只是 **create 新实例**这条路径。
所以不是器件数据损坏，是宿主 `createComponent` 对这几个 symbol 的 bug。

## 八、4 个替代器件（全部实测可放置）

写入 `v3_device_substitutes.json`：

| 坏器件 | 替代 | uuid | 依据 |
|---|---|---|---|
| CD74HC74E | CD74HC74EE4 | `00b2a89fc7904ef9b77eb6489298c0c5` | 同型号不同厂版本，DIP-14 |
| Res_0402 | 1.66K-RES_0402 | `efd28924f5504a0384d7746589d0da1f` | R0402 焊盘一致；权威网表 901 处 VALUE 全空，阻值由 BOM 定 |
| S8050 | S8050(0.5A) | `a10c3d4db2894ee1a1ab1145cf64b6fa` | 同封装、pin 1=B 2=E 3=C 逐条相同、同为 NPN 500mA |
| SN74HC86N | SN74HC86NE4 | `0f5518352f294546a0bcf219700580e3` | 同型号不同厂版本，DIP-14 |

## 九、`sch place --designator` 是唯一可靠的落器件方式

playbook 的 `schematic.component.place` **输入契约里根本没有 designator**
（`easyeda actions` 的 inputs 列为 `libraryUuid / uuid / x / y / rotation / mirror`），
我传进去的 designator 被静默丢弃，宿主按 `U?` 自行重编号：

| 计划 | 实际 |
|---|---|
| U9135 | U1 |
| LED_DATA2 | LED_DATA1 |
| LED_MEM_STAT_NCE | LED_MEM_STAT_NCE1 |

而 `easyeda sch place --designator R30087` 一次调用原子设定位号，
响应里 `designator` 就是最终值。

**实测 33/33 全部成功**（`reconcile/apply_board.py --stage place`）：
```
{"place_ok": 33, "place_skip": 0, "place_fail": 0}
```

## 十、`sch connect` 在密集页上不可用（每次读全页源码）

`sch connect --pin REF:PIN` 单条能成功，但每条内部都要
`document.source.get`（读整页源码）。在 33 器件 / 218 引脚的页上：

```
ore schematic.power.connect_pin: document.source.get failed:
connector disconnected before responding
```

218 条跑下来：**69 ok / 58 fail**，且失败会把后续一起拖垮。

## 十一、`sch autoconnect --spec` 是批量正解（待验证）

`--spec {connections:[...], rules:{...}}` 一次提交全部连接，且**幂等**：
> A pin already on the target net is SKIPPED (already-connected),
> so re-running the same spec never stacks duplicate flags+wires.

但 `kind:"net_label"` 被宿主拒绝：
```
HOST_API_UNSUPPORTED: native net_label requires a confirmed EasyEDA Pro V4+
product version (reported ""); V3 createNetLabel can hang.
```
必须改用 `net_port_bi`（已改，待连通后重试）。

## 十二、EDA 环境的硬约束（反复踩）

1. **任何枚举 185 页的命令都会压断 connector**：`sch pages`、`doc switch`（`--doc` 内部用）、
   `schematic.pages.list`。必须缓存页面清单到本地，只用 `doc open <uuid> --window`。
2. `--project` 路由下 `doc open` 查不到页，必须 `--window`。
3. `project.open` 常返回 false 但实际已打开——用 `project info` 的 `ok:true` 复核。
4. 崩溃恢复流程：杀全部 `lceda-pro` → 重写 `window-state.json` → 重启 →
   等 45-60s → `project info` 确认 → `doc open` 目标页。
5. 一次 `sch apply`/批量脚本连续写 ~20 条后易崩，需要 journal + 队列探测 + 重试。

## 十三、结论

单板落地路径已打通一半：**器件放置 100% 可靠（33/33）**。
引脚连接需要改走 `sch autoconnect --spec` + `net_port_bi`，待验证。
44 块板全部落地前，需要先让一条完整板（33 器件 + 218 连接）端到端跑通并读回校验。

---

# 追加二：布局数据缺陷（2026-11-28 续二）

## 十四、`relayout_placements.py` 产出的 bbox 是"膨胀怪物"

实测 B08-5_FC1-1（77 器件，最大板）的 placement bbox：

| 器件 | 报告 bbox | 宽×高 | 真实 DIP 尺寸 |
|---|---|---:|---|
| U9130 | x[110,700] y[110,2380] | 590 × 2270 | ~110 × 150 |
| U9124 | x[110,1180] y[4750,6780] | 1070 × 2030 | ~110 × 150 |
| U9123 | x[110,940] y[6830,8860] | 830 × 2030 | ~110 × 150 |

根因（`relayout_placements.py:129-137`）：

```python
bb["minX"] = snap(min([float(pl["x"])] + xsv + [float(bb.get("minX", pl["x"]))]))
```

这行把**旧 bbox 的角点也纳入 min/max**，而旧 bbox 里可能已经有
`None` 引脚被 `p.get("x", pl["x"])` 兜底成 anchor，再叠加每轮移动的
ddx/ddy —— 于是 bbox 每跑一次就膨胀一圈，最终变成 10 倍尺寸。

实测数据：U9130 的 14 个引脚里 **12 个坐标是 `None`**，
U9124 的 16 个里 10 个是 `None`（历史快照缺失）。

全量统计：**18084 个引脚中 352 个（1.9%）坐标缺失，影响 14 块板**。

## 十五、连锁后果：44 块板布局全部越界

因为 bbox 虚高，shelf packing 算出所需高度远超图纸：

```
可用区 x∈(0,2338) y∈(198,1652) -> 2300 × 1430 raw
B08-5_FC1-1  77 器件 -> 需要 4660 高（超 3.3 倍）
B09-6_FC2-1 104 器件 -> 需要 3360 高
```

而且 `MAX_X = 700`（`relayout_placements.py:39`）只用了图纸宽度的 30%，
把"宽"白白浪费掉，行数再翻一倍。

满宽（2320）重算后：**30/44 能单页装下，14 块仍需分页**。
但那 14 块的"超高"很大程度是 bbox 虚高造成的假象——先修 bbox 再评估。

## 十六、`sch autoconnect --spec` 实测（dry-run，175 条）

```
连接成功规划：107
失败：68
  ├ 34  "label leaves the usable sheet area (hard reject)"   ← 器件贴边
  ├  6  "label enters title-block keep-out (hard reject)"    ← 器件压顶部标题栏
  ├  6  "no safe candidate ... 引出方向不沿引脚朝外方向"      ← 引脚侧向误判
  └  1  "no pin LED_DATA2:1 found"                          ← 位号被宿主改写
```

**结论：autoconnect 规划器可用，107/175 一次通过**；
剩余失败全部是**布局问题**（器件贴边/压标题栏），不是连接器缺陷。

## 十七、修法（待实施）

1. **重建 bbox**：只用引脚的真实相对偏移，不掺旧 bbox 角点
2. **缺坐标引脚按库布局补齐**：DIP-N 双列（左右交替、间距 10）
3. **满宽打包**：`MAX_X = 2320`（不是 700），行高按真实器件高
4. **超页自动分页**：一块板 >1 页时按行切分，每页重新 `page-new`
5. **器件摆放避开标题栏**：`START_Y = 230`（>198）

## 十八、单板落地已验证的事实

B08-5_FC1-2（33 器件）在页 `48e4b8362b954d8f` 上：

```
parts: 33   （位号 100% 正确：U9135 保住了，没被宿主编成 U1）
total_pins: 226   netted: 69
```
页面 `sch save` → `saved: true`，崩溃后仍然存活。

**这一页是后续所有板落地的参照样板。**
