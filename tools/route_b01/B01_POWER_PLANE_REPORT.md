# B01_SUPERVISOR 电源网络铺铜报告

- 工程：74CNN-BRD，文档 B01 PCB uuid=564310954c577de3
- 执行环境：EasyEDA Pro 4.1.105 / easyeda CLI v1.19.0 / 连接器 1.19.0（健康，非 degraded）
- 执行时间：2026-11-22
- 备份：`tools/route_b01/B01_6layer_before_power_backup_20261122_0354.json`
- 铺铜前快照：`tools/route_b01/B01_6layer_routed.json`

## 1. 铺铜方案（dry-run 复核后执行）

重跑 `pcb power-planes --dry-run` 确认状态未变：6 层不变、GND→Inner1(15)、+5V→Inner2(16)、+VLED 列为 routeAsTracks。

执行命令：

```
easyeda pcb power-planes --gnd-layer 15 --power-layer 16 --project 74CNN-BRD --doc 564310954c577de3
```

返回结果 `ok:true`：

| 网络 | 层 | 结果 | 缝合过孔 |
|---|---|---|---|
| GND | 15 (Inner1) | 已铺铜，翻 PLANE (`gndPlaneFlipped:true`) | 24 |
| +5V | 16 (Inner2) | 已铺铜（信号层正片） | 1 |
| +VLED | — | 自动列为走线（18 tracks / 8 vias 计划） | — |

警告：`GND` 有 1 个焊盘找不到无冲突的打孔位置，未缝合（见 DRC）；stackup 提示未完全应用，但回读仍为 6 层。

## 2. 保存与重载

- `pcb save` → `saved:true`
- `doc reload 564310954c577de3` → `status:passed`、`saved:true`、125 元件就绪
- 重载后按规则执行 `pcb pour-rebuild`（重建 2 个铺铜）
- 注意：重载后回读 Inner1(15) 类型显示回退为 `SIGNAL`（Web 4.1.x 已知现象）；GND 铺铜仍为 net-bound 且以最终 DRC 为准，无 Plane-Zone/via 冲突报错。

## 3. DRC 前后对比

| 项目 | 铺铜前（主控现场） | 最终（save/reload 后） |
|---|---|---|
| Clearance Error | 0 | **0（硬指标达成）** |
| Connection Error | 260 | **107**（下降 153，约 59%） |
| 原生 verdict | — | `passed:false`（仅剩 Connection Error） |

最终 Connection Error 按网络分布：

| 网络 | 数量 | 说明 |
|---|---|---|
| GND | 37 | 主要为 TH pad 31、Teardrop 3、SMD 2、Via 1；内层 PLANE 上孤立焊盘/未缝合点 |
| +5V | 32 | 全部 TH pad，Inner2 正片铺铜被其它网络走线分割成孤岛 |
| +VLED | 15 | Bottom 层电阻列焊盘，被其它网络走线包围（见第 4 节） |
| 9 个信号网 | 23 | 原有未布信号网，非本次铺铜引入 |

## 4. +VLED 处理

1. `pcb autoroute --net +VLED --timeout 10m`（官方路由器，保留已有铜）：10 分钟后连接器超时并提示"写状态未知"。按假失败定律轻读验证，发现 +VLED tracks 18→58，说明写入曾落地，未重试。
2. 但 `save → doc reload` 后回读 +VLED tracks 仅 16 条（router 结果未持久化，`seqAbandoned` 记录 req_1278），DRC 中 +VLED 仍为 23 处未连接。
3. 检查未连接焊盘：20 个为 Bottom Layer SMD 焊盘，2 个 TH pad、1 个 Via（层 12）。
4. 按用户提示在 Bottom(2) 层手工铺 +VLED 铜区（`pcb pour`，全板矩形、自动避让其它网络），primitiveId=`faed54678fc0884a`，`poured:true`：
   - DRC +VLED 未连接 **23 → 15**；Clearance 仍为 0。
5. 剩余 15 个 +VLED 焊盘全部位于 Bottom 层同一列（x≈3143 mil，y=-86.5…-2586.5）。该列与相邻电阻另一焊盘（x=3177）之间有 **24 条其它网络横向走线穿越**，直连总线会造成短路；不改已布信号铜的前提下无法安全布通。故如实报告：+VLED **部分连通**（底层铺铜已接入主铜区，15 个焊盘仍孤立），未保留任何 Clearance 违规。

## 5. 最终验收

| 项目 | 结果 |
|---|---|
| DRC Clearance Error | **0** |
| Connection Error | 260 → **107** |
| 元件数 | 125（重载回读一致） |
| 固定对象（J/LED/Q/R/RP） | **99 → 99，逐项 0 变动** |
| 板框 bbox | 前后完全一致（minX=-5, minY=-3233.3465, maxX=3942.0079, maxY=5） |
| 铜层数 | 6 层保持 |
| 铺铜 | 3 个 net-bound 铺铜：GND@15、+5V@16、+VLED@2 |
| 最终铜统计 | 1938 条走线 / 130 个过孔 / 3 个铺铜（均为新增电源相关铜，未改信号网已有铜） |
| save + reload | 完成，`saved:true` |
| 快照 | `tools/route_b01/B01_power_done.json`（含 `.capture.json`） |

## 6. 结论

GND、+5V 电源层铺铜成功，Clearance Error 保持 0，固定对象与板框零变化，保存重载成功；Connection Error 从 260 降至 107。+VLED 通过底层铺铜部分改善（23→15），但因 24 条其它网络走线阻隔，无法在不动信号铜的前提下全部布通，剩余 15 个电阻焊盘仍孤立，需后续在允许调整信号走线时处理。
