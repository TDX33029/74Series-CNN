# B02-B04 组 15 块 PCB 信号线布线最终汇总（2026-11-23）

## 一、总体结果

| 指标 | 结果 |
|---|---|
| 处理板数 | 15（B02×1 + B03×8 + B04×6） |
| 布局修复 | 1 块（B02：101 元件在板外，Y 镜像重布局后全部进板） |
| 全部升级 6 层 | 15/15（内层 15/16/17/18 全 SIGNAL，可走信号线） |
| Clearance Error | **15/15 全部 = 0**（主控逐块独立解析原始 DRC 确认） |
| pours / power-plane / via-stitch | 全部 0（电源网 GND/+5V/VLED 由用户手动处理） |
| 元件 / 板框 / 排针 / 丝印 | 全部零变动（B02 除授权的重布局外） |
| saved | 全部 true |

## 二、逐板结果（信号网未连接点数 = DRC Connection Error 排除电源网）

| 板 | 信号网未连接点（布线前→后） | 留待用户处理的网 | Clearance | 备注 |
|---|---|---|---|---|
| B02_TIMING | 252 → **0** | 无 | 0 | 重布局试点（Y 镜像），CNT0 网修复 4 Clearance 后全通 |
| B03-1_MEMORY | 400 → **0** | 无 | 0 | 全通 |
| B03-2_MEMORY | 410 → 16 | ADDR6/ADDR7/FC2_ADDR2/FC2_ADDR3/FC2_ADDR5 | 0 | |
| B03-3_MEMORY | 386 → 18 | MEM_D6/MEM_NOE_INT/NCS_LUT0_LO/DATA3/FC2_ADDR10 | 0 | |
| B03-4_MEMORY | 291 → 10 | MADDR16/MADDR17/POOL2_MEM_NCE_OUT | 0 | Netlist Error=1 基线既有 |
| B03-5_MEMORY | 273 → **0** | 无 | 0 | 全通 |
| B03-6_MEMORY | 274 → **0** | 无 | 0 | 全通 |
| B03-7_MEMORY | 279 → **0** | 无 | 0 | 全通 |
| B03-8_MEMORY | 268 → 2 | POOL2_OUT_ADDR7 | 0 | |
| B04-1_CONV1 | 596 → 26 | C1_ACC21/C1_REQ_QSTB/C1_REQ_START/DATA1/DATA3~7 | 0 | |
| B04-2_CONV1 | 596 → 410 | 151 个卷积密集网（C1_A*/C1_B*/C1_S12*/C1_P* 等） | 0 | 官方 router 密集网超时，6-12h 才能补完，按用户决策结案 |
| B04-3_CONV1 | — → 260 | 卷积密集网 | 0 | 旧批量代理降智期结果，硬指标达标结案 |
| B04-4_CONV1 | 468 → 80 | 25 个卷积 C1 网 + CLK | 0 | 单板新代理，布通率 87% |
| B04-5_CONV1 | 413 → **0** | 无 | 0 | 单板新代理，全通 |
| B04-6_CONV1 | 405 → **0** | 无 | 0 | 单板新代理，全通 |

**全布通 7 块**（B02/B03-1/5/6/7/B04-5/6）；部分布通 8 块（未布网均标记留待用户处理）。

## 三、硬指标验收方法（不采信代理报告）

每块板布线后，主控均**独立解析代理留档的原始 `*_final_drc.json`**（原生 DRC 原始输出），用自写脚本 `tools/route_b01/batch_verify.py` 判断 Clearance 与信号网未连接数，而非采信代理的文字报告。B02 曾出现代理报告写 Clearance=0、现场实为 4（CNT0 网）的情况，已修复并固化此复核规则（规范铁律 17）。

## 四、需用户手动处理的事项

1. **电源网 GND/+5V/VLED**：全部 15 块板未铺铜（pours=0），需用户在 EDA GUI 手动铺设。
2. **泪滴残留**：autoroute 反复重试难网时产生少量孤立泪滴（Connection Error 中 objType=Teardrop），非 Clearance 违规、不影响硬指标。用户可在 EDA GUI 一次性执行「工具 → 泪滴 → 移除并应用」清除全部板泪滴（见 `tools/route_b01/TEARDROP_CLEAR_METHOD.md`）。
3. **未布通信号网**：见上表"留待用户处理的网"列。其中 B04-2（151 网）/B04-3（260 点）最多——这两块是旧批量代理因上下文压缩降智期的结果；B04-4/5/6 改用单板单代理后布通率大幅提升（B04-5/6 全通）。
4. **Netlist Error=1**（B03-4/B04-5/B04-6）：基线既有（PCB 与原理图原有差异），非布线引入。

## 五、过程教训（已固化到 PCB_BATCH_PROCESS.md）

- 铁律 15：布线前必须用 EDA 现场 dump 核查元件在板内，不能看历史 board.json（B02 教训）。
- 铁律 16：EDA 卡死可用 `tools/eda_recover.py` 自动关进程重开（本批次实战恢复多次）。
- 铁律 17：主控必须独立解析原始 DRC，不采信代理报告（B02 CNT0 教训）。
- 铁律 18：**一张板 = 一个全新独立子代理，严禁同一代理追加多板任务**（旧批量代理降智挂掉，单板新代理布通率显著提升）。
- 效率：卷积密集网官方 router 单网 140-300s 成功率低、2 网以上批次必超时、route-short 会引入大量 Clearance 违规（禁用）；每板设 1-1.5 小时上限。

## 六、证据文件

- 每块板：`tools/route_b01/route_b0X/<板名>_before.json`（基线）、`_final.json`（fresh dump）、`_final_drc.json`（原生 DRC）、`_final_drc_window2.json`（独立复核）、`_ROUTE_REPORT.md`（报告）
- B02 重布局：`tools/route_b01/route_b02/B02_RELAYOUT_ROUTE_REPORT.md`、`B02_CNT0_FIX_REPORT.md`
- 复核工具：`tools/route_b01/batch_verify.py`、`verify_board_signal.py`、`audit_track_angles.py`
- 恢复工具：`tools/eda_recover.py`
