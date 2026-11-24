# B08-4_FC1 收尾清理报告（单网回退）

- 板名：B08-4_FC1，板 uuid：`bee5fd029b4385d7`；工程：74CNN-BRD，工程 uuid：`86c1d8c59be2462ebb49fab075a5c297`
- EDA 窗口 UUID：`0b6ca250-23d5-48bb-b36e-ab17830e6e8a`（全过程未变更；health 连续确认同一工程/同一 PCB 前台）
- 所有 EDA 命令显式带 `--window` / `--project`，写操作带 `--doc`；仅回退 1 网，其余 175 网布线保留；未重新布线、未追加任何其它板或网、未改 config.inf、未使用 autoroute/route-short、未重新应用任何 plan。

## 回退对象

- 网名（完整核验，fresh 快照中唯一匹配）：`/B08_S09_FC1/FC_MAC_EN`
- rip-up 前铜：50 线 + 4 过孔；回退后铜：0 线 + 0 过孔。
- rip-up 仅指定该 1 网（`pcb rip-up --net /B08_S09_FC1/FC_MAC_EN`，经 Python subprocess argv 传参以规避 Git Bash 将 `/B08_...` 转义为 `C:/Program Files/Git/...`）；返回 `ok=true`，`lines.requested=50`、`vias.requested=4`、`arcs.requested=0`、`skippedLockedTotal=0`。网名核验与前后逐网哈希见 `_cleanup_ripup.py` / `_cleanup_ripup.log`。

## DRC 前后（权威原生 DRC，`--json`）

| 指标 | 清理前（终检 `_final_chunks_drc.json`） | 清理后（`_final_cleanup_drc.json`） |
|---|---:|---:|
| 违规总数 | 324 | 335 |
| 规则分布 | Clearance 1 + Connection 323 | Clearance 0 + Connection 335 |
| Clearance | 1（`/B08_S09_FC1/FC_MAC_EN` Board Outline to Via，0.203mm < 0.3mm，via @ (4, -1923.35)） | **0** |
| 信号未连接（排除 GND/+5V/+VLED） | 62 | **74** |
| 信号未连接网数 | 21 | 22（新增仅目标网） |
| GND/+5V/+VLED 未连接 | 261 | 261（未变） |

- 新增 12 个信号断线点**全部**属于被回退的目标网 `/B08_S09_FC1/FC_MAC_EN`（按 net 的 delta 核验：其它网均为 0），符合“62 + 该网新增断线点”的预期。
- 这 12 个断线点 `objType` 均为 `Teardrop`，是 rip-up 删除线/过孔后残留的原生泪滴孤立对象（`e153`–`e168`）；`teardrop-delete-plan` 仅处理旧计划的线条形泪滴，不覆盖原生 TEARDROP 对象，故按任务边界不额外清理，留待用户手动处理。

## 铜计数前后

| 回读 | 线 | 过孔 |
|---|---:|---:|
| 回退前备份（`_before_cleanup.json`） | 2919 | 369 |
| save+reload 终检（`_after_cleanup.json`） | 2869 | 365 |

差值 50 线 / 4 过孔，恰为目标网的全部铜；其它 175 目标网逐网 `lines/vias` 数量与语义哈希全部一致（0 项变化）。

## 固定对象核对

元件 / outline / silk / rules 与回退前原始基线 `_before.json` 对比（save+reload 后 `_after_cleanup.json`）：

| 对象 | 前 | 后 | 结果 |
|---|---|---|---|
| components | 114 / `63ef4b87697d6191` | 114 / `63ef4b87697d6191` | MATCH |
| outline | 3 / `785f2eecddfcdf2c` | 3 / `785f2eecddfcdf2c` | MATCH |
| silk | 342 / `403442d6f9bf9f8d` | 342 / `403442d6f9bf9f8d` | MATCH |
| rules | 10 / `4d48420623a64bc0` | 10 / `4d48420623a64bc0` | MATCH |
| copperLayers | 6 | 6 | MATCH |

## saved 与重载

- `pcb save`：`ok=true, result.saved=true`（`_cleanup_save.json`）。
- `doc reload bee5fd029b4385d7`：成功（saved → closed → reopened，`_cleanup_reload.json`）；未超时、连接器未降级，**未执行** force-recover。
- 重载后 fresh dump 与 DRC 均在同一窗口 `0b6ca250-23d5-48bb-b36e-ab17830e6e8a` 完成。

## 异常

- 无异常。rip-up 后 dump 出现预期的 `staleRisk` 提示（同一 handler 内引擎状态未刷新），按标准流程 save+reload 后消除；终检 dump 无 staleRisk。
- `pcb drc` 无 `--out` 参数，改用 `--json` 将 stdout 重定向到 `_final_cleanup_drc.json`（与清理前同格式）；DRC 进程因 `passed:false` 返回非零退出码，属预期（仍有非目标网残余未连接），JSON 结果完整。
- 板框仍为 AABB 近似（连接器固有报告），与本次回退无关。

## 证据路径（相对 `tools/routing_batch/applied/B08-4_FC1/`）

- 备份：`_before_cleanup.json`（文件 SHA256 `e9a0c4d1f388031caf249f390960b1b0a4654eaaaf65abe1de34e70f30d8e980`）
- rip-up 核验：`_cleanup_ripup.py`、`_cleanup_ripup.log`、`_after_ripup_check.json`
- 终检：`_after_cleanup.json`（文件 SHA256 `eada1fbfaafdd4ca8c82bc8b900129afb8d2b19a01cd1e16d93c36e4c7cb4537`）、`_final_cleanup_drc.json`
- 保存/重载：`_cleanup_save.json`、`_cleanup_reload.json`
- 独立复核：`_verify_cleanup.py`、`_verify_cleanup.log`
