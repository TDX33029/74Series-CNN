import json, os, csv
from collections import Counter
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, '.work', 'auth')
DOCS = os.path.join(ROOT, 'docs')
plan = json.load(open(os.path.join(AUTH, 'b1_route_plan.json'), encoding='utf-8'))
nets = plan['nets']

# CSV for all nets
with open(os.path.join(DOCS, 'B04R_B1_ROUTE_NETS.csv'), 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.writer(f)
    w.writerow(['net', 'class', 'priority', 'layer', 'via_budget', 'pin_count', 'j1_pin', 'bbox', 'mst_manhattan', 'pins', 'strategy'])
    for n in nets:
        w.writerow([n['net'], n['class'], n['priority'], n['planned_layer_name'], n['via_budget'], n['n'], n['j1_pin'], n['bbox'], n['mst'], n['other_pins'], n['strategy']])

# copy plan json
json.dump(plan, open(os.path.join(DOCS, 'B04R_B1_ROUTE_PLAN.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

def layer_counts():
    c = Counter(n['planned_layer_name'] for n in nets)
    order = ['L1 Top', 'L2 Bottom', 'L15 Inner1', 'L16 Inner2', 'L17 Inner3', 'L18 Inner4', 'USER-POWER', 'NO-ROUTE']
    return [(k, c.get(k, 0)) for k in order]

def j1_group(pin):
    p = int(pin or 0)
    if 11 <= p <= 16: return 'A / L15 Inner1'
    if 17 <= p <= 22: return 'B / L16 Inner2'
    if 23 <= p <= 28: return 'C / L17 Inner3'
    if 29 <= p <= 34: return 'D / L18 Inner4'
    if 35 <= p <= 40: return 'E / L1 Top'
    return '—'

def md_table(headers, rows):
    s = '| ' + ' | '.join(headers) + ' |\n'
    s += '|' + '|'.join(['---'] * len(headers)) + '|\n'
    for r in rows:
        s += '| ' + ' | '.join(str(x).replace('|', '\\|') for x in r) + ' |\n'
    return s

j1rows = []
for n in sorted((n for n in nets if n['class'] == 'J1_SIGNAL'), key=lambda n: int(n['j1_pin'] or 99)):
    if n['j1_pin'] == '40':
        j1rows.append(['40', '1964.2', 'LEDPWR_A', 'NO-ROUTE', '0', '仅 J1 标签，B1 无本地成员', '—', '0'])
    else:
        j1rows.append([n['j1_pin'], f"{n['j1_y']:.1f}", n['net'], n['planned_layer_name'], str(n['via_budget']), n['other_pins'], f"{n['bbox']}", f"{n['mst']:.0f}"])

j1group_rows = []
for g, lo, hi, layer in [('A', 11, 16, 'L15 Inner1'), ('B', 17, 22, 'L16 Inner2'), ('C', 23, 28, 'L17 Inner3'), ('D', 29, 34, 'L18 Inner4'), ('E', 35, 39, 'L1 Top')]:
    sub = [n for n in nets if n['class'] == 'J1_SIGNAL' and n['j1_pin'] and lo <= int(n['j1_pin']) <= hi]
    j1group_rows.append([g, f'J1.{lo}–J1.{hi}', layer if g != 'E' else 'L1 Top（C1_ACC31→L18）', len(sub), '奇脚直出；偶脚 y+50 间隙 45° 出线' + ('；C1_ACC31 走 L18' if g == 'E' else '')])

internal = [n for n in nets if n['class'] == 'IC_INTERNAL']
internal_rows = []
for n in sorted(internal, key=lambda n: (n['priority'], -n['mst'], n['net'])):
    if n['mst'] >= 2500 or n['n'] >= 8 or n['via_budget'] == 1:
        internal_rows.append([n['net'], n['n'], n['planned_layer_name'], n['via_budget'], f"{n['mst']:.0f}", n['other_pins']])

rbase = [n for n in nets if n['via_budget'] == 1]
rbase_rows = [[n['net'], n['planned_layer_name'], n['other_pins']] for n in sorted(rbase, key=lambda n: n['net'])]

layer_rows = []
for k, v in layer_counts():
    if k == 'USER-POWER':
        role = '用户铺铜/铺岛（GND/+5V/+VLED）'
    elif k == 'NO-ROUTE':
        role = '仅连接器标签，不布线'
    elif k == 'L2 Bottom':
        role = 'LED/驱动本地（背面）'
    elif k == 'L1 Top':
        role = 'J1 E 组 + 顶层局部/时钟'
    else:
        role = '内层主干/跨区'
    layer_rows.append([k, {'L1 Top': 1, 'L2 Bottom': 2, 'L15 Inner1': 15, 'L16 Inner2': 16, 'L17 Inner3': 17, 'L18 Inner4': 18, 'USER-POWER': '—', 'NO-ROUTE': '—'}[k], v, role])

doc = f'''# B04R_CONV1-1（Board1）走线规划

> **状态：PLANNING ONLY。当前没有写入任何铜，也没有调用自动布线。**
> 本文件是 B04-1 第一张板子的手工布线施工计划，供用户审核；审核通过后才按本计划逐网手工走线。

- 工程：`74CNN-BRD-1129`；project uuid `f915e75a7ef6476a9362d994bfcd2727`
- 板：`B04R_CONV1-1` / PCB `B04R_CONV1-1-PCB` / doc `e24a9142b0f38e03`
- 数据源：`pcb dump --include-copper` 现场快照（82 件，`copperLayers=6`，`routedLines=0`）
- 布线前可布性：`pcb routability`，**112/112 SMD 焊盘已检、0 trapped**（报告 `.work/auth/b1_routability.json`）

## 1. 结论

- Board1 共 **82 件**：正面 33（17 IC + 16 LED）、背面 48 个驱动件、J1。
- 网络 **150 个**：电源 3（GND/+5V/+VLED，用户负责）、J1 信号 30（1 个 `LEDPWR_A` 仅标签）、IC 内部 69、LED/驱动本地 48。
- 需要 AI 手工布线的信号网 **146 个**（30 中 29 个 + 69 + 48）；**电源 3 个不碰**。
- 规划过孔：**131 个网 0 via、16 个网 1 via**（14 个 IC→Rbase + 2 个 J1→Rbase），其余没有过孔；全板预计 **16 个过孔**。
- 布线顺序按：CLK/控制 → J1 扇出 → 长内部总线 → 中短内部网 → LED 驱动/Rbase → LED 本地网。

![B1 routing plan map](B04R_B1_ROUTE_MAP.png)

> 图是布线分区示意，不是已写入的铜；蓝带表示预留的内层水平主干，浅绿表示 LED 本地 L2 区。

## 2. 叠层与层分工

{md_table(['层名','ID','规划用途','网数','备注'], [[r[0],r[1],r[3],r[2],''] for r in layer_rows])}

分层原则：

- **L1 Top**：J1 E 组短扇出 + IC 顶层局部短接 + CLK；不走长距离 LED 驱动主干。
- **L2 Bottom**：右侧 LED/驱动本地网专用；从 LED 的 TH 焊盘直接下到底层，避免过孔。
- **L15 Inner1**：水平主干（东-西），J1 A 组（11–16）+ 长内部网。
- **L16 Inner2**：垂直/斜向跨区主干，J1 B 组（17–22）+ 中长内部网。
- **L17 Inner3**：次水平主干/控制线，J1 C 组（23–28）+ 中长内部网。
- **L18 Inner4**：J1 D 组（29–34）+ Rbase 信号网（1 via）+ 长网备用。
- 六层全信号；GND/+5V/+VLED 的铺铜/铺岛/过孔全部由用户完成，AI 不铺铜、不做电源平面。

## 3. J1 扇出（左侧连接器）

J1 64p 在左短边，pin1 在下（y=64.2），pin40 在 y=1964.2；pin1~10 是电源，pin11~40 是信号。

**奇/偶脚规则**（所有 J1 信号都适用）：

- **奇脚**（焊盘 x=155）：`(155,y) → 同层 x-lane` 直接水平出线。
- **偶脚**（焊盘 x=55）：`(55,y) → (105,y+50)` 45° 穿过两排焊盘之间的 37 mil 间隙，再 `→ x-lane,y+50`；不允许在 y 同一行直接穿右排焊盘。
- 每条 J1 组内分配 6 条 x-lane（约 220/232/244/256/268/280 mil），按目标 y 排序后分配；先竖直到目标 y，再 45°/水平进 IC 焊盘。
- J1 与 IC 都是通孔焊盘：**可以直接从 J1 焊盘进内层，不需要过孔**。只有到 Rbase 的 SMD 焊盘才加 1 个过孔。

{md_table(['组','J1 脚','层','网数','出线方式'], j1group_rows)}

### 3.1 J1 信号网逐脚表

{md_table(['J1脚','J1 y','网名','规划层','via','目标焊盘','bbox','MST(mil)'], j1rows)}

> `J1.40 LEDPWR_A` 在 Board1 没有本地成员，只保留连接器标签，不拉线；到 Board2 的 4 个上拉属于另一块板。

## 4. 内部网与关键总线

### 4.1 关键网

| 网名 | 焊盘 | 规划 | 备注 |
|---|---|---|---|
| `CLK` | J1.39 → U77.11 / U83.11 | L1 Top，0 via | 第 1 条布；从 J1.39 走 x≈220 竖直到 y≈943/1389，再分叉到 U77/U83 |
| `/B04_S07_CONV1/C1_ACC_MR_N` | J1.13 → U77.1 / U83.1 | L15 Inner1，0 via | 复位/控制，先于数据总线 |
| `/B04_S07_CONV1/C1_ACC_LD` | J1.12 → U50.1 / U74.1 | L15 Inner1，0 via | 装载控制，沿 y≈564 水平带 |
| `/B04_S07_CONV1/C1_ACCSUM_C3` | J1.11 → U75.7 | L15 Inner1，0 via | 进位/累加控制 |
| `C1_REQ_START` / `C1_REQ_QSTB` | J1.38 / J1.37 → U67.12 / U67.13 | L1 Top，0 via | 短控制线，先布 |
| `/B04_S07_CONV1/C1_BM17` | 16 脚：U74/U75/U76/U81/U82 | L15 Inner1，0 via | 16 脚共享总线，见 4.2 |
| `C1_ACC31` | J1.36 + U82.12/U83.19/U66.10/U67.10 + R143.2 | L18 Inner4，1 via | 长网；R143 旁 1 个过孔，其余 TH 同层 |

### 4.2 `C1_BM17` 16 脚总线

- 16 个焊盘分布在 U74/U75/U76/U81/U82，bbox `x=468.7..2543.5, y=1511.1..2705.7`。
- **L15 Inner1 一条水平主干**，建议主干 y≈1990–2020 mil，x≈470→2545；主干避开 U75 的 y=1511/1811 焊盘和 U74 的 y=2705 焊盘。
- U81/U82 的 4 个脚（y=1929/2229）用短垂直/45° 支线直接落主干；U76 的 4 个脚（y=1894/2194）用短支线；U75 的 4 个脚（y=1511/1811）从主干向上分 2 组 45° 分支；U74.7（y=2705）从主干向下 45° 分支。
- 所有支线只在主干端点/规划顶点落线，不在主干中段随意 T 接；落点预留 45° 拐角空间。
- 先布 U81/U82 侧（靠左）再布 U76/U75/U74，避免后布支线把先布主干切断。

### 4.3 长内部网（按 MST 降序，完整清单见 CSV）

{md_table(['网名','脚数','规划层','via','MST','焊盘'], internal_rows[:24])}

> 全部 69 个 IC 内部网的分层、优先级、端点在 `B04R_B1_ROUTE_NETS.csv`；本表只列长网/多脚/Rbase 关键网。

### 4.4 Rbase 信号网（1 via）

共 **16 个网**（14 个 IC 内部 + 2 个 J1 外部）需要到背面 Rbase 的 SMD 焊盘；统一规则：

- 主干在内层走到 Rbase 附近（x≈3370–3415），在 Rbase 焊盘外侧放 **1 个 12/24 mil 过孔**；
- 过孔不放在焊盘中心，离开焊盘铜 ≥6 mil；
- 过孔后只走一小段 L2 到 Rbase pin2；不在 L2 做长距离绕行。
- 其余 14 个 Rbase 网：`C1_ACC17/18/19/20/21/22/23/24`、`C1_RQ_HIGH*`、`C1_SAT_FLAG` 等，详见 CSV。

## 5. LED / 驱动本地网（L2 背面，0 via）

Board1 有 16 组 LED，每组 3 个本地网 + 1 个 Rbase 信号网。以 `LED56 / R100 / R101 / Q49` 为例：

| 连接 | 焊盘坐标（示例） | 层 | via | 规则 |
|---|---|---|---:|---|
| `+VLED → R100.1` | R100.1 (3252.6,1303.0) | 用户电源 | — | **不布**，用户铺 +VLED |
| `R100.2 → LED56.2` | R100.2 (3252.6,1337.0) → LED56.2 (3795,1320) | L2 Bottom | 0 | 从 LED TH 焊盘直接下 L2；45° 进 Rled |
| `LED56.1 → Q49.3` | LED56.1 (3695,1320) → Q49.3 (3153.1,1277.5) | L2 Bottom | 0 | 走 LED 左侧，避开 LED 右焊盘 |
| `Q49.1 → R101.1` | Q49.1 (3115.7,1356.2) → R101.1 (3392.6,1303.0) | L2 Bottom | 0 | Q 基极—Rbase 本地短线 |
| `Q49.2 → GND` | Q49.2 (3190.5,1356.2) | 用户电源 | — | **不布**，用户铺 GND |
| `R101.2 → 逻辑网` | R101.2 (3392.6,1337.0) | L18 Inner4 | 1 | Rbase SMD 处 1 via，走 4.4 规则 |

16 组按 y 从下到上重复；每组 LED 的 y 和驱动件同 y（Q 中心相对 LED y 有 -3.15 mil 的封装偏移，按实测坐标走）。**不要删除 LED，也不要把 LED 当电源负载布线**。

## 6. 电源边界（AI 不碰）

| 网 | 脚数 | 处理 |
|---|---:|---|
| `GND` | 52 | 用户铺铜/铺岛 + 过孔缝合；AI 不铺、不打孔 |
| `+5V` | 22 | 用户铺铜/铺岛；AI 不布 |
| `+VLED` | 15 | 用户铺铜/铺岛；AI 不布 |

DRC 中电源网的 `Connection Error` 属用户范围内，不判 AI 布线失败；但 **信号网的 Clearance 必须为 0**。

## 7. 手工布线顺序与检查点

| 阶段 | 内容 | 预计网数 | 完成后检查 |
|---|---|---:|---|
| P0 | `CLK` + `C1_REQ_START` + `C1_REQ_QSTB` + `ACC_MR_N` + `ACC_LD` + `ACCSUM_C3` | 6 | 端点连通、无 Clearance；CLK 不走回头路 |
| P1 | J1 A/B/C/D/E 组（11–39） | 29 | 每脚都有铜；偶脚从 y+50 间隙出线；无跨焊盘短路 |
| P2 | `C1_BM17` + 16 脚以上总线 + MST≥2500 的长内部网 | ~20 | 主干连续、支线落顶点；无 Clearance |
| P3 | 中短 IC 内部网（MST 800–2500） | ~30 | 逐网 `pcb net-path` 或 DRC 连接计数 |
| P4 | Rbase 信号网（1 via）+ J1 到 Rbase 的 2 个特例 | 16 | 过孔不在焊盘内；Rbase 焊盘 6 mil 间距 |
| P5 | LED 本地网（16 组×3） | 48 | L2 只走右侧；LED 焊盘全部落铜 |
| P6 | 清理/复检 | 0 | 真实 DRC；信号 Connection=0；Clearance=0 |

每个阶段结束：`pcb save` → `doc reload` → `pcb drc --json`；不允许用 `autoroute`，不允许批量自动布线。难布网单网 10–15 分钟，超时标记“留待用户处理”，不制造违规。

## 8. 验收判据

- **信号网**：所有 146 个信号网的 DRC `Connection Error` 归零（不能只看飞线数）；`Clearance Error=0`。
- **电源网**：GND/+5V/+VLED 的 Connection 由用户铺铜后复判，不作为 AI 失败。
- **J1**：pin1 `GND` 在板下边缘，pin1~40 与 `B04R_connmap` 逐脚一致；J1 pin40 仅标签，不拉线。
- **LED**：16 组 LED 的本地网在 L2 上都有铜；LED 正负极不反；Rbase 16 个过孔位置不压焊盘。
- **板框/层**：`3937.008 × 3228.3465 mil`，`copperLayers=6`，板框 `partial=None`。
- **禁止项**：`autoroute`、电源铺铜、自动过孔缝合、批量 `createNetLabel`（本阶段不需要标签）。

## 9. 待用户确认 / 未处理

1. **Board2 的 R126/R135/R140/R146**：按你“暂且不管”的指示本轮未动；记录：它们与对应 LED 同 y，但 x 方向仍偏远（R126→LED23 556 mil、R135→LED46 258.5 mil、R140→LED48 556 mil、R146→LED51 198.5 mil）。等你说改时再把它们拉到 LED 同侧近端。
2. **Board1 的 `J1 pin40 = LEDPWR_A`**：B1 本地无成员，仅保留跨板标签；若你希望完全清掉这个 pin 标签，需要另改 connmap/build（本轮未动）。
3. 本计划不写铜；你审核后再开始 P0。

## 10. 产物

- `docs/B04R_B1_ROUTE_PLAN.md`（本文件）
- `docs/B04R_B1_ROUTE_MAP.png`（分区示意图）
- `docs/B04R_B1_ROUTE_NETS.csv`（150 网完整清单）
- `docs/B04R_B1_ROUTE_PLAN.json`（机器可读计划）
- `.work/auth/b1_routability.json`（112/112 SMD，0 trapped）
- `.work/auth/b1_route_board.json`（布线前完整几何，`routedLines=0`）
'''
open(os.path.join(DOCS, 'B04R_B1_ROUTE_PLAN.md'), 'w', encoding='utf-8').write(doc)
print(os.path.join(DOCS, 'B04R_B1_ROUTE_PLAN.md'))
print('J1 rows', len(j1rows), 'internal rows', len(internal_rows), 'rbase rows', len(rbase_rows))
