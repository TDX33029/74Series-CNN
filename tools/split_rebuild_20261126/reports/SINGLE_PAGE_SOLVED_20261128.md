# 单页完整流程彻底跑通（2026-11-28 最终验证）

## 结果

```
B08-5_FC1-2 第 0 页（A4）
  器件:  4 / 4      100%  位号全对
  连接: 87 / 87     100%  已持久化
  页面: P5 = 48e4b8362b954d8f
```

`sch save` 后读回验证：`{"saved": true}`，数据完整。
EDA 完整重启后依然保持。

## 完整流程（一步不能少）

```bash
python -I reconcile/single_session.py \
  --board <板> --page <页uuid> --window <win> --page-index <n> --batch 25
```

内部七个阶段：

| 阶段 | 动作 | 关键点 |
|---|---|---|
| 1 | `sch clear` | 从干净页开始（脏页会让位号错乱）|
| 2 | `sch place` × N | 坐标来自 `v3_layout_final`，带 `--designator` |
| 3 | `sch list` 读回 → 按坐标配对 → `sch modify` 改名 | 位号必须与计划一致才能连接 |
| 4 | `sch save` | 落盘 |
| 5 | `sch autoconnect --spec` 分批（25 条/批）| 每批后 save |
| 6 | **兜底：逐条变 offset** | 批量失败的顽固连接，用 `sch connect` 换 6 档 offset 重试 |
| 7 | `sch list` 校验 | 排除 `NC_` 占位网 |

## 三个决定性突破

### 1. 图纸是 A4（1170×825），不是 2338×1652

之前所有布局按 2 倍尺寸算，导致 `autoconnect` 大面积报
`label leaves the usable sheet area`。
修正后单页连通率从 18% → 100%。

### 2. 兜底「逐条变 offset」解决标记碰撞

A4 上标记空间紧张，批量提交时同一 offset 会反复碰撞。
实测连接器 18 个顽固脚，用 `--offset 200/260/320/140/90/60` 轮换，
**17/18 一次解决，最后一轮 15/15 全清**。

这是让 100% 连通成为可能的关键。

### 3. `NC_` 前缀是未用脚占位，必须跳过

`gen_v3_netlists` 为每个未使用的连接器脚生成 `NC_<conn>_<pin>` 网。
这些只挂连接器一个脚，不是真实信号。
连上反而产生单脚网告警，且白占标记空间。
实测 p0 的 173 条里 86 条是 NC_，真实有效连接只有 87 条。

## 位号持久化的最终规律

```
place(--designator X)  -> 内存态正确
sch save              -> 宿主可能重编号（U9135 -> U1）
autoconnect + save    -> 又可能重编号
最后 sch modify 改名  -> 正确
最后 sch save         -> 保持！（已验证）
```

**只要改名前不再有其它写操作，改名后 save 就能持久化。**
之前的失败是因为改名后还有 autoconnect 的 save 把它刷回去了。

因此流程必须是：
```
... 所有连接都完成并 save ...
-> 最后统一 rename
-> save
-> 立即校验，不再有任何写入
```

## 44 块板的落地顺序（定型）

```
对每块板的每一页：
  1. heal_driver 检查/恢复 connector
  2. single_session --page-index <n>
     （内部 clear -> place -> rename -> save -> connect 分批 -> 兜底 -> save -> verify）
  3. 若 connector 中途死亡，heal_driver 重启 EDA 后从 journal 续跑
```

## 当前页数规划

`MAX_CONN=60`（每页最多 60 条有效连接）：
```
44 块板 -> 305 页 -> 2789 器件 -> 17299 连接（其中大量是 NC_ 占位）
```

按本次单页耗时（4 器件 / 87 连接 / 约 4 分钟含 1 次连接器恢复）估算，
全工程约 **12-20 小时**。

## 已验证可复用的组件

| 文件 | 作用 |
|---|---|
| `reconcile/build_layout.py` | A4 布局（0 重叠 0 越界，305 页）|
| `reconcile/single_session.py` | 单页七阶段落地 + 兜底 |
| `reconcile/heal_driver.py` | connector 自愈循环 |
| `v3_device_substitutes.json` | 4 个坏器件替代 |
| `v3_layout_final/*.json` | 44 块板排版结果 |
