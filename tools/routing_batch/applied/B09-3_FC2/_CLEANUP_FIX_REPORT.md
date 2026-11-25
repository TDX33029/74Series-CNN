# B09-3_FC2 收尾清理报告（仅回退 2 个 Clearance 违规网）

- 工程：74CNN-BRD（uuid `86c1d8c59be2462ebb49fab075a5c297`）
- 板：B09-3_FC2 / PCB117，doc uuid `4236c1ccc276d795`
- 窗口 W：`6d4695d1-2d1f-4c3f-98b4-203ed6952924`（操作前后 health 均确认唯一在线窗口、connector 1.19.0、documentUuid 匹配；op 前后无 churn）
- 执行时间：2026-11-25 05:51–05:55（本地时间；证据时间戳为 UTC 2026-11-24T21:51–21:55Z）
- 范围：仅 rip-up 2 网；**无重新布线、无追加其它板或网、未改 config.inf、未用 autoroute/route-short、未重新应用任何 plan**。

## 1. 决策与依据

上一修复终检 `_final_fix_drc.json` 中 Clearance=6，全部为板框 AABB 近似（outline `unexpected-start:R`），只涉及：

| 网 | 原 Clearance 项 | 形态 |
|---|---:|---|
| `/B09_S09_FC2/FC_B_LAT7` | 3 | Inner2 track 0.212mm、Bottom track 0.212mm、Top via 0.034mm |
| `LEDPWR_A` | 3 | Bottom track 0.254mm × 3 |

无网间间距、无同网过孔重叠。按指示仅回退这 2 网，其余 138 网保留；这 2 网留待用户手动处理。

## 2. 备份与只读 dry-run

- 备份：`easyeda pcb dump --include-copper --out tools/routing_batch/applied/B09-3_FC2/_before_cleanup_fix.json --window <W> --project 74CNN-BRD --doc 4236c1ccc276d795`，exit=0，`identityVerified=true`，copperLayers=6；备份文件 SHA256 `7d3cb1ac44067d0010b9626ca624a2c70e875c8ab47820e501f79d7884962f9c`。日志 `chunk_logs/_cleanup_before_dump.{stdout,stderr}.log`。
- `pcb nets` 回读：全板 221 网中两目标网名各**精确命中 1 次**，无同名歧义（`chunk_logs/_cleanup_nets.txt`）。
- `pcb rip-up` 无 `--dry-run` 选项，改用只读 `pcb track-list` / `pcb via-list --net` 做等效 dry-run：`FC_B_LAT7` 19 线 / 3 过孔、`LEDPWR_A` 7 线 / 0 过孔，与备份快照逐一吻合，且全部未锁定。结果存 `chunk_logs/_cleanup_dryrun_{lat7,ledpwr}_{tracks,vias}.json`。

## 3. 执行 rip-up（仅 2 网）

Python subprocess argv 列表逐项传 `--net`（避免 Git Bash 把 `/B09_...` 转义为 `C:/Program Files/Git/...`）：

```
easyeda pcb rip-up --net /B09_S09_FC2/FC_B_LAT7 --net LEDPWR_A \
  --window 6d4695d1-2d1f-4c3f-98b4-203ed6952924 --project 74CNN-BRD --doc 4236c1ccc276d795
```

- exit=0，`ok:true`，`nets` 严格为上述 2 网；`lines.requested=26`、`vias.requested=3`、`arcs.requested=0`、`skippedLockedTotal=0`。证据 `chunk_logs/_cleanup_ripup_result.json`、`_cleanup_ripup.stderr.log`；此前无效 `--dry-run` 尝试存 `_cleanup_ripup_dryrun.json`（命令本身不支持，未产生写入）。

## 4. 回读核对（rip-up 后、保存前）

Fresh dump `_after_ripup_cleanup_fix.json`（`identityVerified=true`，同窗口）：

| 项目 | before | after | 结论 |
|---|---:|---:|---|
| copperLayers | 6 | 6 | 保持 |
| lines | 3072 | 3046 | 减少 26 = 19+7 |
| vias | 382 | 379 | 减少 3 |
| `/B09_S09_FC2/FC_B_LAT7` lines/vias | 19/3 | 0/0 | 归零 |
| `LEDPWR_A` lines/vias | 7/0 | 0/0 | 归零 |
| 其它 138 网逐网 lines/vias 语义哈希 | — | 138/138 MATCH | 无任何差异 |
| arcs / pours / poured / regions / fills | 0 | 0 | 未生成其它铜 |

固定对象 SHA256 前 16 位（DFM 语义 JSON）：components `e1bc5f850c2b3c80`、outline `785f2eecddfcdf2c`、silk `bb4b0b512ed1b263`、rules `4d48420623a64bc0` —— 全部 MATCH。

## 5. save → doc reload → 终检

- `pcb save --window <W> --project 74CNN-BRD --doc 4236c1ccc276d795` → `saved:true`（`chunk_logs/_cleanup_save.json`）。
- `doc reload 4236c1ccc276d795 --window <W> --project 74CNN-BRD` → `✓ reloaded`（`chunk_logs/_cleanup_reload.json`），无超时、无窗口 churn、无连接器降级；**未执行 force-recover**。reload 后 health 仍唯一窗口 `6d4695d1-2d1f-4c3f-98b4-203ed6952924` / doc `4236c1ccc276d795`（`chunk_logs/_cleanup_health_after_reload.txt`）。
- 权威 dump `_after_cleanup_fix.json`：`identityVerified=true`，窗口与 doc 一致，`copperLayers=6`，lines=3046 / vias=379，2 目标网仍 0/0；其它 138 网 lines/vias 语义哈希 **138/138 MATCH**；四类固定对象哈希仍 MATCH；其余铜类别仍全 0。逐层线数 1=874、2=927、15=301、16=243、17=374、18=327（内层合计 1018，前值 1025，差值 7 全来自 2 目标网）。
- DRC：`pcb drc --json --timeout 180 --window <W> --project 74CNN-BRD --doc 4236c1ccc276d795` → `_final_cleanup_fix_drc.json`（exit=1，原生 `passed:false`）。

## 6. DRC 前后对账

| 指标 | 清理前 `_final_fix_drc.json` | 清理后 `_final_cleanup_fix_drc.json` |
|---|---:|---:|
| 原生 passed | false | false |
| 总违规 | 328 | 332 |
| Clearance Error | **6** | **0** |
| Connection Error | 322 | 332 |
| 信号未连接（排除 GND/+5V/+VLED） | 193（78 网） | **203（80 网）** |
| 电源违规（GND/+5V/+VLED） | 129 | 129（未变） |

- 信号未连接增加 10 条 = 2 个目标网新增断线点：`FC_B_LAT7` 8 条、`LEDPWR_A` 2 条；**其它 78 网逐网 Connection Error 计数完全不变**（均非 0 增量），129 条电源违规不变。
- 其它 138 已应用网在权威 dump 中残余铜为 0 变化、DRC 违例为 0 增量，全部保持。

### 6.1 Clearance 归零核对

清理后 DRC 全文（含 `nativeResult`）中 `Clearance` / `clearance` 字样出现 0 次，`counts` 无 Clearance 键；原 6 项 Board Outline 近似间距随 2 网铜删除全部消失。无新增网间间距或同网过孔重叠类违例。

### 6.2 泪滴幽灵残留（异常，未扩大处理）

权威 reload 后 DRC 新增 10 条 `objType=Teardrop` 的 "disconnected from other objects of the same network"，正是提示警惕的泪滴幽灵；与 B09-1/B08-4 清理记录同类（原生 TEARDROP 对象不属于 dump 的 copper 类别，rip-up 不清除，reload 后仍在）。**按任务边界不删泪滴、不扩大回退范围、不重新布线，逐项列明并留待用户手动处理**：

`FC_B_LAT7`（8 项）

| 序 | 坐标 mil | 对象 | message |
|---|---|---|---|
| 1 | 264.41, -188.21 | e2308 | `e2308 is disconnected from other objects of the same network` |
| 2 | 297.83, -196.18 | e2330 | 同上 |
| 3 | 2573.61, -19.74 | e2327 | 同上 |
| 4 | 2587.17, -20.51 | e2326 | 同上 |
| 5 | 2857.83, -551.18 | e2328 | 同上 |
| 6 | 2865, -570.48 | e2329 | 同上 |
| 7 | 317.14, -203.35 | e2331 | 同上 |
| 8 | 2980.98, -704.25 | e2309 | 同上 |

`LEDPWR_A`（2 项）

| 序 | 坐标 mil | 对象 | message |
|---|---|---|---|
| 1 | 3551.05, -3126.85 | e2477 | `e2477 is disconnected from other objects of the same network` |
| 2 | 3867.66, -3138.91 | e2476 | `e2476 is disconnected from other objects of the same network` |

除这 10 项外，清理前后非目标网的 DRC 违例集合完全不变；板框 AABB 近似这一已知限制仍在 dump 的 `partial[]` 中如实记录，但不再产生任何 Clearance 违例。

## 7. 结论

- rip-up 网数：**2**（`/B09_S09_FC2/FC_B_LAT7`、`LEDPWR_A`），无裸 rip-up、无第三方网受影响。
- 前后铜计数：lines 3072 → 3046、vias 382 → 379；2 目标网铜归零，其它 138 网逐网 lines/vias 哈希 138/138 一致。
- Clearance：**6 → 0**；DRC 原生 `passed:false` 如实保留（332 条 Connection Error，其中 10 条为上述泪滴幽灵）。
- 信号未连接：**193 → 203**（+10 全部为 2 目标网泪滴幽灵断线点；其它 78 网未变）。
- 层叠：**copperLayers=6 保持**；固定对象（components/outline/silk/rules）哈希前后 MATCH。
- saved：**true**；doc reload 成功，无需 force-recover；窗口 UUID：`6d4695d1-2d1f-4c3f-98b4-203ed6952924`（前后一致）。
- 异常：10 条泪滴幽灵断线点（详见 6.2），按范围约束未处理。

## 8. 证据路径

（相对目录 `D:\Document\tempPrj\74Series-CNN\tools\routing_batch\applied\B09-3_FC2\`）

- 快照：`_before_cleanup_fix.json`、`_after_ripup_cleanup_fix.json`、`_after_cleanup_fix.json` 及各自 `.capture.json`
- DRC：`_final_cleanup_fix_drc.json`（对照 `_final_fix_drc.json`）
- 日志：`chunk_logs/_cleanup_before_dump.{stdout,stderr}.log`、`_cleanup_nets.txt`、`_cleanup_dryrun_{lat7,ledpwr}_{tracks,vias}.json`、`_cleanup_ripup_{result.json,stderr.log}`、`_cleanup_ripup_dryrun.json`（不支持的 flag 尝试）、`_cleanup_after_ripup_dump.{stdout,stderr}.log`、`_cleanup_save.json`、`_cleanup_reload.json`、`_cleanup_health_{before_save,after_reload}.txt`、`_cleanup_after_dump.{stdout,stderr}.log`、`_cleanup_drc.stderr.log`
