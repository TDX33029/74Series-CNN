# V3 落地关键突破：布局求解器的正确输入契约（2026-11-28）

## 一句话结论

`easyeda sch compose` **不是**落地通道（连本工程历史产物都通不过它）；
`easyeda sch layout-plan` 才是官方内置的自动布局器，而它的输入有两处
必须精确满足、否则搜索会以"候选预算耗尽"失败的关键契约。

## 一、`sch compose` 为什么走不通

`plans/B04-2A_CONV1/compose_result.txt` 里写着：

```
EXIT=0 (compose without --playbook); --playbook variant needs --before snapshot
```

这个 `EXIT=0` **是 shell 管道末端的退出码，不是 compose 的**。
直接对历史产物 `plans/B04-2A_CONV1/composition_compact.json` 跑 compose：

```
$ easyeda sch compose --from plans/B04-2A_CONV1/composition_compact.json --out /tmp/x.json
module module-B04-2A_CONV1: wire bridge CB_LAT_D1/N2N2666
```

**结论：那份 composition 从未通过 compose。** 围绕它做的所有
"每个引脚独立择向择长"的参数搜索（约 25 轮、894→293→226→83→2 的重叠下降）
都是在优化一条根本不通的路。

## 二、`sch layout-plan` 是正确通道

证据：`plans/B04-2A_CONV1/layout_plan_report.json` 里

```json
{"status": "planned", "phase": "complete",
 "layoutMode": "net-labels",
 "diagnostics": [{"routing": {"strategy": "directional-grid-a-star-v1",
                              "maxExpandedNodes": 200000,
                              "maxNodesPerAttempt": 50000}}]}
```

它自带 A* 布线器、符号避碰、NC 处理，输出可直接喂 compose。

## 三、两处致命契约（不满足则搜索必然失败）

### 契约 1：引脚的 `rotation` 必须按"贴在 bbox 哪条边"判定

`layout-plan` 用 `rotation` 判断引脚的**朝外方向**，据此给引线找出口。
缺失时它报：

```
pin 2 has ambiguous/unknown measured outward side
```

**错误做法**（我最初用的）：按"引脚相对器件中心的方向"推断。
DIP 侧列引脚常常 |dx| 远小于 |dy|（例：U7082 的 A15 在左侧却离上下边更近），
会被误判成朝上/朝下，导致出口方向错误。

**正确做法**：按引脚到 bbox 四条边的距离取最小者：

```python
d_left  = abs(px - bb["minX"])   -> rotation 180
d_right = abs(px - bb["maxX"])   -> rotation 0
d_bot   = abs(py - bb["minY"])   -> rotation 270
d_top   = abs(py - bb["maxY"])   -> rotation 90
```

EasyEDA 的 stored rotation 循环是 `right=0, up=90, left=180, down=270`。

### 契约 2：`bbox` 必须是「符号本体」，引脚要伸出本体之外

这是最隐蔽的一条。

`gen_composition.py` 产出的 bbox 是**引脚外接框**，于是引脚正好落在
bbox 边界上（U7082：bbox x[370,470]，引脚 x=370/470）。

后果：求解器认为 28 个引脚都没有朝外的出口，每次都在同一个器件处

```
last placement conflict: component cmp-U7082 (U7082)
placement search candidate-budget after 2939 candidates
```

换 `direct` 还是 `module_port`、换初始位置疏密、加大预算，**都在 2939
候选处失败同一器件** —— 因为约束本身无解。

对照黄金样例 `plans/B04-2A_CONV1/layout_plan_input.json`：

```
LED21002 bbox = {minX:90, minY:90, maxX:120, maxY:115}
pin1 = (100, 120)   <-- y=120 在 bbox 的 maxY=115 之外
pin2 = (100,  80)   <-- y=80  在 bbox 的 minY=90  之外
```

**引脚明确在 bbox 之外。**

修法：把 bbox 四周内缩（`PIN_OUT = 10`），并对小器件自适应
（SOT-23 bbox 只有 20×30，硬缩 10 会退化，取 `min(10, w/4, h/4)`）。

修正后效果（B04-3_CONV1-1，21 器件 / 133 网）：

| 版本 | 结果 |
|---|---|
| bbox = 引脚外接框 | 50000 候选，4 次回溯，卡在 U7082（第 2939 候选） |
| bbox 内缩 10（自适应） | 50000 候选，**9 次回溯**，推进到 U7090 |

回溯次数翻倍、卡点后移，证明契约 2 是真实的瓶颈。

## 四、为什么 `module_port` 对 64 脚连接器在数学上不可行

`module_port` 语义是"每个已连引脚各自带一个标记"。
标记的实际渲染宽度约 50 raw（含文字带），而：

| 器件 | 已连引脚 | 符号周长 | 标记所需周长（50/脚） |
|---|---|---|---|
| J_B04031（2×32 排针） | 64 | 780 | **3200** |
| U7081（28 脚 EPROM） | 28 | 500 | 1400 |
| U7065（20 脚 DIP） | 20 | 360 | 1000 |

**所有器件的标记需求都远超符号周长**，只能靠多圈不同 offset 错层。
这在密集 DIP 上（引脚间距 10 < 标记高 12+）根本排不开。

因此 `net-labels` / `module_port` 档位对这类板**结构上不可用**；
可行档位只剩：

1. `direct` —— 真实导线，不占标记空间（但要求线树无交叉，求解器负担重）
2. `local_power` / `local_ground` —— 整网一个符号（GND/+5V/+VLED 已用此档）

## 五、当前参数选择（`reconcile/gen_layout_plan.py`）

```python
# netPolicies
GND            -> local_ground     # 整网一个符号
+5V / +VLED    -> local_power      # 整网一个符号
其余全部        -> module_port      # 待验证：可能需要改 direct

# bbox
内缩 min(10, w/4, h/4)，保证引脚在外且本体不退化

# maxCandidates
1000000（上限）
```

## 六、后续待验证

1. 1M 预算下 21 器件小板能否求解成功（进行中）
2. 若 `module_port` 仍因标记密度不可行，切换到全 `direct`
3. 求解成功后，把 layout-plan 输出喂 compose，验证能否生成可 apply 的 playbook
4. 单块板端到端打通后，再批量推进 44 块

## 七、附带发现

- `layout-plan` **确实是纯离线**：EDA 窗口存在与否，报错内容与耗时一致，
  不会挂起。之前误判为"卡住等 daemon"是别的进程干扰。
- `gen_layout_plan.py` 需要防御性处理：少数板的 composition 里存在
  `x`/`y` 为 `null` 的引脚（历史快照不全），`float(None)` 会崩。

## 八、后续实测补充（2026-11-28 补记）

### 8.1 `--net-labels` 显式 flag 优于 JSON 里的 layoutMode

`layout-plan --net-labels` 是独立 flag，语义是"每件独立命名后按包络分行摆放，
不设纸张上限"，且明确"direct/attachment 的绘图直连要求由这个显式选择替代"。
它不能与 `--unbounded` 同用（互斥）。

### 8.2 IR 的 bbox 完全不可靠 —— 必须由引脚位置反推本体

实测两个反例：

| 器件 | IR bbox | 实际引脚 | 问题 |
|---|---|---|---|
| U7090（16脚DIP） | x[420,500] y[500,620] | x=410/510, y=500..620 | 引脚在左右之外，**又有引脚贴在下上边界上**，同时命中 3 条边 → 判不出朝外方向 |
| LED_S34_C0（2脚） | minX=252 **>** maxX=248 | 两脚同 x=250 | bbox **负宽度**（退化） |

正确做法（`_body_box`）：由引脚实测坐标反推本体矩形
- 双列（x 跨度 > 20）：体宽取两列之间，`[max(左列)+10, min(右列)-10]`
- 单列（x 跨度 < 1）：人为给 `±10` 宽
- 纵向同理；任何一边退化则退回"引脚中心 ±10"

修正后 44 块板输入里 **0 个退化 bbox**。

### 8.3 `net-labels` 对 28 脚 DIP 结构性不可行（实测确认）

修正几何后，`--net-labels` 在 B04-3_CONV1-1 上报：

```
component cmp-U7081 (U7081) net-label naming:
net /B04_S07_CONV1/C1_P3_4 has no safe naming lead for island at pin 16 (50,-55)
```

U7081 是 28 脚 DIP，右侧一列 14 个引脚，**间距仅 10 raw**，
而每个标记需要约 50 raw 的横向空间并带一段非零引线。
14 个标记在 14×10=140 raw 的竖直空间内无法排开（需要 14×50=700）。

**结论：`net-labels` / `module_port` 档位对密集 DIP 不可用。**
可行档位只剩 `direct`（真实导线，不占标记空间）。

### 8.4 待验证：`direct` 的可行性

`direct` 已切换到 123 个 direct 网 + 3 个 local_* 网，
求解时间显著变长（首次 300s 超时，说明它真在做 A* 布线而非立即判死）。
正在用 `--report` 跑完整求解，观察能否收敛。
