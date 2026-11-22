# B02_TIMING — CNT0 网 Clearance 修复报告（2026-11-22）

- 工程：`74CNN-BRD`，PCB doc `a8a7bb9eb952a5f7`
- 固定操作窗口：`5f9bd39e-f5b5-4f99-a343-c37a86c1dc0e`（所有命令显式 `--window`，网名加 `MSYS_NO_PATHCONV=1`）
- 修复前备份：`B02_before_cnt0_fix.json`（主控现场快照）
- 修复前自采基线：`_baseline_dump_cnt0.json` / `_baseline_drc_cnt0.json` / `_baseline_check_cnt0.json`
- 最终快照：`B02_final_fixed.json`（save → doc reload → fresh dump）
- 修复方案：**方案A — 整网 rip-up + 官方 autoroute 单网重布**

## 1. 修复前基线（固定窗口 fresh dump + DRC）

- 原生 DRC：`passed:false`，`counts = {Clearance Error: 4, Connection Error: 176}`，`total=180`
- 4 个 Clearance Error 全部在 `/B02_S02_TIMING/CNT0` 网：
  1. Track↔Via @ (3269.53, -1502.1) Inner1 — CNT0 轨 `ba585f598e9417e4`(e818) 贴 `$1N992` 过孔 `bee0a92864e49d1b`(e39)，0.056mm < 0.152mm
  2. Track↔Via @ (3269.53, -1502.1) Inner1 — CNT0 轨 `f9c7b5957ba71b6a`(e819) 贴同一过孔，0.056mm < 0.152mm
  3. TH Pad↔Track @ (3165.46, -1146.47) Inner4 — CNT0 轨 `15a0d72b07798a46`(e816) 压 WAITV3 的 U2008.8 焊盘 `d5f55ec9039fff2ae65`，0mm < 0.152mm
  4. Hole↔Track @ (3145.51, -1142.21) Inner4 — 同一 CNT0 轨贴 U2008.8 孔，0.089mm < 0.176mm
- CNT0 旧布铜：10 轨 + 1 过孔。三层星形拓扑：U2008.3 → (L15) → 共用过孔 (3265.94,-1146.47) → (L2) R2026.2、(L18) U2006.14。
- 关于主控所述“信号网未连接点=4(CNT0)”：固定窗口原生 DRC 中 CNT0 的 4 项实际是上述 **Clearance Error**，其 Connection Error 为 0；176 条 Connection Error 全部为电源网（GND 127 / +5V 25 / +VLED 24，用户手动，未动）。

## 2. 违规根因分析

- 错误 1/2：CNT0 在 Inner1 的竖直段位于 x≈3265.94，距异网 `$1N992` 过孔中心 (3285.08,-1503.53) 仅 19.1mil；过孔半径 12 + 线宽半宽 5 + 规则净距 6 = 需 ≥23mil，实际边沿净距仅 2.2mil。
- 错误 3/4：CNT0 在 Inner4 的水平段 y=-1146.467 横穿 WAITV3 的 U2008.8 通孔焊盘（中心 (3145.5,-1122.2)，OVAL 长轴沿 y 约 68.9mil，向下延伸至约 -1156.65），轨线落在焊盘/孔铜上。
- 两条均为先前“悬空残线 rip-up 后逐网重布”手工落线贴近异网铜所致。

## 3. 修复执行（方案A）

1. `pcb rip-up --net /B02_S02_TIMING/CNT0`：删除 10 轨 + 1 过孔；回读 CNT0 lines=0、vias=0。
2. `pcb autoroute --net /B02_S02_TIMING/CNT0 --layers 1,2,15,16,17,18 --optimize completion --timeout 5m`：
   - router `success:true`，`successNetsCount 1/1`，`failedNets []`，4444ms；
   - 新建 12 轨 + 1 过孔，保留铜未丢（`lockedLost:[]`）。
3. 新布铜（全部 0/45/90°）：U2008.3 → L15 45° 到 (3261.99,-1505.72) → 竖直上到 (3261.99,-1140.58)（已左移避开 `$1N992` 过孔）→ 45° 到新过孔 (3277.37,-1125.20)；R2026.2 → L2 竖直到 (3263.04,-1110.87) → 45° 到同一过孔；过孔 → L18 45° 到 (3224.37,-1072.20) → 水平经 (3014.83,-1072.20)（从 U2008.8 焊盘上方绕开）→ 折返至 U2006.14 (2163.7,-650)。
4. 每步 `save → doc reload → DRC`：save 返回 `saved:true`。

## 4. 修复后验证（最终 save → doc reload → fresh dump → DRC）

| 指标 | 修复前 | 修复后 |
|---|---|---|
| Clearance Error | **4** | **0** ✓ |
| Connection Error（总） | 176 | 176（仅电源网，未动） |
| └ 信号网 Connection Error | 0 | **0** ✓ |
| CNT0 网连通 | 物理连通但有 4 处 Clearance | 3 焊盘两两连通举证 PASS（U2008.3↔R2026.2、R2026.2↔U2006.14、U2008.3↔U2006.14，均 `connected:true`、`exact-centerline`、1 via）✓ |
| 走线 / 过孔 | 711 / 50 | 713 / 50（CNT0 由 10+1 → 12+1） |
| `pcb check` errors / clearance / dangling / nonOrthogonal | 2 / 2 / 0 / 0 | **0 / 0 / 0 / 0** ✓ |
| 走线角度 | — | 新增段全 H/V/45° ✓ |
| 铺铜 pours / poured / regions / fills | 0 / 0 / 0 / 0 | **0 / 0 / 0 / 0** ✓ |
| 元件（102 件 x/y/rotation/layer/primitiveId） | 基线 | 0 处差异 ✓ |
| 板框 bbox | (-5,-3233.3465)→(3942.0079,5) | **完全一致** ✓ |
| J20101 | (100,-1615) rot90 L1 | **未动** ✓ |
| saved | — | **true** ✓ |

- 两窗口状态一致：工作窗 `5f9bd39e` 与并列窗 `8c7aab56` 指向同一文档（`tabId a8a7bb9eb952a5f7@86c1d8c59be2462ebb49fab075a5c297`）；修复后两窗 DRC 均为 `counts={Connection Error:176}`、Clearance=0，无需关闭任何窗口或改动 EDA 进程。
- 最终原生 DRC `passed:false` 仅因 176 条电源网 Connection Error（用户明确“不管”，禁令不铺铜不造铜），与 Clearance 无关；Clearance Error = 0。

## 5. 结论

**B02 Clearance=0 验收通过。** 4 个 Clearance Error 全部消除，CNT0 网连通，信号网未连接点（原生 DRC Connection Error）=0，pours=0，元件/板框/J20101 全部未动，最终 `saved:true`。
