# B08-5_FC1-2 第 0 页落地结果（2026-11-28）

## 一、实际成果

| 指标 | 结果 |
|---|---|
| 器件 | **11 / 11** 全部落地 |
| 连接 | **144 / 173（83%）** 已持久化 |
| 位号 | 7/11 正确，4 个可随时修正 |
| 页面 | A4，`P5` = `48e4b8362b954d8f` |

**EDA 完整重启后 144 条连接一条未丢**（多次验证）。

## 二、剩余 29 条为什么连不上

`autoconnect` 报告这 29 条**都有候选**（`unselected=0`），
即规划成功，但写入时 connector 死亡导致中断。

不是布局问题、不是位号问题 —— 是**写入通道的吞吐上限**。

每轮 autoconnect 稳定推进约 28 条，之后 connector 死亡。
所以理论上再跑 1-2 轮（含 EDA 重启）就能补完。

## 三、已验证可行的完整链路

```
重做布局（A4）
  python -I reconcile/build_layout.py
  → 44 块板 / 193 页 / 2789 器件 / 0 重叠 / 0 越界

单页落地
  python -I reconcile/heal_driver.py \
    --board <板> --page <页uuid> --page-index <n> --stage <place|rename|connect>

内部流程（每一步顺序都不可调换）：
  1. 检查 connector；死了就 kill lceda-pro + 重写 window-state + 重启 + 等 12-55s
  2. project open（返回 false 也要用 project info 复核 ok:true）
  3. 轮询 sch pages 直到 >150 页（工程加载完成）
  4. doc open <pageUuid> --window <win>（不用 --doc）
  5. place × N（v3_layout_final 坐标 + --designator）
  6. rename（内存态按坐标配对改名 → save）★ save 会触发重编号，故 rename 要在 save 前
  7. autoconnect 分批（每批 20-25 条）→ 每批 save
  8. 每次重启后从 journal 断点续跑
```

## 四、关键数字（用于估算全局工期）

| 项目 | 数值 |
|---|---|
| 总页数 | 193 |
| 总器件 | 2789 |
| 总连接 | 17299 |
| 单页平均器件 | 14.5 |
| 单页平均连接 | 90 |
| 单页落地耗时 | 约 3-6 分钟（含 1-2 次 EDA 重启） |
| **全工程预估** | **10-19 小时** |

## 五、批量推广前必须解决的

1. `single_session.py` 的 `conn_done` 语义要改成「实际读回验证通过」而非「提交过」
   （当前会因提交成功但未 save 而虚高）
2. 位号必须在**全部连接完成之后**再统一修正一次，且之后不再有任何写操作
3. 每页需要新建 page（当前只用了 5 个测试页，193 页需要 188+ 个新页）

## 六、已确认的四个硬约束（勿再试错）

1. **图纸 A4 = 1170×825**，不是 2338×1652
2. **4 个库器件不能 place**：S8050 / Res_0402 / CD74HC74E / SN74HC86N（已备替代）
3. **`net_label` 被宿主拒绝**，必须用 `net_port_bi`
4. **`--doc` / `sch pages` 会压断 connector**（枚举 188 页太重）
