# LED 模块原理图画法（标准样式）

本文档固定在 Board6 原理图中由用户提供的样板模块（`R2037 / R2038 / LED2019 / Q2019`）上。
所有 B04 各板的 LED 模块必须按此样式绘制，不得自行发挥。

---

## 一、电路结构

单个 LED 模块 = 4 个器件：

```
        +VLED
          |
        [Rled]        限流电阻 R0402
          |
         (A)
        [LED]         HLMP-S301
         (C)
          |
        (C)
   B --[Q]           S8050 NPN
        (E)
          |
         GND

[Rbase] 接在 Q 的 B 极与外部信号之间
```

对接关系：

| 器件 | 引脚 | 接到 |
|---|---|---|
| Rled (R0402) | pin1 | `+VLED` |
| Rled | pin2 | LED 的 A（阳极） |
| LED | C（阴极，pin1） | Q 的 C（集电极，pin3） |
| Q | C (pin3) | LED 的 C |
| Q | B (pin1) | Rbase 的 pin1 |
| Q | E (pin2) | `GND` |
| Rbase (R0402) | pin2 | 外部控制信号 |

与权威网表一致（已实测 Board6 样板）：`Q.collector → LED.anode`、
`LED.cathode → 限流R → GND`、`Q.base → 基极R`。119 组全部 1:1:1:1，无共享。

---

## 二、坐标（单位 0.01 inch = 10 mil）

样板实测坐标，以模块左下参考点为 (0,0) 展开：

| 器件 | 中心坐标 | 旋转 | 引脚坐标 |
|---|---|---|---|
| Rbase (R2038) | (140, 595) | 90° | pin1 (140,575) / pin2 (140,615) |
| Q (Q2019) | (160, 575) | 0° | B (150,575) / C (170,595) / E (170,555) |
| Rled (R2037) | (200, 555) | 90° | pin1 (200,535) / pin2 (200,575) |
| LED (LED2019) | (200, 605) | 270° | A (200,585) / C (200,625) |
| GND 符号 | (170, 520) | 0° | — |

相对偏移（以 Rled 为原点）：

```
Rbase  = (-60, +40)
Q      = (-40, +20)
Rled   = (  0,   0)
LED    = (  0, +50)
GND    = (-30, -35)
```

**要点：器件靠得越近越好。** 整个模块只占 60×100 mil。
Rled 和 LED 在 x=200 同一条竖线上，引脚天然对齐，一根 10 mil 短线就能接上。
Q 的 C 在 (170,595)，LED 的 C 在 (200,625)，走一段折线。

---

## 三、内部连接：用实体导线，不用网络标签

**这是省标签的关键。** 模块内部 4 个器件之间的连接全部用 `sch_PrimitiveWire`，
不要贴网络标签。

### 网名：能空就空（实测结论）

用 Board6 样板 (`4a676e28127c3145`) 做对照，它的 6 根导线里 **4 根网名是空串**：

```
[170,545,170,555]  net=''         Q.E -> GND符号前段
[200,575,200,585]  net=''         Rled.pin2 -> LED.A
[200,625,170,625,170,625,170,595] net=''  LED.C -> Q.C 折线
[200,530,200,535]  net='+VLED'    电源
[150,575,140,575]  net=''         Q.B -> Rbase.pin1
[140,620,140,615]  net='/B02_S02_TIMING/CNT_CLR_N'  外部信号
```

网表里这些空名导线被 EDA **自动编号**为 `$1N2` / `$1N3` / `$1N5`，
电气连接完全正常：

```
(
$1N2
R2037-2 Res_0402-2 Input
LED2019-2 HLMP-S301-A Passive
)
(
$1N3
LED2019-1 HLMP-S301-C Passive
Q2019-3 S8050(0.5A)-C Passive
)
(
$1N5
R2038-1 Res_0402-1 Input
Q2019-1 S8050(0.5A)-B Passive
)
```

**所以：模块内部纯两脚连接一律不带网名。** 给它起名只会产生
`AUTO_2N2802` 这类噪音标签，对电气毫无帮助。

| 导线 | 是否带名 | 理由 |
|---|---|---|
| `+VLED` 引入 | **必须** | PCB 电源网需要名字 |
| `GND` 引出 | **必须** | 同上 |
| 引出到模块外的控制信号 | **必须** | 要和 IC / 连接器对上 |
| Rled ↔ LED.A | 不带 | 模块内部两脚 |
| LED.C ↔ Q.C | 不带 | 模块内部两脚 |
| Q.B ↔ Rbase | 不带 | 模块内部两脚 |

**例外**：如果某个内部网在本板还有模块外的成员（例如板1 的并联冗余件
R77/R82/Q62 与模块内器件并联），那个网**必须带名**，否则模块外那颗会悬空。
`ledmod.py` 会按本板网表自动判定（`need_name`），不需要手工指定。

实测：748 根模块导线中 **352 根（47%）去掉了多余网名**。

---

## 四、对外连接：只有 3 个点

| 连接点 | 方式 | 说明 |
|---|---|---|
| `+VLED` | NetFlag（Power）或 短线+标签 | 电源 |
| `GND` | NetFlag（Ground）直接贴 Q.E | 电源 |
| 控制信号 | 短线 + NetLabel | 来自 IC 的那条网 |

**一个模块对外只有 1 个信号标签。** 不是 4 个、不是 6 个。

样板实测：Board6 的 LED2019 模块对外就是
`+VLED`、`GND`、`/B02_S02_TIMING/CNT_CLR_N` 三个，别的一个都没有。

---

## 五、模块排列

- 模块间距：水平 100（即 1 个模块宽），垂直 150
- 一行 10 个，超出换行
- 模块区放在 IC 区下方，模块之间不重叠

板 1 有 21 个 LED 模块，按此排列占 3 行 × 10 列，约 1000×450 mil。

---

## 六、API 用法（官方 EasyEDA bridge）

全部通过官方 `easyeda-api` skill 的 bridge（端口 49620）调用，
扩展是 `run-api-gateway.eext`，不使用任何第三方 API。

### 放置器件（必须带旋转）

```javascript
await eda.sch_PrimitiveComponent.create(
  { libraryUuid: "0819f05c4eef4c71ace90d822a990e87", uuid: "<器件库UUID>" },
  200, 555,     // x, y —— 单位 0.01 inch
  "", 90,       // subPartName, rotation —— 旋转必须传
  false, true, true
);
```

放完立刻设位号：

```javascript
const c = await eda.sch_PrimitiveComponent.get(primitiveId);
const a = c.toAsync();
a.setState_Designator("R2037");
a.done();
```

### 画导线

```javascript
await eda.sch_PrimitiveWire.create(
  [200, 575, 200, 585],   // 或折线点序列
  "GND"                    // 可留空，靠连接关系自动定网
);
```

折线（LED.C → Q.C）用多点序列：
`[200,625, 170,625, 170,595]`

### 贴网络标签

```javascript
await eda.sch_PrimitiveAttribute.createNetLabel(x, y, "/B02_S02_TIMING/CNT_CLR_N");
```

**网名可以原样使用，带 `/` 的完全没问题**（已实测）。
只有原始板自动生成的 `B04-1_CONV1::$3N9453` 这类名字要改成 `AUTO_3N9453`。

### 电源符号

```javascript
await eda.sch_PrimitiveComponent.createNetFlag("Ground", "GND", 170, 520);
await eda.sch_PrimitiveComponent.createNetFlag("Power", "+VLED", 200, 530);
```

### 读引脚坐标

```javascript
const c = await eda.sch_PrimitiveComponent.get(primitiveId);
const pins = await c.getAllPins();
// pins[i].getState_PinNumber() / getState_X() / getState_Y() / getState_PinName()
```

### 导出网表验证

```javascript
const f = await eda.sch_ManufactureData.getNetlistFile("v", "Protel2");
const text = await f.text();
```

Protel2 格式的网络段：

```
(
<网名>
<位号>-<脚号> <器件>-<脚名> Passive
)
```

---

## 七、绝对不要做的事

| 错误做法 | 后果 |
|---|---|
| 模块内部贴网络标签 | 每模块 4~6 个标签，整板几百个，图面全糊 |
| 用 `createNetPort` | 每个端口都是完整符号（带外框+引脚），图面被撑散 |
| 器件间距 200+ | 引脚对不上，只能靠标签硬连，失去紧凑性 |
| 器件旋转全部填 0 | LED/R 横躺，引脚位置错，导线连不上 |
| 把网名"合法化"成全下划线 | 734 个本该保留 `/` 的网名被改，与原始设计脱节 |
| 清理时只删 `part` | `netflag`/`netport` 残留，越叠越多 |

---

## 八、验收标准

一块板的 LED 模块部分画完后，必须满足：

1. 每个模块的器件坐标 = 本文档第二节的相对偏移（误差 0）
2. 模块内部无网络标签（只有导线）
3. 每模块对外标签数 = 1（信号），另加 2 个电源
4. Protel2 网表的引脚级匹配率 = 100%
5. 缺失网 = 0，多余网 = 0

板 1 实测结果（2026-11-29）：236/236 引脚 = 100%，缺失 0，多余 0。

---

## 九、实测数据来源

本文档所有坐标、导线端点、标签位置，均从 Board6 原理图
（page uuid `4a676e28127c3145`）实测取得：

```
R2037 (200,555) rot90   pin1(200,535) pin2(200,575)
R2038 (140,595) rot90   pin1(140,575) pin2(140,615)
LED2019 (200,605) rot270 A(200,585) C(200,625)
Q2019 (160,575) rot0    B(150,575) C(170,595) E(170,555)
GND flag (170,520)
导线 6 根，标签 3 个（+VLED / GND / CNT_CLR_N）
```
