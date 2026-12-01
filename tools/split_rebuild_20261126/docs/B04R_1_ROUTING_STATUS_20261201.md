# B04R-1 布线清空记录（2026-12-01，修正版）

## 结论

`B04R_CONV1-1-PCB`（`e24a9142b0f38e03`，工程 `74CNN-BRD-1129`）现在**真正没有走线**。  
重载文档后实测：`lines = 0`、`vias = 0`、`regions = 0`；真实 DRC 只剩 `Connection Error 435`，`Clearance = 0`。

## 第一次清线为什么没生效

- `pcb_Document.clearRouting()` 返回 `true`，但只清了当前内存里的图元；
- `pcb_Document.save()` 也返回 `true`，但**没有把删除落盘**；
- 执行 `doc reload`（保存→关闭→重开）后，2604 条线原样恢复。  
  所以用户看到的“走线还在”是真实情况，不是显示缓存。

## 正确的清线步骤

1. `pcb_PrimitiveLine.getAllPrimitiveId()` 取全部线 ID；
2. 逐条 `pcb_PrimitiveLine.delete(id)` —— 第一轮删除 2604 条，`fail = 0`；
3. `pcb_Document.save()`；
4. 重载后仍有 7 条残留（`C1_BM17`、`C1_P4_15`×3、`C1_ACC25`、`C1_ACC28`、`AUTO_2N2715`），再逐条删除并保存；
5. 再次 `doc reload` 复核：`lines = 0 / vias = 0 / regions = 0`。

## 最终状态

| 项 | 值 |
|---|---|
| PCB | `B04R_CONV1-1-PCB` / `e24a9142b0f38e03` |
| 工程 | `74CNN-BRD-1129` / `f915e75a7ef6476a9362d994bfcd2727` |
| 走线 | 0 |
| 过孔 | 0 |
| Region（含泪滴） | 0 |
| Clearance Error | 0 |
| Connection Error | 435（空板未布线状态） |
| 器件 / 层数 | 82 / 6 层，未改动 |

## 注意

- 以后清线不能只信 `clearRouting()` 的返回值，必须 **reload 后复查图元数量**；不 reload 的“0”是假象。
- 其他 B04R-2..11 与 B05-B10 此前没有写入正式信号走线，不需要清。
