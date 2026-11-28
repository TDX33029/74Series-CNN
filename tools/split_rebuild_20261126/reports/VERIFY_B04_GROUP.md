# B04 组原理图修复验收报告（2026-11-28）

## 结论

**B04 组 4/4 全部 PASS**，可作为其余 44 块板的修复样板。

```
B04-2A: PASS  parts=45  connector=['J1']      64/64 mismatch=0  dead=0 unconn=0
B04-2B: PASS  parts=64  connector=['J_B042B'] 64/64 mismatch=0  dead=0 unconn=0
B04-2C: PASS  parts=50  connector=['J_B042C'] 64/64 mismatch=0  dead=0 unconn=0
B04-2D: PASS  parts=60  connector=['J_B042D'] 64/64 mismatch=0  dead=0 unconn=0
```

验收判据：`tools/split_rebuild_20261126/reconcile/verify_board.py`
（连接器 64 脚逐脚对权威网表 + 无死件 + 无漏接；退出码 0 = PASS）

## 各板处理纪要

### B04-2A
- 连接器 `J1`（历史命名，非 `J_B*`，脚本已做回退兼容）
- 537 处连接全部接通；15 条被拆散的 `$2N` LED 链网用成对短名重连
- 电源脚：4 GND + 4 +5V + 2 VLED，合规

### B04-2B
- 换装 `J_B042B`，243 处连接，是第一批样板板

### B04-2C
- 删除旧连接器 `J20303`，放置 `J_B042C`
- 补齐 4 个缺失器件（Q21018、R31032/33/34），修好 RP1
- **删除重复芯片 `U7084`**（AT27C512R-70PU，与 B04-2D 重复；保留本板 = A 板）

### B04-2D
- 删除旧连接器 `J20303`，放置 `J_B042D`（x=375, y=605, rotation 180）
- 5 批 autoconnect 覆盖大部分脚；pin59 用短右向桩线（offset 25）
- pin63 原被 4 段共享 GND 桩线阻挡：删除桩线 `8c478fd392b13e50` 后
  以 `--kind net_label --net "/B04_S07_CONV1/C1_P3_6" --direction right --offset 40` 重接
- **删除重复芯片 `U7084`**（primitiveId `d6bc36bf2ea748e2`，级联清理 28 条桩线）
- 删除后出现 16 条单脚网（`C1_A3_0..7`、`C1_B3_0..7`），
  **经核实权威网表中这些网本就只连 J_B042D 一个脚**（信号经背板送 A 板），属正常

## 关于 16 条单脚网（不要误判）

`B04-2D` 删除 U7084 后，逻辑页出现 16 条只连连接器一个脚的网。
核查 `split_netlists/B04-2D.txt` 确认这些网在权威网表里**本来就是单脚**：

```
( /B04_S07_CONV1/C1_A3_0
J_B042D-23 Conn_02x32-P23 Passive
```

含义：B 板通过连接器把这些信号送到背板，由 A 板（B04-2C 的 U7084）处理。
这是拆分的**正确结果**，不是悬空缺陷。

## 关键文件位置

| 板 | 最终验收 .enet |
|---|---|
| B04-2A | `.easyeda/artifacts/20261128-030900-schematic_netlist-65f505d7.enet` |
| B04-2B | `.easyeda/artifacts/20261128-020548-schematic_netlist-f53880f8.enet` |
| B04-2C | `.easyeda/artifacts/20261128-042106-schematic_netlist-058cd53b.enet` |
| B04-2D | `.easyeda/artifacts/20261128-051200-schematic_netlist-c5b3d4ae.enet`（逻辑页）<br>`.easyeda/artifacts/20261128-050955-schematic_netlist-b1629eec.enet`（连接器页） |

## 剩余 44 块板的派发要点

1. **一次一块，串行**：同一时刻只有一个代理碰 EDA
2. **脚数少的板是正常的**：B06-4A(26)、B06-6B(24)、B06-7B(24)、B06-5A(53)、B06-2A(58)
   等板连接器尾脚未用，权威网表里就没定义；电源脚一律 4 GND + 4 +5V + 2 VLED
3. **7 块板另有删芯片任务**（工单 `deleteDuplicatedParts` 字段）：
   B06-1B(U8097)、B06-5B(U8156)、B08-5B(U9129)、B09-1B(U9306)、
   B09-4B(U9335)、B09-5B(U9313)
4. **验收只认 verify_board.py 的 PASS**，不要用器件数比对（语义位号 vs 序号，必然对不上）
