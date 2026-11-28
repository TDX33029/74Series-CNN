# 落地路径已打通（2026-11-28 决定性验证）

## 一、结论：单页端到端跑通了

B08-5_FC1-2 第 0 页（11 器件 + 64 脚连接器）在 A4 图纸上：

```
parts  = 11 / 11        器件全部落地
netted = 137 / 173      连接 79% 已持久化
位号   = 7 / 11         4 个被宿主重编号（可最后修）
```

**关键：EDA 完整重启后，137 条连接一条没丢。**
这证明「分批连接 + 每批 save」的抗崩策略有效。

## 二、四个决定性发现

### 1. 图纸是 A4，可用区只有 1170 × 825

```
$ easyeda sch list --include-bbox
sheet: Drawing-Symbol_A4  bbox = {minX:0, minY:0, maxX:1170, maxY:825}
```

之前所有布局按 2338×1652 算（约 2 倍），导致 `autoconnect` 的 137/142 条
报 `label leaves the usable sheet area (hard reject)`。
修正后可连接率从 18% 升到 79%。

**这是本项目最重要的隐藏约束。**

### 2. A4 单页只能放 12-22 个器件

DIP 器件含标记净空约 270×230 raw，可用区 1090×670。
44 块板 → **175 页原理图**（每板 2-6 页）。
API 无法改图纸尺寸（`sch_Document` 只有 9 个方法，无 size 设置；
`modifySchematicPageTitleBlock` 只管标题栏文字）。
所以分页是唯一路径，跨页靠同名 net label 合并（`sch nets` 支持全工程跨页审计，
证明 EasyEDA 原生支持）。

### 3. `autoconnect` 必须分批 + 每批 save

一次提交 173 条会跑 60+ 秒并把 connector 拖死，随后的 save 失败 → 连接全丢。
改成每批 25 条 + 每批 save：**137 条全部持久化**。

### 4. 位号改写发生在 save 时，必须是最后一个操作

```
place(--designator X)   → 内存态位号正确
save                    → 宿主重编号（U9135→U1）
后续任何 save           → 再触发一次重编号
```

因此正确顺序：
```
place → rename(内存态) → save → connect(分批 + 每批 save) → rename → save(不再写)
```
最后一次 rename 之后**不能再有任何写操作**，否则位号又被改。

## 三、当前可用的完整流程

```bash
# 1. 布局（离线，44 块板 175 页，0 重叠 0 越界）
python -I reconcile/build_layout.py

# 2. 单页落地（自动处理 connector 死亡）
python -I reconcile/heal_driver.py --board <板> --page <页uuid>
#   内部：restart EDA -> project open -> wait pages -> doc open
#   -> land_board.py: clear -> place -> save -> rename -> save
#                     -> autoconnect 分批 -> 每批 save -> verify
```

## 四、剩余待办

1. **补完 B08-5_FC1-2 第 0 页剩余 36 条连接**（布局冲突，需微调器件位置）
2. **落地第 1 页**（22 器件）
3. 单板两页全部跑通后，批量推 44 块板 / 175 页
4. 清除残留线段（用户要求）
5. 系统级板卡重命名（用户要求）
6. 拆分后真实网表仿真（用户要求）

## 五、给后续的硬规则（踩过的坑）

| 规则 | 原因 |
|---|---|
| 不用 `--doc` 参数 | 内部调 `pages.list` 枚举 188 页，必压断 connector |
| `doc open <uuid> --window <win>` | `--project` 路由查不到页 |
| 不重复调 `sch pages` | 每次枚举 188 页，加剧不稳定 |
| 每次写后 `sch save` | 不 save 的改动崩溃即丢 |
| `primitiveId` 每次重启都变 | 不能用缓存，必须读完就改 |
| `kind` 用 `net_port_bi` | `net_label` 被宿主拒绝（HOST_API_UNSUPPORTED）|
| 4 个坏器件要替换 | `S8050`/`Res_0402`/`CD74HC74E`/`SN74HC86N` 一 place 就 wedge 宿主 |
| 连接器要离左墙 100+ | 左列引脚 dx≈-30，否则标记越界 |
