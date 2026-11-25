# B08-5_FC1 收尾清理报告（仅回退 3 个违规网络）

## 范围与身份

| 项 | 值 |
|---|---|
| 工程 | 74CNN-BRD / `86c1d8c59be2462ebb49fab075a5c297` |
| 板 | B08-5_FC1 / `ddfb9317af5b3188` |
| 窗口 UUID | `b5fe1b22-2f58-40f9-b96c-1c69bf9e3fc4`（health 核验有效；前后 dump capture identityVerified=true） |
| 性质 | 收尾清理：仅回退 3 网，其余 146 网全部保留；无重新布线、无追加板/网、未改 config.inf、未用 autoroute / route-short |

## 回退目标（rip-up 网数 = 3）

| 网名 | 原因 | 清理前铜 (lines/vias) | 清理后 |
|---|---|---|---|
| `$2N2392` | Board Outline to Via 0.254mm < 0.3mm（bbox 近似） | 27 / 5 | 0 / 0 |
| `/B08_S09_FC1/FC_POINT_LAST` | 同网双过孔 Hole to Hole 0mm | 37 / 5 | 0 / 0 |
| `FC1_REQ_START` | Board Outline to Via 0.203mm < 0.3mm（bbox 近似） | 20 / 4 | 0 / 0 |

核验方式：`_cleanup_ripup.py` 在 fresh dump（`_before_cleanup.json`）中确认每网名唯一匹配（149 网唯一、无近似名冲突），然后用 Python subprocess argv 列表逐项传 `--net`（无 shell，`$` 与 `/` 不被展开/转义）。rip-up 返回 `ok=true`：lines requested 84、vias requested 14、`skippedLockedTotal=0`，nets 精确为上述 3 个。

## Copper 计数

| 阶段 | lines | vias |
|---|---|---|
| 清理前（`_before_cleanup.json`） | 2469 | 304 |
| 清理后回读（`_after_cleanup.json`，save+reload 后） | 2385 | 290 |
| 差值 | -84 | -14 |

其它 146 目标网逐网 lines/vias 哈希：前后 **0 处不一致**；清理后带铜网数 = 146，无额外网。

## DRC 对比（信号未连接排除 GND/+5V/+VLED 电源网）

| 指标 | 149 网应用后 `_final_chunks_drc.json` | 清理后 `_final_cleanup_drc.json` |
|---|---|---|
| Clearance Error | 3 | **0** |
| 信号未连接点 | 98 | **142** |
| 总 violations | 272 | 313 |
| Connection Error | 268 | 312 |
| Netlist Error（基线固有） | 1 | 1（保持不变，非本次引入） |
| 其它规则 | 无 | 无 |

信号未连接 142 = 原 98 + 3 网新增断线点：`$2N2392` 13、`/B08_S09_FC1/FC_POINT_LAST` 21、`FC1_REQ_START` 10（合计 44）。其它 146 目标网残余 Connection Error = 0。

原生 `passed=false`、`exit=1` 属预期（仍有 142 个信号未连接 + 基线 1 项 Netlist Error），DRC 结果已完整保留在 stdout JSON 中。

## 固定对象核对（清理前 vs save+reload 后）

| 对象 | before | after | 结果 |
|---|---|---|---|
| components | 109 / `22b98b312a1fa982` | 109 / `22b98b312a1fa982` | MATCH |
| outline | 3 / `785f2eecddfcdf2c` | 3 / `785f2eecddfcdf2c` | MATCH |
| silk | 328 / `73e6981a14ba1fc8` | 328 / `73e6981a14ba1fc8` | MATCH |
| rules | 10 / `4d48420623a64bc0` | 10 / `4d48420623a64bc0` | MATCH |
| copperLayers | 6 | 6 | MATCH |

## 保存与重载

- `pcb save`：`ok=true`、`result.saved=true`（`_cleanup_save.json`）。
- `doc reload ddfb9317af5b3188`：首次尝试因连接器 deadline 超时失败（目标标签已关闭、重开未确认，自动重试被抑制）；health 复核连接器正常、`doc ready` 可读 109 稳定元件后，**普通重试成功**（saved → closed → reopened），未使用 `--force-recover`。证据：`_cleanup_reload.stderr`、`_cleanup_reload2.json`。
- 重载后 dump（`_after_cleanup.json`）capture 身份与窗口/项目/板一致，`identityVerified=true`。

## 异常记录

1. reload 首次超时（详见上），普通重试恢复，未触发强制恢复。
2. `pcb drc` 无 `--out` 标志，改用 stdout 重定向到 `_final_cleanup_drc.json`（`--json --timeout 180`）。
3. 板框为 AABB 近似（连接器输出 `unexpected-start:R`），两项 Board Outline to Via 的间距为近似值；该 3 网已按要求留给用户手动处理。

## 证据路径（均相对 `tools/routing_batch/applied/B08-5_FC1/`）

- 备份/前后快照：`_before_cleanup.json`（+ `.capture.json`）、`_after_ripup_verify.json`、`_after_cleanup.json`（+ `.capture.json`）
- rip-up：`_cleanup_ripup.py`、`_cleanup_ripup_result.json`；前置校验日志见本次会话 stdout
- 清理前校验：`_verify_cleanup_ripup.py`、`_verify_cleanup_ripup.log`（VERDICT: PASS）
- 保存/重载：`_cleanup_save.json`、`_cleanup_reload.stderr`、`_cleanup_reload2.json`
- DRC：`_final_cleanup_drc.json`、`_final_cleanup_drc.stderr`；对照 `_final_chunks_drc.json`、`_before_drc.json`
- 最终独立复核：`_verify_cleanup_final.py`、`_verify_cleanup_final.log`（FINAL VERDICT: PASS）

结论：Clearance 归零；3 网铜清零；其余 146 网布线逐网哈希不变、残余 Connection Error 为 0；固定对象全部 MATCH；已保存并成功重载。
