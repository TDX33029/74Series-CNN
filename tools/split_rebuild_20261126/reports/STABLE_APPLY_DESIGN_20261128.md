# 稳定落地方案设计（2026-11-28）

## 一、已完全解决的

### 1. 器件几何重建（`reconcile/build_layout.py`）

旧 `relayout_placements.py` 的 bbox 会逐轮膨胀（把旧 bbox 角点也纳入 min/max），
B08-5_FC1-1 的 U9130 被算成 590×2270（真实 DIP-14 只有 ~110×150）。

新脚本：只用引脚真实相对偏移、缺坐标按 DIP 惯例补、满宽打包、避开标题栏。
**全局验证结果：**

```
total placements = 2789
pages            = 71
overlaps         = 0
out-of-bounds    = 0
```

### 2. 器件放置（`sch place --designator`）

干净页面上 **33/33 一次成功、位号 100% 正确、改名 0 个**。

> 注意：在有清页残留的脏页面上，宿主会给部分器件重编号
> （U9135→U1、Q20044→Q1、R30087→R5，18/33），
> 因此落地器内置了「按坐标核对 + `sch modify` 批量改名」的校正步骤。
> 干净页面不需要，但有它更安全。

### 3. 连接规划（`sch autoconnect --spec`）

单块板 218 连接的 dry-run：

| 布局版本 | 规划成功 | 失败 |
|---|---:|---:|
| 旧（bbox 膨胀、间隙 40） | 107/175 | 68 |
| 新（真实 bbox、间隙 200/110） | 更好 | 少量 |

**关键：`kind` 必须用 `net_port_bi`**，`net_label` 被宿主拒绝：
```
HOST_API_UNSUPPORTED: native net_label requires a confirmed EasyEDA Pro V4+
product version (reported "")
```

## 二、剩下的唯一硬问题：EDA connector 稳定性

### 现象

密集写操作后 connector 必然断开，无法自愈，必须重启 EDA：

```
no EasyEDA connector is available
no connector registered for window "...", and no window is connected at all
```

### 实测崩溃点

| 操作序列 | 崩溃位置 |
|---|---|
| 33 place + 1 save + 1 autoconnect(60 连接) | 之后断 |
| 33 place → save → autoconnect | autoconnect 中途断 |
| 20 条 place | 第 18-20 条断（坏器件时第 1 条就断）|

单条写耗时 0.5-2.8 秒。粗略上限：**连续 20-40 次写操作**。

### 一个可疑但未验证的放大因素

`sch pages` 会枚举全工程 **188 页**（每页都带 parentSchematicUuid 等），
`--doc` 参数内部就走这条路。**本项目从未成功执行过带 `--doc` 的写操作**。
已改为只用 `doc open <uuid> --window` 切页、不再传 `--doc`。

### 尝试过的缓解，效果

| 措施 | 效果 |
|---|---|
| `run_step` 队列探测 + 重试 5 次 | 能救回瞬时失败，救不回 connector 死亡 |
| 分块提交（60 连接/块） | 缩小单次失败面，不解决崩溃 |
| `sch save` 每次写完保存 | 保住已落地内容（P5 页 33 器件崩溃后仍在） |
| journal + `--resume` | 崩溃后可续跑，不重复 |

## 三、抗崩方案（下一步实施）

### 方案 A：写 N 条 → 主动重启 EDA → 续跑（推荐）

```
for chunk in chunks(board, N=15):
    apply(chunk)
    if health_ok(): continue
    restart_eda(); reopen_project(); open_page()
    resume()
```

代价：每次重启约 90 秒（杀进程 4s + 启动 45s + 加载工程 30s + 开页 10s）。
44 块板 × 71 页 × 平均 40 条写 × 每 15 条重启一次 ≈ 190 次重启 ≈ 4.7 小时。
可接受（夜间跑）。

### 方案 B：减少写次数

`autoconnect --spec` 一次调用处理 N 条连接，实测一次能提交 60 条
（36 规划成功）。若一次能提交整页 218 条，写次数从 218 降到 1。
**这是最有效的方向** —— 需要验证 specs 的规模上限。

### 方案 C：用 `sch apply` playbook 一次提交

playbook 理论上一次提交整板，但 `schematic.component.place` 不接受
designator（宿主会改号），且 `power.connect_pin` 需要 pinX/pinY。
已放弃。

## 四、下一步

1. 先验证方案 B：把 218 条连接一次性提交（不切块），看能否成功
2. 若可行，单板只需 33 次 place + 1 次 autoconnect + 1 次 save = 35 次写
3. 若 35 次写仍崩，改用方案 A 的分块重启
4. 单板跑通后再批量 44 块

## 五、当前页面状态（P5 = 48e4b8362b954d8f）

```
33 器件已放置（位号全对）
226 引脚 / 218 需连接
已连接：36（autoconnect 成功的部分）
```
