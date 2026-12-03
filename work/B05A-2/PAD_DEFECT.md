# B05A-2_POOL1_PCB 焊盘宽度单位错乱（阻塞项，2026-12-03）

## 现象
- 567 个焊盘里 262 个宽度 < 5 mil；其余 51 份板级 dump 全部为 0。
- 同一器件 `SN74HC04N`：
  - B05A-1（U5035）：`RECT 63x63` + `ELLIPSE 63x63`（正常）
  - B05A-2（U5008/U5009/... 共 11 颗）：`RECT 63x63` + `ELLIPSE 1.6x63`
- 25 个器件受影响（DIP IC 与 LED 等），例：
  - U5038 pad5: width=1.6 height=63 hole=ROUND 31.496
  - LED_MEM_ACK pad1/2: `OVAL 78.7x1.5`

## 根因判断
- 63 mil = 1.6 mm，59.1 mil = 1.5 mm。
- 焊盘**宽度按毫米写入、高度按密尔写入**（同一焊盘混单位）。EDA 按密尔解释 → 宽度只剩 1.6 mil。

## 证据
- `work/B05A-2.redump.log`：重新 `pcb dump` 后 `slivers old=262 new=262` → 不是抓取错误。
- `work/B05A-2/plan_final.json.corrupt_dump_bak` 等：基于该几何布出的计划，53 处几何错（折弯/焊盘未达）即由此产生，**不可落板**。

## 处置
- 该板暂停布线/落板，等待修复 EDA 中这 25 个器件的焊盘几何（重放正确封装或修 pad width）。
- 修复后重抓 dump → 重新布线 → 正常走 apply 队列。
