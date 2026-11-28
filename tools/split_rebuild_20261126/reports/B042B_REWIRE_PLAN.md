# B04-2B 连接器接线方案（等 EDA V4 就绪后执行）

## 问题

`J_B042B`（64 针连接器）在页面上完全没接线。原设计 `J20302` 的接线方式是
**导线 + 导线上的 NET 属性（网络标签）**，不是 netport。

## 目标形态（与原设计一致）

| 网络类型 | 数量 | 画法 |
|---|---|---|
| 信号网 | 54 | 引脚 → 导线 → 导线 `NET` 属性写网名 |
| 电源网（GND/+5V/+VLED） | 10 | 引脚 → 导线 → 电源符号 |

**不使用 netport。**

## 64 脚分配（来自权威网表 `split_netlists/B04-2B.txt`）

### 电源脚（10）

| 脚 | 网 |
|---|---|
| 1,2,3,4 | GND |
| 5,6,7,8 | +5V |
| 9,10 | +VLED |

### 信号脚（54，每网唯一）

| 起始脚 | 网名 |
|---|---|
| 11 | `/B04_S07_CONV1/C1_A0_0` |
| 12 | `/B04_S07_CONV1/C1_A0_1` |
| 13 | `/B04_S07_CONV1/C1_A0_2` |
| 14 | `/B04_S07_CONV1/C1_A1_4` |
| 15 | `/B04_S07_CONV1/C1_A1_5` |
| 16 | `/B04_S07_CONV1/C1_A1_6` |
| 17 | `/B04_S07_CONV1/C1_A1_7` |
| 18 | `/B04_S07_CONV1/C1_A2_0` |
| 19 | `/B04_S07_CONV1/C1_A2_1` |
| 20 | `/B04_S07_CONV1/C1_A2_2` |
| 21 | `/B04_S07_CONV1/C1_A2_3` |
| 22 | `/B04_S07_CONV1/C1_A2_D0` |
| 23 | `/B04_S07_CONV1/C1_A2_D1` |
| 24 | `/B04_S07_CONV1/C1_A2_D2` |
| 25 | `/B04_S07_CONV1/C1_A2_D3` |
| 26 | `/B04_S07_CONV1/C1_A_LOAD` |
| 27~34 | `/B04_S07_CONV1/C1_B1_0` … `C1_B1_7` |
| 35~38 | `/B04_S07_CONV1/C1_B_LAT_D0` … `C1_B_LAT_D3` |
| 39 | `/B04_S07_CONV1/C1_B_LOAD` |
| 40~45 | `/B04_S07_CONV1/C1_P1_10` … `C1_P1_15` |
| 46,47 | `/B04_S07_CONV1/C1_P1_8`, `C1_P1_9` |
| 48~53 | `/B04_S07_CONV1/C1_P2_10` … `C1_P2_15` |
| 54,55 | `/B04_S07_CONV1/C1_P2_8`, `C1_P2_9` |
| 56 | `/B04_S07_CONV1/C1_PAD_ACTIVE` |
| 57 | `/B04_S07_CONV1/C1_S12_0` |
| 58 | `/B04_S07_CONV1/C1_S12_1` |
| 59~64 | `/B04_S07_CONV1/C1_S12_10` … `C1_S12_15` |

完整机读数据：`.work_20261128/b042b_conn_nets.json`

## 执行步骤（V4 就绪后）

### 0. 前置检查

```bash
easyeda health   # 确认 easyedaVersion >= 4.x
MSYS_NO_PATHCONV=1 easyeda sch autoconnect \
  --pin "J_B042B:11" --kind net_label --net "/B04_S07_CONV1/C1_A0_0" --dry-run --json
```
必须先确认 `net_label` 不再返回 `HOST_API_UNSUPPORTED`。

### 1. 先清理已有的 netport

B04-2B 页面上有 64 个我加的 netport（`schematic.pin.disconnect` 可对称删除：
引脚桩线 + netport 一起删）。**必须删干净再重做**，否则重复。

### 2. 逐脚接信号网（54 个，net_label）

```bash
MSYS_NO_PATHCONV=1 easyeda sch autoconnect --spec <spec.json> --json
```
spec 格式：`{"connections":[{"pin":"J_B042B:11","kind":"net_label","net":"..."}]}`

### 3. 接电源脚（10 个，power/ground 符号）

```bash
--kind power --net +5V
--kind power --net +VLED
--kind gnd   --net GND
```

### 4. 保存并验证

```bash
MSYS_NO_PATHCONV=1 easyeda sch save --doc 43496f78df1f9f9f
MSYS_NO_PATHCONV=1 easyeda sch netlist --doc 43496f78df1f9f9f
python -I tools/split_rebuild_20261126/reconcile/audit.py \
  --board B04-2B --enet <new>.enet --legacy J20302
```
目标：`partitionEqual=True`, `namedMismatch=0`, `deadParts=0`。

## B04-2A 同理

- 未接 398 脚（含 `J1` 64 脚）
- 原设计已有 139 段导线带网名 —— 说明它也只做了一部分
- 同样用 net_label（信号）+ power/ground（电源）
- 已生成的 spec 在 `.work_20261128/b042a_conn_spec.json`，需把 `kind` 从 `netport` 改为 `net_label`

## 重要注意事项

1. **`MSYS_NO_PATHCONV=1` 必加**，否则网名被 Git Bash 改写
2. **V4 上 createNetLabel 可能返回空对象但实际写入成功** —— 不能因返回空而重试或删除
3. **一次只跑一个任务**，不并发；写入期间任何读操作都会失败
4. **被 kill 的批量任务会留下 `easyeda doc open` 残留进程**持续切页，需 `Stop-Process` 清理

```powershell
Get-CimInstance Win32_Process -Filter "Name='timeout.exe'" |
  Where-Object { $_.CommandLine -like '*easyeda*' } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
```
