# B07~B13 离线预检结论（2026-11-29）

> 规则源是 `AGENTS.md`。本文只记录**预检发现的具体缺陷与去向**，不是规则。

## 一、已修复

### F1  B12 的 8 颗 LED 被误判成电阻、划到背面（违反 C1）

- 器件：`D1`、`D10001`、`D10006`、`D10007`（B12 板1）；
  `D10002`、`D10003`、`D10004`、`D10005`（B12 板2）
- 全部是 `LED-TH_L5.0-W2.0-RD` 两脚 LED，但位号前缀是 `D` 不是 `LED`
- 根因：`build_group_model.py` 的 `classify()` 只用 `des.startswith("LED")` 判断
- 修复：`classify()` 增加「封装名含 LED ⇒ LED」判定（与位号无关）
- 已按 G1 重跑 B12 全链：`build_group_model` → `plan_group_v2` →
  `renumber_group` → `build_group_list` → `gate_group`，闸门 7 项 PASS
- 复核：全 9 组已无「背面出现 LED 封装」；B12 LED 计数 63 → 71（总数 319 不变）

## 二、PCB 阶段前置条件（不阻塞原理图，进布局前必须解决）

### R2  3 个封装缺 `geom_real.json` 实测几何 → `pcb_layout3.dims()` 会 KeyError

| 组 | 板 | 器件 | 封装 |
|---|---|---|---|
| B07A_POOL2 | 4 | U5112, U5113 | `DIP-16_L20.0-W6.4-P2.54-LS7.6-BL`（×2） |
| B10A_ARGMAX | 1 | U6016, U6017 | 同上（×2） |
| B10A_ARGMAX | 3 | U6014, U6015 | 同上（×2） |
| B10A_ARGMAX | 4 | U6018~U6021 | 同上（×4） |
| B12A_HOSTIO | 1 | SW10001 | `KEY-TH_2P-L6.0-W6.0-P5.00`（×1） |
| B12A_HOSTIO | 1 | X10001 | `OSC-TH_4P-L12.7-W12.7-P7.62-BL-1`（×1） |

**处理要求**：进 PCB 前必须从 EDA **PCB 侧**实测这 3 个封装的 `w0/h0/w90/h90`，
写回 `geom_real.json`。**不许用封装名推算**（AGENTS.md I 节：逐片实测，不许套表）。

⚠️ **已证伪的测量方案**：不能从原理图 `getAllPins()` 反推 PCB 尺寸。
实测发现原理图返回的是**符号引脚坐标**（0.01 inch，DIP-16 符号跨 ~1500 单位），
与 PCB 封装的焊盘包络无对应关系。试过 `getBoundingBox`——V4.1.105 **无此接口**。
正确路径：在 PCB 页面 `pcb import-changes` 放入该封装后读器件 `bbox`
（与 B04 板1 得到 `geom_real.json` 的方式一致）。

参考区间（同族封装实测值，仅供合理性校验，**不能直接当值用**）：
`DIP-16_L19.8-W6.5-P2.54-LS7.6-BL` = 797.4×378.3；
`DIP-16_L20.4-W5.8-P2.54-LS7.6-BL` = 816.8×356.2。

### R3  `pcb_layout3.py` 写死 B04，B07~B13 没有装箱器

- `pcb_layout3.py:288` 硬编码 `B04_build.json`
- `ledroles.json` 只有键 `1..9`（B04 九板），B07~B13 的 LED 无 role 映射
- `--board`/`--all` 没有 `--group` 参数
- 现有 `.work/auth/pcb_b1..b9.json` 全是 B04 产物
- **结论**：C2（PCB 同 y）、C5（板框/排针位置）目前**无法离线验证**
- **处理要求**：进 PCB 前先把 `pcb_layout3.py` 泛化到 `--group`，
  并为每组生成 `ledroles` 等价映射

### R4  2 块板 LED 数超过单列容量 25

- `B07A_POOL2` 板4：**31 颗**
- `B10A_ARGMAX` 板1：**28 颗**
- 算术：`LED_Y0=120`、`LED_PITCH=122`；25 颗顶颗 bbox 顶 3108 ≤ 3188 刚好装下；
  **26 颗即 3230 > 3228，直接出板**
- 现有 `pcb_layout3` 的 `LED_CAP=25` 会直接判「装不下」跳过
- **处理要求**：按 C2 允许的「第二列靠左」补双列逻辑

## 三、已知但无需处理

### R5  B12 板1 原理图 y 最大 2310

全批最高（其余已验收板最大 2010）。代码允许器件/电源符号放到 y>1652，
B05 板4 已在 2010 通过，判为无害。若在线出现图框外告警，优先查这板。

### R6  ledmod 拒绝的 LED 模块：7 组 22 板共 24 个模块

拒绝理由 23 条 `Q.pin3!=LED.pin1`、1 条 `Rled 候选 0`，
即这些 LED 不是标准「Q 驱动 + Rled 限流」拓扑，属正常降级。
已核验：24 个被拒 LED 全部仍以 `role="generic"` 出现在 `parts` 中（0 丢失），
且每个引脚网名都能在 `wires`/`flags` 里找到（0 漏画）。
**不需要处理**，但 PCB 阶段这批 LED 不是标准模块，布局时注意。

### 判据废弃声明

「`_ledmod_b*.json` 的驱动件 y 必须等于 LED y（±2）」这条判据**作废**。

`_ledmod_*.json` 是**原理图画布坐标（0.01 inch）**，模块几何 `OFF` 故意让
LED 在 rled 上方 +50、Q +20、Rbase +40 以便引脚对接（`ledmod.py:41`）。
用 PCB 的「同 y」判据去量它，100% 假阳性 —— 连已通过验收的 B05A_POOL1 都会判 FAIL。

C2 的「同 y」真正生效地点是 PCB 阶段的 `pcb_layout3.py:370`
（`parts.append({... "y": ly ...})`，驱动件 y 直接取 LED 的 ly）。
