# 电源铺铜计划（信号验收 Clearance=0 之后执行）

层分配（6 层，层间交替）
| EDA 层 | 用途 | 说明 |
|---|---|---|
| 1  (顶层) | GND   | 主板地，焊盘/过孔最多 |
| 2  (底层) | +5V   | |
| 15 (内1)  | GND   | |
| 16 (内2)  | +5V   | |
| 17 (内3)  | GND   | |
| 18 (内4)  | +VLED | 用户 2026-12-02 指定：单独一层做 VLED |

执行顺序（每块板）
1. `pcb pour-fit --net GND   --layer 1  --inset 20`
2. `pcb pour-fit --net +5V   --layer 2  --inset 20`
3. `pcb pour-fit --net GND   --layer 15 --inset 20`
4. `pcb pour-fit --net +5V   --layer 16 --inset 20`
5. `pcb pour-fit --net GND   --layer 17 --inset 20`
6. `pcb pour-fit --net +VLED --layer 18 --inset 20`
7. `pcb pour-rebuild`
8. `pcb drc` → 目标：**Connection Error 归零**（GND/+5V/+VLED 全部连通）
9. 孤岛处理：把被信号线切开的铺铜岛用 **同网过孔 + 同网短线** 连回主岛；
   优先用 `pcb via-stitch` 在孤岛内打同网过孔，落到相邻同网层；
   单层网（+VLED）的孤岛用 **同层同网短线（10 mil）绕行**连接，
   必要时 `pcb via` + 上下层同网短线成对使用。
10. 复跑 `pcb drc` + `pcb save` + `doc reload`，把原始 DRC 留档。

注意
- 未到「信号 Clearance=0」不许提前铺铜（F1）。
- +VLED 是单层，孤岛必须显式连回，否则 DRC 会报 VLED Connection Error。
- 铺铜后若出现 Clearance 违规，说明铺铜间距设置不足，用 `pcb drc-rules-set --pour-clearance` 放大后重铺。
