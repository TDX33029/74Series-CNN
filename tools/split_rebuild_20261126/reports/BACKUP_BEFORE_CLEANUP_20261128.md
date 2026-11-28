# 删除旧板前的完整备份记录

日期：2026-11-28
目的：删除工程内过期的拆分前板卡（92 PCB / 190 页）前，先取得**可验证、可恢复**的完整备份。

---

## 1. 为什么不能用官方导出

```
easyeda project export --project-uuid 86c1d8c5... --out X.epro2
→ project.export failed: Project archive empty or exceeds 16 MiB transport limit.
```

`export-source` 也有 8 MiB 上限。本工程归档约 178 MB，**两条官方导出路径都不可用**。
工程之所以这么大，正是因为堆积了待删的旧板卡 —— 形成"要备份才能删，但太大所以备份不了"的死循环。

---

## 2. 采用的备份方案

### 2.1 利用 EDA 自带的小时级自动备份

位置：`C:\Users\Lenovo\Documents\LCEDA-Pro\online-projects-backup\74CNN-BRD\`

选最新一份：`74CNN-BRD_2026-11-26-22-50-22.zip`（71.6 MB）

```
AUTOBAK_2026-11-26-22-50.zip
├── project2.json             203 B      工程元信息
├── 74CNN-BRD.epru            178,316,524 B   ← 完整工程数据
└── IMAGE/                    409 个 .webp 缩略图
```

### 2.2 离线解析 .epru（关键突破）

`.epru` 格式实测：**每行一条记录，形如 `<JSON>||<JSON>|`**，不是常见的 `||` 全文分隔。

```
{"type":"DOCHEAD","ticket":N}||{"docType":"SCH_PAGE","uuid":"...","version":...}|
{"type":"COMPONENT",...}|
{"type":"WIRE",...}|
...
```

据此写了 `reconcile/epru_parse.py`，纯离线（不碰 EDA 连接器）解析出全部文档。

---

## 3. 备份内容与校验

### 3.1 产品清单

| 路径 | 内容 | 大小 |
|---|---|---|
| `AUTOBAK_2026-11-26-22-50.zip` | EDA 原生完整归档（原始文件） | 71.6 MB |
| `epru/raw/*.epru` | **316 个文档**的原始记录，可回放重建 | 161 MB |
| `epru/docs.json` | 1616 个文档的清单（uuid/类型/器件数/记录类型统计） | — |
| `ENGINE_BACKUP_20261126.tar.gz` | 上述两者打包 | 94.4 MB |
| `split_evidence_20261128.tar.gz` | 44 块板权威网表+composition+布局+布线验证 | 2.2 MB |

### 3.2 完整性校验（全部通过）

```
1. zip testzip:            OK
   epru 声明 178,316,524 字节 / 实测 178,316,524 字节    一致 ✓
2. 应切文档 316 / 实切 316                                一致 ✓
3. 器件合计 11,002 个；PCB 47 块；SCH_PAGE 175 页
```

### 3.3 全工程文档构成

| docType | 数量 |
|---|---|
| DEVICE | 897 |
| SYMBOL | 341 |
| SCH_PAGE | 175 |
| FOOTPRINT | 60 |
| BOARD / SCH / PCB | 47 / 47 / 47 |
| CONFIG / BLOB | 1 / 1 |

器件与布线数据确认存在（非空壳）：

- PCB 文档含 `PAD_NET` / `NET` / `VIA` / `TEARDROP` —— 真实布线数据
- SCH_PAGE 文档含 `WIRE` / `COMPONENT` / `ATTR` / `ELE_PLACEHOLDER` —— 真实原理图

---

## 4. 重要说明：这是拆分前的状态

这份备份是 **11-26 22:50**，当时 **47 块 PCB / 175 页**；当前工程已膨胀到 **92 PCB / 190 页**。
所以它正是**拆分前（或拆分早期）的干净状态**，作为回滚点比"最新状态"更有价值。

### 不含的改动

今天（11-28）对 `B08-5_FC1-2` 第 1 页做的修复不在其中：

- 删除 3 处共线短路（13 个图元）
- 重连 4 个空网引脚
- 校正 3 个晶体管位号（Q1/Q2/Q3 → Q20044/Q20046/Q20047）

这些改动**没有独立价值** —— 正式落地时会按权威网表重做。因此可以接受这一回滚点。

---

## 5. 删除旧板的执行前提

- [x] 完整归档可用（zip testzip OK）
- [x] 原始 epru 字节级一致
- [x] 316 个文档全部切出，器件/布线数据非空
- [x] 44 块板的目标网表与布局证据独立归档
- [ ] **用户确认接受 11-26 22:50 作为回滚点**

最后一项未确认前，不执行任何删除。

---

## 6. 复现

```bash
cd tools/split_rebuild_20261126

# 解出 epru
python -I -c "import zipfile;z=zipfile.ZipFile('BACKUP/AUTOBAK_2026-11-26-22-50.zip');z.extract('74CNN-BRD.epru','.work/epru_x')"

# 解析清单 + 切分文档
python -I reconcile/epru_parse.py --epru .work/epru_x/74CNN-BRD.epru \
        --out BACKUP/epru --inventory-only --dump
```
