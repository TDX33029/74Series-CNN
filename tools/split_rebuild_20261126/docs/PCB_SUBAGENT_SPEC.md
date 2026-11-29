# PCB 器件摆放 —— 子代理作业与验收规范

> 规则源是 `AGENTS.md`（**尤其 K36~K41**）。本文是**派发子代理的作业说明书 + 主控验收清单**。
> 每派一块板，把本文连同「组名 / 板号 / pcbUuid / 器件数」一起给子代理；
> 主控按第四节验收，**绝不采信子代理自报的 PASS**（E5）。

---

## 零、已跑通的事实（不要重新摸索）

主控已在 **B13 板1** 用 `reconcile/pcb_land2.py` 全链路跑通，实测结果：

```
① outline-set 3937.008 x 3228.346 mil (100x82mm)   OK
② stackup set --layers 6 --signal 15..18           OK
③ import-changes rc=0 -> PCB 108 件（104 器件 + 4 连接器）
④ 器件定位 104/104
⑤ 连接器 4/4
⑥ 坐标复核 PASS（108 件全部核到 bbox 中心，容差 2mil）
⑦ 连接器成对 J1-J2=0.00  J3-J4=0.00  y_top+y_bot=3228.00/3228.35
⑧ save saved:true
⑨ doc reload
主控独立复核: pcb dump → partial 字段消失、copperLayers=6
主控独立复核: eda_drc.py → Clearance=0, Connection=570（未布线，正常）
```

**工具已就绪**：`reconcile/pcb_land2.py`，支持 `--group <组> --board <N> | --all | --dry-run`。

---

## 一、铁律（违反即返工）

| # | 规则 |
|---|---|
| L1 | **只摆信号器件的位置**，不布线、不铺铜、不 via-stitch、不 pour-rebuild（F1） |
| L2 | **严禁 autoroute**（D1） |
| L3 | 一切命令带 `MSYS_NO_PATHCONV=1`（D4） |
| L4 | 每次调用**必须显式** `--window <uuid> --doc <uuid>`（D5），不许依赖前台 |
| L5 | **一块板 = 一个全新子代理**，干完即结束；禁止用 SendMessage 追加第二块板（E4） |
| L6 | **任何时刻只有一个代理碰 EDA**（E1）；主控派发前确认上一个已退出 |
| L7 | 坐标单位 **mil**；`pcb list` 的 `x/y` 是 anchor，**比对必须用 `bbox` 中心**（G4/K14） |
| L8 | `--center` 不能同时改 rotation，必须分两步：先 `--patch`，再 `--center`（K7） |
| L9 | 不许改 `pcb_bN.json` 的坐标去"凑"DRC/K 项；坐标是离线装箱+主控独立校验过的产物 |
| L10 | DRC 里**电源网的 Connection Error 属用户负责**，不判 FAIL（F4） |
| L11 | **不许用"迭代收敛残差"的方式推断 CLI 语义**（K40）。`--center` 零偏移，一步到位；残差恒定 = 读到了陈旧 bbox |

---

## 二、作业流程（严格按序，每步留证据）

### 步骤 0：环境确认

```bash
cd /d/Document/tempPrj/74Series-CNN/tools/split_rebuild_20261126
MSYS_NO_PATHCONV=1 easyeda health
```

windowId **只能**从 `found.raw.windows[0].windowId` 取（K33）。
顶层散落的几十个 windowId 是 `writeHealth` 历史统计，按它们挑会拿到已断开的 id。

**哨兵**：必须打印 `window = <uuid>` 且版本 `4.1.105`。取不到就停，报「EDA 未连接」。

### 步骤 1：切工程到目标（最容易漏）

```bash
MSYS_NO_PATHCONV=1 easyeda project info --window <W>
MSYS_NO_PATHCONV=1 easyeda project open --window <W> \
    --project-uuid <该组 uuid> --allow-discard-unsaved --skip-version-check
```

不切工程的后果（K32）：`--doc <pageUuid>` 报 `no document named or with uuid`。
组 uuid 从 `.work/auth/split_projects.json` 的 `<组>.uuid` 取。

### 步骤 2：板框 + 六层（**用户明确要求过，最容易漏**）

```bash
MSYS_NO_PATHCONV=1 easyeda pcb outline-set --window <W> --doc <pcbUuid> \
    --points "[[0,0],[3937.008,0],[3937.008,3228.346],[0,3228.346]]"
MSYS_NO_PATHCONV=1 easyeda pcb stackup set --window <W> --doc <pcbUuid> \
    --layers 6 --signal 15 --signal 16 --signal 17 --signal 18
```

**判据（K41，不许只看返回 ok）**：
- `pcb dump` 输出里 **`partial` 字段消失**（没画时是 `["no board outline drawn yet..."]`）
- `pcb dump` 的 **`copperLayers == 6`**（没设时是 2）

### 步骤 3：同步原理图器件到 PCB

```bash
MSYS_NO_PATHCONV=1 easyeda pcb import-changes --window <W> --doc <pcbUuid>
```

**判据**：`rc=0` 且 `componentsAfter` == 期望件数（= build 的 front+back + 4 个连接器，K34）。

### 步骤 4：核对器件集合（哨兵，不许跳过）

与 `build.json` 的 front+back + 连接器 `J1~J4` 比对：
- 缺件 → FAIL，报出缺哪些
- 多件 → FAIL，报出多哪些（常见原因：`clear` 漏删留下旧件，K20）
- 数量对上但位号重复 → FAIL

### 步骤 5：逐件定位

对每个器件：
1. `--patch {"rotation":rot}` / `--patch {"layer":layer}`（**只在现值不同时才发**）
2. `--center --x <x> --y <y>` —— **只发一次，不要循环**

### 步骤 6：坐标复核（必须做，不能只看 CLI 返回 0）

先 `doc reload`，再 `pcb list --include-bbox`，用 **bbox 中心**与 `pcb_bN.json` 比，容差 2 mil。

**两个致命细节**：
- `pcb list` **必须加 `--include-bbox`**（K39）：不加时 bbox 全 0，
  `if ctr is None: continue` 会跳过**所有**件 ⇒ 永远 PASS 的假象。
- 复核前**必须 `doc reload`**（K40）：否则读到上一轮的陈旧 bbox。

### 步骤 7：连接器成对校验（B3 硬判据，**焊盘级物理重合**）

`python
# 判据：J1 与 J2 的 60 个焊盘物理坐标必须完全一致；J3 与 J4 同理
sorted(焊盘坐标集合 J1) ∩ sorted(焊盘坐标集合 J2) == 60/60
最大最近邻偏差 <= 0.05 mil
焊盘质心 y(J1) + y(J3) == 3228.3465 ± 0.5 mil
`

> 🚨🚨🚨 **绝对不许用 bbox 中心判连接器**（K45，最贵的一次假 PASS）。
> 连接器是双排封装，`anchor → bbox中心` 偏移 **±29.881 mil 且符号随层翻转**
> （L1 +29.881 / L2 −29.881），而**焊盘质心 ≈ anchor**。
> 所以 bbox 中心重合 ⇔ 焊盘必然错开 **59.762 mil**。
> 实测教训：用 bbox 中心判，4 块板全报 PASS；用户现场一看，
> 焊盘重合 **0/60**，整体错开 59.7 mil。
>
> 正确目标（`pcb_land2.py` 已实现，`--center` 设的是 bbox 中心）：
> ```
> layer1: 目标 bbox 中心 = 基准 y
> layer2: 目标 bbox 中心 = 基准 y + 59.762     # 使焊盘与同侧 layer1 重合
> 底部一对(J3/J4): 再整体 −59.762             # 使焊盘质心关于板心镜像
> ```
> 副作用（不判 FAIL）：layer2 连接器**外壳轮廓**必然超出板框 19.65 mil
> （实测 J2 bbox 顶 3248.00 > 3228.346）。焊盘全在框内，真实 DRC Clearance=0。

### 步骤 8：真实 DRC（唯一权威判据）

```bash
cd /d/Document/tempPrj/74Series-CNN
python -I tools/eda_drc.py <pcbUuid>
```

| 项 | 要求 |
|---|---|
| Clearance Error | **必须 = 0** |
| Connection Error | 允许（未布线）。异常少要警惕漏件 |
| 其他类别 | 0 |

### 步骤 9：保存 + 重载 + 再读回

```bash
MSYS_NO_PATHCONV=1 easyeda pcb save   --window <W> --doc <pcbUuid>
MSYS_NO_PATHCONV=1 easyeda doc reload --window <W> --doc <pcbUuid>
```

保存必须返回布尔 **`saved:true`**。`ok:true` 或 autosave **不能替代**。

---

## 三、交付物（缺一不可，主控据此复核）

1. **原始日志**（不是总结）：`.work/logs/LAND_<组>_b<N>_<时间>.log`
2. **DRC 原始输出**：`.work/logs/DRC_<组>_b<N>.txt`（完整 stdout，不许只写结论）
3. **坐标复核表**：每件 `ref / 目标(x,y) / 实测bbox中心(x,y) / 偏差`
4. **独立复核证据**：`pcb dump` 的 `partial` 与 `copperLayers` 两个字段的原始片段
5. **结论行**：`<组> 板<N>: 落地 X 件（含连接器 4）/ Clearance=0 / 坐标超差=0 / saved=true`
6. **异常清单**：任何跳过、重试、警告都要列出，不许隐瞒

**主控只认 1~4 的原始数据**，不认第 5 条的结论（E5）。

---

## 四、主控验收清单（逐项独立复核）

| # | 检查 | 方法 |
|---|---|---|
| A1 | 日志文件存在且完整（有首尾） | 读文件，确认无截断 |
| A2 | `componentsAfter` == 期望件数 | 从日志提取数字自己核 |
| A3 | 定位成功数 == 器件总数 | 从日志提取 |
| A4 | **主控自己跑 `pcb list --include-bbox`** | 数器件、查位号重复、核 bbox 中心 |
| A5 | **主控自己跑 `eda_drc.py`** | 看 Clearance 是否为 0 |
| A6 | **主控自己跑 `pcb dump`** | `partial` 字段消失 + `copperLayers==6` |
| A7 | 连接器成对（自己算） | J1-J2 / J3-J4 / y_top+y_bot |
| A8 | 随机抽 5 件独立核 bbox 中心 vs 目标 | 主控自己算 |

A4/A5/A6/A7 **必须主控自己执行**。子代理报 PASS 而主控复现不出来 → 判 FAIL。

### 主控验收命令（A1~A5 已封装）

`bash
cd /d/Document/tempPrj/74Series-CNN/tools/split_rebuild_20261126
python -I reconcile/accept_landed.py --group <组> --board <N>
cd /d/Document/tempPrj/74Series-CNN && python -I tools/eda_drc.py <pcbUuid>
`

`accept_landed.py` 独立重跑并自己算：A1 器件集合、A2 bbox 中心（`--include-bbox`）、
A3 `pcb dump` 的 partial/copperLayers、A4 连接器成对、A5 V9 驱动件贴近度。
**它不读取落地器或子代理的任何结论**，只读 EDA 现场 + 离线 json。

---

## 五、发现问题的处置

### 5.1 子代理报告失败 → 主控做三件事

1. **先复现**：自己跑一遍，确认不是子代理操作失误
2. **判性质**：是「坐标本身有问题」还是「落地工具/EDA 问题」
   - 坐标问题 → 回 `pcb_layout3.py` 修 + 重跑 gate（G1），**不许改 json 凑数**
   - 工具/EDA 问题 → 修工具，补进 `AGENTS.md` K 节
3. **补规则**：把新发现的坑写成可检查的判据，追加到本文 + `AGENTS.md`

### 5.2 常见失败判据对照

| 现象 | 根因 | 处置 |
|---|---|---|
| `no document named or with uuid` | 没切工程（K32） | 执行步骤 1 |
| `componentsAfter=null` | import-changes 失败 | 看原始错误，查原理图是否有未保存改动 |
| 缺件 | 原理图渲染不全 / netlist 与 build 不符 | 回查 `accept_group.py` |
| 多件 | `clear` 漏删留下旧位号（K20） | 整板 clear 多轮直到 0，重渲染 |
| `partial: no board outline` | 没画板框（K39） | 执行步骤 2 |
| `copperLayers: 2` | 没设六层（K39） | 执行步骤 2 |
| 坐标复核恒定残差 3.15 / 29.88 | 读到陈旧 bbox（K40） | 先 `doc reload` 再复核，不要迭代 |
| 复核永远 PASS 但实际偏了 | 少了 `--include-bbox`（K39） | 加 `--include-bbox` |
| Clearance > 0 | 离线装箱有遗漏 | **不许就地挪件**，回装箱器修 + 全链重跑 |
| 单件定位反复失败 | 该件可能被锁 | `pcb list` 看 `locked`，报主控 |

---

## 六、派发模板（复制给子代理）

```
你是单板 PCB 摆放执行代理。只做一块板：<组> / 板<N>。

【必须读】/d/Document/tempPrj/74Series-CNN/AGENTS.md（尤其 K36~K41、K11、K20、K31）
          /d/Document/tempPrj/74Series-CNN/tools/split_rebuild_20261126/docs/PCB_SUBAGENT_SPEC.md

【目标】把 .work/auth/<组>_pcb_b<N>.json 的坐标写进 EDA 的 PCB 页 <pcbUuid>，做到：
        - 板框已画（pcb dump 的 partial 字段消失）+ 六层（copperLayers==6）
        - 器件集合 == build 的 front+back + 连接器 J1~J4
        - 每件 bbox 中心与目标坐标偏差 <= 2 mil（必须 --include-bbox）
        - 连接器 J1==J2、J3==J4、y_top+y_bot≈3228.346
        - 真实 DRC 的 Clearance Error == 0
        - save 返回 saved:true

【禁止】autoroute / 布线 / 铺铜 / via / pour-rebuild / 改 pcb json 坐标 /
        改板框尺寸 / 改层数 / 碰其它板的页面

【工具】cd /d/Document/tempPrj/74Series-CNN/tools/split_rebuild_20261126
        python -I reconcile/pcb_land2.py --group <组> --board <N>
        这条命令已封装 ①②③④⑤⑥⑦⑧⑨ 九步，可直接用；
        但你必须自己跑 eda_drc.py + pcb dump 并把原始输出存档。

【交付】按 PCB_SUBAGENT_SPEC.md 第三节交 6 项，缺一即视为未完成。

【失败】任何一步失败就停，报出原始错误，不要跳过、不要重试超过 3 次、
        不要自己改坐标、不要用"迭代残差"猜 CLI 语义。
        宁可报失败，不许造"假 PASS"。
```

---

## 七、当前进度

| 组 | 板数 | 已落地 | 备注 |
|---|---:|---:|---|
| B13A_LUT | 1 | **1** | ✅ 试点全绿：Clearance=0 / 板框+六层确认 |
| B05A_POOL1 | 4 | 0 | |
| B06A_CONV2 | 10 | 0 | |
| B07A_POOL2 | 4 | 0 | |
| B08A_FC1 | 12 | 0 | |
| B09A_FC2 | 12 | 0 | |
| B10A_ARGMAX | 4 | 0 | |
| B11A_BUSFAB | 2 | 0 | |
| B12A_HOSTIO | 3 | 0 | |
| B04A_CONV1 | 9 | 1 | 板1 已应用；板5/8/9 布局无解，**跳过** |

**合计 51 块待落地**（B05~B12，B13 已完成）。
