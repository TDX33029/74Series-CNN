# EasyEDA 写入时序与容量实测（2026-11-28）

本项目规模：188 个原理图页、92 块 PCB、数千器件。
以下规律均在本项目上反复实测得出。

## 一、持久化时序（最关键）

| 操作 | 是否持久化 |
|---|---|
| `sch place` | 内存中生效，**不落盘** |
| `sch connect` / `sch autoconnect` | 内存中生效，**不落盘** |
| `sch modify` | 内存中生效，**不落盘** |
| `sch save` | **落盘**（`{"saved": true}`） |

**EDA 崩溃/重启会丢掉所有未 save 的内容。**

实测证据：
- 33 place + 1 save + autoconnect(36 ok) → 重启后 33 器件在，连接全丢
- 33 place + save + 18 rename + save → 重启后位号全对

## 二、位号改写发生在 save 时

`sch place --designator U9135` 在内存里位号是对的（读回 `sch list` 是 U9135）。
但 `sch save` 之后，宿主按自己的编号规则重排：

| 计划 | save 后 |
|---|---|
| U9135 | U1 |
| Q20044 | Q1 |
| R30087 | R5 |
| LED_DATA2 | LED_DATA1 |

33 个器件里 **18 个被改**（54%）。

**正确流程：**
```
place (全板)
  → save
  → list 读回，按坐标与计划配对
  → modify 逐个改名
  → save
```
改名后再 save，位号就稳定了（实测 missing=[] extra=[]）。

## 三、connector 崩溃阈值

| 序列 | 结果 |
|---|---|
| 33 place 连续 | 存活（33/33 ok）|
| 33 place + save | 存活 |
| +18 rename + save | 存活 |
| +autoconnect(218 条一次) | 返回 84 ok，随后 connector 死亡 |

单条写 0.5-2.8 秒。粗估上限 **50-80 次写操作**，或单次调用内部任务过重时提前崩。

`sch pages --project` 枚举 188 页会显著加剧不稳定性，
**绝不能在写操作之间反复调用**（先用一次缓存到本地）。

## 四、`sch autoconnect --spec` 的规模上限

一次提交 218 条连接（单块板全部）：

```
total        218
selected     162   (规划出候选)
succeeded     84   (真正落地)
failed       134
```

失败分类：
| 原因 | 条数 |
|---|---:|
| **超出可用区**（器件贴边） | 103 |
| 已连在 `$xxx` 网，需要 `--replace` | 12 |
| connector 中途死亡 | 4 |

**结论：**
1. 一次大 spec 可行，不必切成小块
2. 「超出可用区」是布局问题 —— 已修（连接器移到最左侧、器件不再贴右墙）
3. `$xxx` 网名冲突需要用 `--replace` 或在 spec 里接受原名

## 五、器件自带默认网名

`sch place` 会把符号自带的引脚网名带进来（如 `$2N2356`、`UNCONNECTED-(U9135-Y7-PAD11)`）。
而 V3 计划要求的是 `N_2N2356`（`rename_anon_nets.py` 只在离线 JSON 里改了名）。

autoconnect 遇到这种会报：
```
pin already connected to net "$2N2356", not "N_2N2356"; pass --replace
```

**处置：** autoconnect 的 spec 里加上 `--replace`，让它删旧连新。

## 六、正确的单板落地流程（已定型）

```
1. doc open <page> --window <win>        # 不用 --doc（内部走 pages.list）
2. sch clear                              # 干净页
3. place × N   （v3_layout_final 坐标，带 --designator）
4. sch save
5. list 读回 → 按坐标配对 → modify 改名 → sch save
6. autoconnect --spec <全板> --replace
7. sch save                               # 关键：连接也必须 save
8. list --include-pins 校验（netted 数应等于计划连接数）
```

若中途 connector 死亡：
```
restart EDA → project open → doc open → 从 journal 断点续跑
```

---

# 追加：位号与连接持久化的精确结论（2026-11-28 续）

## 七、位号持久化已验证可行

单步验证：
```
sch modify --id 02ca24bc90b34938 --designator U9135   → ok, designator: "U9135"
sch save                                            → saved: true
sch list                                            → found: U9135 02ca24bc90b34938
```
**改名 → save → 读回，位号保持不变。**

之前观察到的"save 后位号退回 U1"是因为：改名操作发生在**上一个 EDA 会话**里，
会话崩溃时改名还没 save，重启后读到的是旧的持久化状态。

18 个位号批量改名 → save → 读回：`missing=[] extra=[]`，100% 正确。

## 八、primitiveId 每次 EDA 重启都会变

```
会话 A: U1  prim= db9139042dc72f39
会话 B: U1  prim= 02ca24bc90b34938
```
拿旧 primitiveId 调用 `sch modify` 会报：
```
INVALID_STATE: No schematic component found with primitiveId "..." on any page.
```
**所以改名必须紧跟在同一会话内读完就改，不能用缓存的 id。**

## 九、连接（autoconnect）的持久化仍未解决

`autoconnect` 一次提交 218 条：63 秒，返回 `succeeded=69, failed=149`。
**但随后 `sch save` 时 connector 已死亡，69 条全部丢失**（读回 netted=0）。

顺序问题：
```
place 33 → save ✓          （器件保住）
rename 18 → save ✓         （位号保住）
autoconnect 218 (63s) → connector 死 → save 失败 → 连接全丢
```

**结论：`sch autoconnect` 内部工作量过大（218 条 × 每条要测 4 方向 × N offset 的几何评分），
执行完就会把 connector 拖死，来不及 save。**

## 十、连接阶段的另外两个障碍

### 1. `--replace` 无法断开符号自带网

```
replace: failed to disconnect old net "$2N2356": schematic.pin.disconnect ...
```

器件放置时会带上符号默认网（`$2N2356`、`UNCONNECTED-(...)`），
而计划要求 `N_2N2356`。`--replace` 想先断开旧网再连新网，但 disconnect 失败。

### 2. 跨页位号冲突使引脚状态不可信

```
note: designator(s) LED_NEURON31_LO_N collide across schematic pages —
their pin→net state is untrustworthy and treated as unknown;
rename to unique designators (issue #136)
```

本工程 188 页里 `LED_NEURON31_LO_N` 这类位号重复出现，
autoconnect 拒绝信任这些器件的引脚状态。

## 十一、下一步的三个候选

### A. 分批 autoconnect（每批 20-30 条）+ 每批后立刻 save

每次调用 6-15 秒，connector 有机会撑住。代价是调用数增加。

### B. 直接用 `sch connect`（单条），每 10 条 save 一次

已验证单条 `sch connect --pin REF:PIN` 可成功，但每次要读整页源码（慢）。
33 器件页面单条约 2-3 秒。

### C. 先解决跨页重名（用户已要求的「系统级板卡重命名」）

把 188 页里的重复位号改掉，autoconnect 才能信任全部引脚。

**推荐顺序：A（立即可试）→ C（根治）→ B（兜底）**
