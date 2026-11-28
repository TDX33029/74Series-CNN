# V3 拆板落地：已完成部分与阻塞点（2026-11-28）

## 一、已完成（可验证的成果）

### 1. 拆板方案定稿：48 → 44 块

| 指标 | 结果 |
|---|---|
| 板数 | **44**（原 48） |
| 最大器件占板面积 | **4093 mm²**（板 8200 mm²，占 50%） |
| 最大跨板信号 | **54**（连接器数据脚上限 54） |
| 规划错误 | `verificationErrors: []` |
| 器件覆盖 | 1835 个，零缺失零多余 |
| 网络等价 | 2821 网零差异 |
| 仿真 DUT | 实例 855 条完全一致 |

权威文件：
- `reports/RESPLIT_V3_20261128.json` — 机器可读方案
- `reports/V3_IMPLEMENTATION_GUIDE.md` — 实施指南
- `split_netlists_v3/*.txt` — **44 份权威网表**（每份已验证：1 个连接器 / 64 脚 / 括号平衡）

### 2. 44 块板的完整 composition 已离线生成

链路（全部离线，不消耗 EDA）：

```
split_netlists_v3/<板>.txt          权威网表（PROTEL 2.0）
        ↓  reconcile/gen_v3_partition.py
partitions/V3_ALL_20261128.json     44 块板的器件清单
        ↓  gen_composition.py（读 inventory/conn_*.json 原始 IR 拿几何）
v3_compositions/<板>.json           75 器件 / 112 网 / 293 连接，未映射 0
        ↓  reconcile/patch_device_identity.py
v3_compositions_patched/<板>.json   2789 个器件全部换成 32 位库 UUID
        ↓  reconcile/rename_anon_nets.py
v3_compositions_named/<板>.json     1564 个匿名网($xxx) 改成可标注名
        ↓  reconcile/relayout_placements.py
v3_compositions_laid/<板>.json      按真实 bbox 重新布局
        ↓  reconcile/fill_missing_pins.py
v3_compositions_full/<板>.json      补齐 785 个 NC 引脚，compose 侧完全对齐
```

关键校验：**44 份 composition 的引脚连接数 == 网表引脚数**（例：B04-2_CONV1-1 为 293 == 293）。

### 3. 器件库身份全部确认

26 种 (PARTTYPE, FOOTPRINT) 组合全部在 EDA 库中找到 **32 位 deviceUuid**，
封装名**逐字精确匹配**（`v3_device_identity.json`）。包含此前缺失的 4 种：

```
CD74HC74E    f017e985ca4d46cc97403cf6ffb571f1  C354059
74HC138N     f5b4949506bf42e8a3e67653c4c673a7  C507188
CD74HC85E    c5d8f25a3b8c4daa8a6cd913581da97d  C134106
CD74HC245E   ac4e743e6bb34287a201f1be6a6d3aa2
SN74HC02N    9bda4f4b3fbe41b689cbb4f44f6e12fa
SN74HC688N   64c698fe56314291be3adc5195ea5ce4
SN74HC86N    0d0c8f2aa8a04af8ba13e444b486633f
```

## 二、阻塞点：`sch compose` 的 net-labels 几何校验无法通过

### 现象

`easyeda sch compose` 是唯一能把整块板一次性落地的通道（离线生成计划，
一次 apply）。它的 `connectionMode: "net-labels"` 模式要求：

> 每个已连接引脚必须经**真实引线**到达**同名标记**（net_port），
> 且引线不得共线相接（`wire bridge`）、标记不得压器件（`marker geometry`）。

以 `B08-5_FC1-2`（33 器件 / 218 引脚）为试点，逐轮迭代结果：

| 轮次 | 策略 | compose 结果 |
|---|---|---|
| 1 | 400 网格固定布局 + 统一 up/down flag | marker overlap **894** |
| 2 | offset 25→100 遍历 | 仍 bridge（换网对而已） |
| 3 | 行内奇偶交替方向 | marker overlap 368→375 |
| 4 | 每器件一行堆叠 | marker overlap **142** |
| 5 | 逐引脚自适应选方向+offset | marker overlap **292** |
| 6 | 连接器移到最左 + 左右列分离 | marker overlap **226** |
| 7 | 修正 bbox 覆盖引脚范围 | marker overlap **83** |
| 8 | offset 越过本体宽度 | bridge 1（marker 全清） |
| 9 | 同器件左右分列朝外 | marker overlap **2** |
| 10 | 过滤 NC 占位网 + 极端稀疏布局 | marker overlap **2（不再下降）** |

### 根因

`net_port` 符号的**真实渲染尺寸**（约 90×30 以上，含文字带）远大于 DIP 引脚
间距（10）。当同一器件相邻引脚分属不同网时（例如 GND 与信号网交替），
两个标记在物理上必然重叠——**这不是布局参数问题，是符号尺寸与引脚密度的
结构性冲突**。

子代理期间的实测也印证了这一点：`sch place` 在密集放置时反复触发
`SCHEMATIC_GEOMETRY_INVALID: zero-length-wire` 并伴随 daemon 崩溃。

### 可行的替代路径（尚未实施）

1. **`connectionMode: "direct"` + 真实导线**
   compose 接受 `wires[]`（正交、非零、落网格）。由程序生成线树，
   让每个网用真实导线连通，不依赖 net_port 标记。
   代价：需要自己实现正交布线器（226 引脚 × 44 块板）。

2. **分页**
   44 块板共需约 16 页图纸（已实测总面积 6202 万单位² ÷ 386 万/页）。
   一板多页可降低单页密度，但 `net_port` 与引脚密度的冲突仍在单器件级别，
   分页**不能**解决。

3. **降低 net_port 使用密度：电源网用 power/ground flag**
   GND/+5V/+VLED 用 `kind: power` / `ground`（更小的符号），
   只有信号网用 net_port。黄金样例 `plans/B04-2A_CONV1/composition_compact.json`
   就是混合使用的：63 个 GND flag 中大部分 offset=10 且方向交错。
   这是**最接近已成功经验**的路径，尚未系统实现。

## 三、另一个必须知道的事实

### 原始容器 `B04-2_CONV1` 已从工程消失

- `schematic f67cf7798a6b183d` 的两页 `s07_conv1`(01714cffdc6aa9d2) 与
  `b04_conn`(2a94e517c3c443d1) 在 live `doc ls` 中已不存在。
- 数据未丢失：`inventory/conn_01714cffdc6aa9d2.json` 等 IR 快照、
  以及 `~/.easyeda-agent/checkpoints/86c1d8c5.../01714cffdc6aa9d2/`
  下的历史快照都在，可离线重建。
- 影响：B04-2 组的两块新板需要一个新容器页才能落地。

### 页面命名严重混乱（用户已指出）

185 个原理图页中大量重名：

```
S08_Conv2 × 18    B06_Conn × 18    b09_conn × 15    b08_conn × 15
P1 × 14           s09_fc1 × 12     s09_fc2 × 9      P2 × 8
S06_Argmax × 7    B10_Conn × 7     s17_fc2 × 6      s07_conv1 × 5
```

`easyeda sch list --page s07_conv1` 直接报 ambiguous 并列出 6 个候选 UUID，
**工具本身已无法按名字操作**。这印证了"等拆分落地后必须做一次系统重命名"。

## 四、EDA 环境稳定性

| 现象 | 频率 | 处理 |
|---|---|---|
| `windows: []`（有进程无窗口） | 每次重启后偶发 | 杀 lceda-pro + 重写 window-state.json + 重启，等 50s |
| `a write/document transition is being verified` | 写操作密集后 | 只能杀 daemon + EDA 全部重启 |
| daemon 自行消失 | 每次 EDA 崩溃后 | `easyeda daemon start`（前台会刷 ping 帧，需后台重定向） |
| audit 日志膨胀 | 累计 129MB | 已归档到 `.work_20261128/audit_archive/`（保留 11MB） |
| EDA 内存 | 3.7GB | 未解决 |

**结论：EDA 不适合高频写操作。任何落地方案必须尽量少的写次数**
（`sch apply` playbook 一次提交整板，而不是逐条 place/connect）。

## 五、建议的下一步

优先做 **方案 3（电源网用 power/ground flag + 信号网用 net_port）**，
因为它最接近已经通过 compose 的黄金样例；若仍不收敛，转方案 1（自建正交布线器）。

两者都是纯离线开发，不需要 EDA，可以在 EDA 不可用期间推进。
