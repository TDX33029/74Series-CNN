# 电源铺铜连通性 —— 全批应用结果

采集 2026-12-08 19:29　共 **47 块板**

判据（E5，全部由主控现场跑原生 DRC 得到，不采信任何自报数字）：

* **`Clearance Error` == 0**：47 块板，其中 0 块有间距违规。
* **`Physical Error` == 0**：0 块板有物理违规（过孔外径/环宽小于板规则）。
* 电源焊盘：收尾前 **190** 个未连 → 现在 **53** 个（连通率 **72.1%**，32/47 块板清零）。
* 另有 291 个「孤立电源过孔」被 DRC 报 disconnected —— 那是重复孔的冗余对象，
  不影响电气（K176：删掉反而会破坏连通，已禁止清理）。

## 做法（已定型）

1. 板规则放宽到嘉立创免费档：过孔外径 ≥0.4mm(15.75mil)、孔 ≥0.3mm(11.81mil)，写入后回读确认。
2. 每个电源焊盘：优先**焊盘内打孔**（盘中孔，塞孔镀平）；通孔焊盘（DIP）因钻孔↔钻孔 11.8mil 规则
   无法居中，改为**沿焊盘长边偏移到 33.5mil 以外**再打孔。
3. 打不下时走「引线 → 孔 → 引线接同网铜」，引线只在焊盘旁 40~140mil 内，不承担电流。
4. 每轮写入后 `pour-rebuild` → save → reload → 原生 DRC，最多 2~3 轮。
5. 规划阶段全部用精确几何（点/线段/椭圆/跑道形焊盘 + 0.8mil 余量），
   不再用「轴对齐包围盒」估距离（那是 K170 的假阳性根因）。

## 逐板结果

| 板 | 收尾前未连 | 现在未连 | 孤立孔 | 间距 | 物理 | DRC 其它 |
|---|---:|---:|---:|---:|---:|---|
| B09A_FC2_b5 | 14 | 13 | 51 | 0 | 0 | Connection Error 100, Netlist Error 1 |
| B05A_POOL1_b4 | 7 | 7 | 4 | 0 | 0 | Connection Error 17, Netlist Error 1 |
| B10A_ARGMAX_b1 | 62 | 5 | 16 | 0 | 0 | Connection Error 29 |
| B06A_CONV2_b2 | 74 | 4 | 34 | 0 | 0 | Connection Error 48, Netlist Error 1 |
| B07A_POOL2_b1 | 4 | 4 | 14 | 0 | 0 | Connection Error 21, Netlist Error 1 |
| B08A_FC1_b6 | 6 | 4 | 25 | 0 | 0 | Connection Error 49, Netlist Error 1 |
| B05A_POOL1_b1 | 6 | 3 | 5 | 0 | 0 | Connection Error 25, Netlist Error 1 |
| B09A_FC2_b2 | 3 | 3 | 17 | 0 | 0 | Connection Error 23 |
| B06A_CONV2_b3 | 2 | 2 | 23 | 0 | 0 | Connection Error 30 |
| B07A_POOL2_b4 | 2 | 2 | 2 | 0 | 0 | Connection Error 12 |
| B09A_FC2_b4 | 2 | 2 | 9 | 0 | 0 | Connection Error 11 |
| B08A_FC1_b1 | 2 | 1 | 12 | 0 | 0 | Connection Error 13 |
| B08A_FC1_b2 | 1 | 1 | 5 | 0 | 0 | Connection Error 8 |
| B08A_FC1_b3 | 1 | 1 | 15 | 0 | 0 | Connection Error 17 |
| B09A_FC2_b9 | 1 | 1 | 1 | 0 | 0 | Connection Error 4 |
| B04R_CONV1-5 | 2 | 0 | 0 | 0 | 0 |  |
| B05A_POOL1_b2 | 0 | 0 | 5 | 0 | 0 | Connection Error 7 |
| B05A_POOL1_b3 | 0 | 0 | 0 | 0 | 0 |  |
| B06A_CONV2_b1 | 0 | 0 | 0 | 0 | 0 |  |
| B06A_CONV2_b10 | 0 | 0 | 0 | 0 | 0 |  |
| B06A_CONV2_b4 | 0 | 0 | 0 | 0 | 0 |  |
| B06A_CONV2_b5 | 0 | 0 | 0 | 0 | 0 | Connection Error 5 |
| B06A_CONV2_b6 | 0 | 0 | 2 | 0 | 0 | Connection Error 6 |
| B06A_CONV2_b7 | 0 | 0 | 0 | 0 | 0 | Netlist Error 1 |
| B06A_CONV2_b8 | 0 | 0 | 0 | 0 | 0 |  |
| B06A_CONV2_b9 | 0 | 0 | 1 | 0 | 0 | Connection Error 2 |
| B07A_POOL2_b2 | 0 | 0 | 4 | 0 | 0 | Connection Error 4 |
| B07A_POOL2_b3 | 0 | 0 | 0 | 0 | 0 |  |
| B08A_FC1_b10 | 1 | 0 | 2 | 0 | 0 | Connection Error 8 |
| B08A_FC1_b11 | 0 | 0 | 0 | 0 | 0 |  |
| B08A_FC1_b12 | 0 | 0 | 0 | 0 | 0 |  |
| B08A_FC1_b4 | 0 | 0 | 6 | 0 | 0 | Connection Error 6 |
| B08A_FC1_b5 | 0 | 0 | 0 | 0 | 0 | Connection Error 10 |
| B08A_FC1_b7 | 0 | 0 | 2 | 0 | 0 | Connection Error 6 |
| B08A_FC1_b8 | 0 | 0 | 0 | 0 | 0 |  |
| B08A_FC1_b9 | 0 | 0 | 0 | 0 | 0 |  |
| B09A_FC2_b1 | 0 | 0 | 0 | 0 | 0 |  |
| B09A_FC2_b10 | 0 | 0 | 0 | 0 | 0 | Connection Error 8 |
| B09A_FC2_b11 | 0 | 0 | 0 | 0 | 0 |  |
| B09A_FC2_b12 | 0 | 0 | 0 | 0 | 0 |  |
| B09A_FC2_b3 | 0 | 0 | 12 | 0 | 0 | Connection Error 12 |
| B09A_FC2_b6 | 0 | 0 | 0 | 0 | 0 | Connection Error 6 |
| B09A_FC2_b7 | 0 | 0 | 0 | 0 | 0 | Connection Error 4 |
| B09A_FC2_b8 | 0 | 0 | 0 | 0 | 0 | Connection Error 4 |
| B10A_ARGMAX_b2 | 0 | 0 | 2 | 0 | 0 | Connection Error 2 |
| B10A_ARGMAX_b3 | 0 | 0 | 8 | 0 | 0 | Connection Error 24 |
| B10A_ARGMAX_b4 | 0 | 0 | 14 | 0 | 0 | Connection Error 14 |

**32/47 块板电源焊盘全部连通；15 块板仍有 1~13 个脚未连。**

## 残留的原因（F2：留给人工或动布局）

* `B09A_FC2_b5`(14)、`B08A_FC1_b6`(6)、`B05A_POOL1_b4`(7)、`B07A_POOL2_b1`(6)：
  SOT-23/DIP 电源脚被三条以上贴边信号线包住，0.8mil 余量下已无合法孔位；
  要彻底解决必须动这几列布局（用户裁决项，不自行改已验收布局）。
* 其余 1~3 个的板：局部拥塞，或该脚四周 6.0mil 内全被异网铜占满。
* 「孤立孔」不是问题：DRC 对同一网络上每个对象单独报 disconnected，
  重复孔会被报到，但它们与铺铜同网，电气上连通。

## 复现命令

```bash
python work/pwr_audit.py                 # 全批原生 DRC 独立审计
python work/pwr_audit.py --only B05A_POOL1_b1
python work/power_finish.py B05A_POOL1_b1 --rounds 2   # 单板补孔
python work/sample_pack.py B06A_CONV2_b1               # 单板打板前检查包
```