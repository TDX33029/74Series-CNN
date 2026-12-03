# 7 板返工执行结果（2026-12-03 现场）

## 一、落板结果（全部已 save，真实 `pcb drc` 复核）

| 板 | 受影响网(可布) | 已布通 | 未布通 | 走线/过孔 | Clearance |
|---|---:|---:|---:|---|---:|
| B09A-12 | 3 | 3 | 0 | 1163 / 210 | **0** |
| B10A-2 | 9 | 9 | 0 | 129 / 13 | **0** |
| B10A-3 | 9 | 9 | 0 | 57 / 7 | **0** |
| B10A-1 | 39（另 13 个单焊盘网无需布线） | 37 | 2（DATA0、ARGMAX_DONE） | 353 / 62 | **0** |
| B07A-1 | 51 | 46 | 5（KC1、S_WT、P2_DONE、P2_START、POOL2_BUSY） | 617 / 100 | **0** |
| B08A-1 | 99 | 83 | 16（见 `work/B08A-1/`） | 760 / 116 | **0** |
| B05A-1 | 51 | 34 | 17（见 `work/B05A-1/`） | 964 / 133 | **0** |

DRC 里剩余 Connection Error 全部是 GND/+5V/+VLED（电源铺铜，F1）+ 未布信号网；
没有任何 Clearance Error。

## 二、执行中修掉的三个真问题

1. **路由器 `stuck` 标记跨迭代残留**（`router_neg18.py`）
   低预算迭代把网标 stuck 后，后续 8M 迭代不再尝试 ⇒ 整网“假失败”。
   B10A-2 的 `ARGMAX_BUSY_N` 实测 3M 可布通（27.8s），修复后 iter2 一次布通。
   已改为每轮迭代开头 `stuck = set()`。

2. **`pcb import-changes` 把 B10A-3 的 J20901 搬到板外**
   rot90/左边缘 → rot0/y≈-319，导致该连接器 9 网 1 秒全 failed。
   已按 pre-import dump 复位：rot90、bbox 中心 (107.5,1614.17)、**64/64 焊盘 0.000 mil**，
   其余 90 器件零位移。

3. **布线器 inflation 常量小于真实规则**（详见 AGENTS.md K63）
   `TRACK_INFLATE=10.5`（需 14.02）、`PAD_INFLATE=10`（需 10.98）、
   `VIA_TRK_INFLATE=22`（需 22.98）。离线 `verify_plan` 报 0 error，EDA 仍报
   Clearance（实测 1.314 / 3.314 / 4.000 / 5.617 mil）。
   补布一律用 `--track-inflate 14.5 --pad-inflate 12 --via-trk-inflate 23`
   （`work/repair_serial.py`），逐对消除后 verify=0 才允许写入。

另：B08A-1 有一处**布局**级焊盘冲突（R306 GND 焊盘 vs U9056 +5V 通孔 4.16 < 5.98），
已把 R306 上移 4 mil 消除，复测 Clearance=0。

## 三、未完成项与阻塞

1. **netlist 重导出被连接器阻塞**：
   `easyeda sch netlist --type protel` 返回
   `EDA_CALL_FAILED: Netlist export returned no file`（连接器自报
   `schematic.export.netlist` degraded，重试/重载/换页均无效）；
   官方桥 `localhost:49620` 当前未运行（`easyeda-pro` 不在 PATH）。
   ⇒ `Simulation3/B10/{B10A-1,B10A-2,B10A-3}_ARGMAX.net` 仍是 11-30/12-01 的旧文件，
   未反映 12-03 的 22 处改名。**不能**拿它们重跑 `merge_joint_current.py`。

2. **16 向量仿真**：`REWORK_TARGET_SIM_20261203.log` 已在 05:05 得到
   `ALL 16 VECTORS: PASS`，但那是**虚拟目标模型**；因第 1 条阻塞，尚未在当前
   EDA 网表上重跑。逻辑层面本轮只改 PCB 走线（原理图未动），模型应等价，
   但按口径**不能**把虚拟 PASS 记为实物 PASS。

3. **每板仍有少量受影响网未布通**，根因是底部 IC 行贴住连接器
   （第一排 IC `minY=444`，J3/J4 本体上缘 431，逃逸缝仅 **13 mil**），
   51~99 个连接器网必须挤过同一条缝。B09A-12 当年遗留的 3 个网是同一原因。
   彻底解决需动布局（IC 块整体上移 ~300 mil，顶部有 364 mil 余量），待用户裁决。

## 四、文件索引

- 每板状态：`work/<BOARD>/HANDOFF_STATUS.json`
- 最终 plan：`work/<BOARD>/plan_final.json`
- 原始 DRC：`work/<BOARD>/d_drc.json`（B08A-1 为 `drc_after_nudge.json`）
- 补布工具：`work/repair_serial.py`（支持 `--track-inflate/--pad-inflate/--via-trk-inflate`）
- 写入工具：`.work_b05r_route_20261202/rework/apply_delta.py`（15 网/块，每块 save+reload）
