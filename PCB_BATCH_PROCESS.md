# PCB 组批量布局处理流程（主控文件）

> **用法**：新对话引用本文件后，下发指令 **"处理 <组名> 组所有 PCB 布局"**（如
> "处理 B04 组所有 PCB 布局"、"处理 B03 组所有 PCB 布局"），即按本文件定义的
> 三阶段流水线执行。工程目录：`D:\Document\tempPrj\74Series-CNN`。
>
> **必读**：本文件 + `LAYOUT_LESSONS_20261121.md`（通用经验规律）。新对话应同时引用两者；
> 若只引用本文件，主控中也已内含全部铁律，可直接执行。
>
> **重要前提（用户 2026-11-21 声明）**：所有历史文件（旧数据包、旧布局、旧备份、
> 旧规范中记录的"板框与内容脱节"等异常）**一律不再具有参考性**。用户已手动重新
> 修复了所有板卡板框与排针，**当前 EDA 中的板框和排针全部正常**。
> 一切以阶段 1 从 EDA **重新导出**的实际数据为唯一事实来源，不读取、不信任任何历史记录。

---

## 0. 铁律（违反即作废）

1. **EDA 全局串行**：同一时刻**只有一个子代理/对话操作嘉立创 EDA**（端口 49620）。
   - 阶段 1（导出）和阶段 3（应用）**独占 EDA**，一次一个子代理。
   - 阶段 2（规划+离线仿真）的子代理**严禁碰 EDA**，可并行。
2. **一切以重新导出的实测数据为准**：不读取历史布局/备份/旧规范结论；板框和排针
   用户已修好且正常，直接用阶段 1 导出值，不做任何"脱节"假设。
3. **不许动的固定对象（严重变更=返工/作废）**：
   - **排针 J 系列**：位置、焊盘、层**绝对不许变更**。
   - **板框**（导出数据中 `outline` 的 polygon，layer 11，即板框 polyline 的 polygon）：
     形状、尺寸、层**绝对不许变更**，不移框/不改层/不重建。核对时比较导出的 outline polygon 数组。
   - **LED 全部 + Q/R/RP 模块**：位置、角度、层/安装面（正面/背面）、连线方式
     **全部不修改**（即这些器件的 x/y/rot/layer/net 一律保持阶段1导出值）。见铁律 5。
4. **"仿真"的准确定义**（用户明确）：仿真 = 检查板上**任何器件**是否有
   **器件重合 / 焊盘（铜箔）重合 / 越界**，**不是只看芯片 U**。
   用 `tools/layout_tools/check_all_overlap.py` 覆盖 U/LED/Q/R/J/RP 全部器件两两检查：
   逐焊盘中心距判断真实铜箔重叠（避免 bbox 误报配对模块）、本体重叠、异层焊盘过近
   (<88mil)、焊盘越出板框(<11.8mil 边距)。**必须 PASS（0 重合）才算仿真通过**。
   `simulate.py` 仅作芯片级辅助，不能替代全器件仿真。
5. **LED 规则（作为验收依据，LED 本身不动）**：现有 LED 已合规，规划须保证不被破坏：
   - LED 全部正面(layer1)、最右侧单列、**rot=0 横放**、竖向节距 ~120~122mil（≤150 硬限）；
   - **从下往上三组：电源指示 → 控制线指示 → 数据线指示**，跨组中心距 = 节距+~70（≈192mil）；
   - 每个非电源 LED 有同 y 的背面 Q+R1k+R10k 模块，电源灯 LEDP1 用同 y RP1。
   - **数值以阶段 1 重新导出的实测数据包为准**：若实测节距/组距/模块构成与上述经验值
     不同（例如某些板节距 95/125、电源灯用 R 而非 RP、有额外上拉 R 在板顶空带），
     以实测为准并在 report 标注，**不判 FAIL**。铁律是"LED/Q/R 坐标一个都不改"，
     不是"必须符合经验数值"。LED 规则数值仅作异常提示，不作为变更依据。
6. **丝印重叠不用管**（用户明确）。要修的是 **DIP 塑料本体重叠 + 焊盘间隙 + 排针对齐 + 走线**。
7. **改动前先备份**；任何应用后必须从 EDA 重新导出 + 全器件仿真 + DRC 复核，缺一不可。
8. **换列必须用同时设 X+Y 的脚本**（`tools/layout_tools/apply_xy.py`），只设 Y 会造成严重重叠。
9. 坐标单位 **mil**；板卡坐标系每板从阶段 1 数据实测确认（B 系列多为 y 向下为负）。
10. **芯片尺寸不统一，必须逐片实测，不许套表**：同板混有 DIP-14/16、PDIP-20 等多种封装。
    - 本体长度 = footprint 名 `L##.#-W##.#` 的 L(mm)×1000/25.4（逐片解析）；
    - 列内相邻间隙 = (上片本体半长 + 下片本体半长) + gap，**两片各用各自的 L**；
    - 焊盘半径 = 该焊盘 `pad=[形状,w,h]` 的 max(w,h)/2（OVAL 长边可能在 x，取最长边保守）；
    - `check_all_overlap.py` 已验证跨封装（窄体 DIP-16 vs 宽体 PDIP-20）重叠可检出。
11. **布线分工（用户 2026-11-22 明确，适用所有 PCB）**：AI **只负责信号线布线**；
    **GND / +5V / VLED 三个电源网络全部由用户手动处理**，AI 一律不碰——
    不铺铜(pour)、不 power-planes、不 via-stitch、不给电源网造任何铜/过孔、不 pour-rebuild。
    铺铜必须等信号线全部布通并验收后再由用户执行，避免过早铺铜占据走线通道（B01 教训）。
    验收 DRC 时电源网的 Connection Error 属用户负责范围，不判 AI 布线 FAIL。
12. **处理顺序（用户 2026-11-22 明确）**：B01 作为试点，信号线布通并验收通过后，
    再依次处理后续所有 PCB 板的信号线（一次一块，串行；每块同样遵守铁律 11）。
13. **难布网标记跳过（用户 2026-11-22 明确）**：遇到穷尽合理手段仍布不通的信号网，
    不要死磕、不要制造混乱走线或引入 Clearance 违规——在报告中明确标记该网为
    「留待用户处理」，然后跳过继续下一网。单网时间预算约 10-15 分钟，超时即标记跳过。
14. **走线角度规范（用户 2026-11-22 明确，同日澄清）**：走线**优先**水平/竖直/45° 标准角度，
    保持整齐（用户观察到子代理布线各方向都有、很混乱，故要求规范化）；但这**不是硬性禁止**——
    在**不得已**（通道狭窄、改标准角度会引入 Clearance 违规）或**有巨大优点**（显著缩短线长/
    减少过孔/避免绕行）时，**允许**使用其它角度。用户澄清原话：「'只允许水平、竖直、45°，
    禁止任意角度'不是禁止，而是可以在不得已或者巨大优点条件下这样布线」。
    `autoroute --corner 45|90`、`route-short --corner 45|90`，手工/几何寻路优先标准角度网格，
    非标准角度段需在报告中说明理由。
15. **B02-B04 组布局前置核查 + 重新布局授权（用户 2026-11-22）**：布线前必须先用 EDA 现场
    `pcb dump` 核查元件是否在板框内（元件 y 落在 outline.bbox 的 [minY,maxY]）——**只读诊断的
    "信号网未连接数"不能作为"没布局"的证据**。实测：仅 B02 布局坏（101/102 元件在板外，
    仅 J20101 在内），B03×8/B04×6 布局合规（元件 100% 在板内，复用 `*_board.json` 作基线证据）。
    - B02 需先重新布局（把元件摆进板框，LED 最右单列/Q-R-RP 背面配对/芯片竖排不重叠）再升6层布线。
    - **铁律 3 的"固定对象(J/板框/LED/Q/R/RP)不许变更"在"元件在板外需重新布局"时解除**——
      用户 2026-11-22 明确授权 AI 全部重新布局（含移动 LED/Q/R/RP）。板框本身仍不许变。
    - 历史布局数据优先复用：`tools/B0x_batch/data/*_board.json`（B03/B04 已合规）。
16. **EDA 卡死可关进程重开（用户 2026-11-22 授权，老问题经常发生）**：检测到嘉立创 EDA 卡死
    （连接器 windows=[]、命令长时间无响应、多次轻读失败）时，代理/主控可自行关闭进程重开恢复，
    无需询问用户。环境：EDA 主进程 `lceda-pro.exe`（`C:\Program Files\lceda-pro\lceda-pro.exe`，
    Electron 多进程，多个实例正常），连接器是独立的 `easyeda.exe`（勿误杀）。恢复步骤见
    `tools/eda_recover.py` / 工具索引第 8 节。恢复后必须重新 fresh dump 确认持久化状态，
    并在报告记录卡死时间点与恢复动作。
18. **一个子代理只负责一张 PCB（用户 2026-11-23 明确，严禁违反）**：批量处理时，
    **每张板派发一个全新独立子代理**，该代理完成这一张板即结束；**严禁用 SendMessage 给同一个
    代理不断追加新板任务**——会导致重复压缩上下文、严重降智，最终 API 断连挂掉（B03/B04 批量
    曾因此失败）。主控为每张板新建 Agent，任务单一明确（一块板的布线+原始DRC留档+报告），
    完成后主控独立复核，再派发下一块的新代理。

17. **B02 试点验证的模式（2026-11-22，必须推广）**：
    - **布局在板内的判据**：以 EDA 现场 `pcb dump` 的元件 y 是否落在 outline.bbox [minY,maxY] 为准，
      **不看历史 board.json**（其 y 可能是板外正值）。B02 布局坏是 y 为正值(+360~+3165)，修复用
      **整体 Y 镜像(y→-y)** 保持几何关系，再单独处理首列芯片与排针冲突 + LED 节距 + RP 归位。
    - **主控必须现场复核，绝不采信代理报告的 Clearance**：B02 代理报告写 Clearance=0，主控现场
      DRC 实为 Clearance=4（CNT0 网悬空残线重布引入）。每板布线后主控必须独立跑 `pcb drc --json`
      确认 Clearance=0，否则不放行。
    - **多窗口歧义**：工程可能被打开多个窗口（如 5f9bd39e/8c7aab56），所有命令必须显式
      `--window <固定uuid>` 避免歧义。
    - B02 终值：信号网未连接 252→0，Clearance=0，713 走线/50 过孔，100% H/V/45°，pours=0，saved。

---

## 1. 目标组与板清单（从 BOARD_PROCESS_ORDER.json 动态解析）

**解析规则（必须严格遵守）**：
- 只遍历 `BOARD_PROCESS_ORDER.json` 的 `done` 与 `queue` 两个**数组**，
  读其中每个元素的 `board`（板名）与 `pcb`（uuid）字段。
- **不解析** `mode`/`per_board_deliverable` 等字符串字段里的示例文字，也不看 `next` 字段。
- 筛选条件：板名以 `<组名>-` **或** `<组名>_` 开头（兼容 B04-1 与 B01_SUPERVISOR 两种命名）。
- 同一 board 名若在 done/queue 都出现，去重取一条（以 queue 的状态为准）。
- **"处理 X 组所有 PCB"= 处理该组全部板，包括状态为 done-verified 的板**——
  用户已手动修好板框排针，需在新的正常基线上统一重新优化，不受旧 status 影响。
  JSON 中的 `phase`/`status`/`per_board_deliverable` 等是历史语义，仅 board/pcb 有效。
- 若指令组名在 JSON 中无匹配，向用户确认。

---

## 2. 路径泛化规则（重要）

`<组名>` = 指令中的组名（如 `B04`、`B03`），全部路径按此泛化：

| 用途 | 泛化路径 |
|---|---|
| 阶段1数据包/网表 | `tools/<组名>_batch/data/` |
| 阶段2规划产物 | `tools/<组名>_batch/plans/` |
| 阶段3应用产物/备份 | `tools/<组名>_batch/applied/` |
| 通用工具（与组无关） | `tools/layout_tools/` |

**不要使用任何历史目录**（如 `tools/b04_1_relayout/`、`tools/b0X_*_work/`、
`tools/b0X_*_exec/`）——它们都是历史遗留，不再参考。新任务一律用上表泛化路径。

---

## 3. 三阶段流水线总览

```
阶段1 导出（1 个代理，独占 EDA，串行）
  → tools/<组名>_batch/data/<板名>_board.json + 网表
阶段2 规划（每板 1 个代理，可并行，严禁碰 EDA）
  → tools/<组名>_batch/plans/<板名>/layout.json + report.md（离线仿真 0 重合 PASS）
阶段3 应用（1 个代理，独占 EDA，串行）
  → 逐板应用坐标 + 重新导出 + 全器件仿真 + DRC，全部 PASS
主代理：阶段间验收，硬约束失败(重合/固定对象变动/DRC)才回退该板阶段2；
  指标未改善但硬约束满足 → 主代理裁决是否接受，不强制回退
```

---

## 4. 阶段 1：导出代理（1 个，独占 EDA）

### 派发提示词模板

```
你是数据导出代理，负责 <组名> 组所有 PCB 的网表与坐标导出。工程目录 D:\Document\tempPrj\74Series-CNN。

【铁律】你独占 EDA；本阶段不得派发其他碰 EDA 的任务。
【重要】所有历史文件不再参考。用户已手动修好全部板框和排针，当前 EDA 中的它们都正常。
        一切以你重新导出的数据为准。

先建目录：mkdir -p tools/<组名>_batch/data tools/<组名>_batch/plans tools/<组名>_batch/applied。
按第1节规则从 BOARD_PROCESS_ORDER.json 筛选 <组名>- 或 <组名>_ 开头的所有板(只解析 done/queue
数组的 board/pcb 字段，含 done-verified 板)，取 board 名与 pcb uuid。对每板依次执行：
1. health 确认 edaConnected:true（false 先等 30 秒重试；连续 3 次失败才
   taskkill 重启 EDA 等 40 秒，再 openProject）。与第7节异常处理一致。
2. openProject('86c1d8c59be2462ebb49fab075a5c297')。
3. openDocument(uuid) 后校验 getCurrentDocumentInfo().uuid === 本板 uuid。
4. 用泛化工具导出完整状态：
   python -I tools/layout_tools/export_board.py <uuid> tools/<组名>_batch/data/<板名>_board.json
   （含 outline polygon / 每器件 des/x/y/rot/layer/fp/bbox/pins[n,x,y,pad,net,rotation] / allPads）
5. 网表：复制 netlist_compare_v2/jlc_netlists/<板名>__*.net 到
   tools/<组名>_batch/data/<板名>_netlist/；缺失则从 pins 的 net 字段重建连接关系。
6. 记录 LED/Q/R/RP 与排针 J、板框 polygon 的当前值（作为固定对象基线，后续核对"未改动"）。

交付：tools/<组名>_batch/data/ 下每板一个 <板名>_board.json + 各板网表目录。
汇报：每板 outline polygon、板框尺寸、器件数(U/LED/Q/R/J)、焊盘总数、坐标系方向结论。
```

### 主代理验收
- 每板数据包存在且 `comps` 非空、`outline` 有 polygon。
- 每板 LED/Q/R/RP/J/板框基线已记录。

---

## 5. 阶段 2：规划代理（每板 1 个，可并行，严禁碰 EDA）

### 派发提示词模板（每板替换 `<板名>`/`<UUID>`/`<组名>`）

```
你是离线布局规划代理，负责 <板名> 的重新布局。工程目录 D:\Document\tempPrj\74Series-CNN。

【铁律】严禁碰 EDA：不许访问 localhost:49620、不许跑 bridge_run.py / 任何 eda_*.py /
export_board.py / apply_xy.py（这些都会经桥接访问 EDA）、不许 kill/启动 lceda-pro。
你与其他规划代理并行，EDA 由别的阶段独占。
【重要】所有历史文件不再参考；板框和排针已被用户修好且正常，以阶段1数据包为唯一依据。
先 mkdir -p tools/<组名>_batch/plans/<板名>/ 建立本板独立目录。

必读：
1. 主控文件 PCB_BATCH_PROCESS.md（铁律全文）
2. tools/<组名>_batch/data/<板名>_board.json（实测数据包，一切几何以此为准）
3. tools/<组名>_batch/data/<板名>_netlist/（网表，信号流分组用）

目标（按优先级）：
1. DIP 塑料本体零重叠 + 焊盘间隙 ≥6mil（DRC 不查本体，必须离线算）
2. 排针对齐：列内按"排针理想 y"排序，排针连接多的芯片靠左列
3. 芯片间强连接相邻；总网络布线跨度尽量小
4. y 间隙尽量 12mil（满员列受物理极限可更小，不强塞）
5. 固定对象(排针J/板框/LED/Q/R/RP)完全不动，见铁律3/5

方法（参考 tools/layout_tools/optimize_v4.py）：
- 模拟退火；硬约束=本体不重叠+相邻列焊盘 y 错开≥6+板框内
- 目标=排针对齐×5 + 连接多的靠左 + 强连接(低权重) + 间隙奖励（w=5 为验证过的平衡点）
- 本体长度逐片从 footprint L##.#-W##.# 解析(×1000/25.4)；列内间隙按两片各自半长算
- 焊盘半径取 pad 最长边/2；板框约束用焊盘矩形(边距≥11.8)

离线验证（"仿真"=任何器件/焊盘重合检查）：
layout.json 只含要改动的芯片坐标，固定对象不在其中=保持原坐标。按以下链执行：

【硬判据工具——只有这两个有 FAIL，看退出码，0=PASS / 非0=FAIL，不解析 stdout】
1. python -I tools/layout_tools/make_layout_dump.py tools/<组名>_batch/data/<板名>_board.json \
     tools/<组名>_batch/plans/<板名>/layout.json tools/<组名>_batch/plans/<板名>/sim_dump.json
   （把规划坐标合成可仿真的完整 dump；不在 layout 的器件保持原坐标；本工具只生成文件）
2. python -I tools/layout_tools/check_all_overlap.py .../sim_dump.json
   【必做】检查所有器件(U/LED/Q/R/J/RP)两两的器件重合/焊盘铜箔重合/越界；
   退出码 0 = 0 重合 PASS；非 0 = FAIL
3. python -I tools/layout_tools/simulate.py .../sim_dump.json .../layout.json .../report.md .../preview.svg
   【辅助】芯片级本体/焊盘间隙/板框越界，退出码 0 = PASS；非 0 = FAIL
   - 注意：simulate.py 的芯片中心取自 layout.json（校验"规划方案"，非 EDA 实然）。
     EDA 实际应用后的坐标校验由 check_all_overlap.py(读 dump 实测坐标) + eda_drc.py +
     apply_xy.py 回读一致性硬校验(见阶段3)三者保证；simulate 仅作方案级辅助。

【纯报告工具——恒定退出码 0，无 PASS/FAIL 语义，禁止用退出码裁决；看 stdout 的前后对比数值】
4. python -I tools/layout_tools/pin_deviation.py .../sim_dump.json  排针偏差(新值)
5. python -I tools/layout_tools/wire_span.py .../sim_dump.json       走线跨度(新值)
   - 先取原值基线（同一工具跑原始 board.json）：
     python -I tools/layout_tools/pin_deviation.py tools/<组名>_batch/data/<板名>_board.json
     python -I tools/layout_tools/wire_span.py tools/<组名>_batch/data/<板名>_board.json
     再与新值对比，是否在 report 中写入"原值→新值"由主代理裁决。
   - 这两个只输出指标，是否改善由主代理对比"原值 vs 新值"裁决，不设退出码判据。
   - 硬约束(0重合/固定对象不动)已满足、但某指标未改善 → 不直接 FAIL，report 标注交主代理裁决。

- 合格底线 = check_all_overlap.py 与 simulate.py **两者退出码都为 0**（stdout 仅留档，不作判据）。
- 【固定对象核对】排针J位置/层、板框polygon(layer11)、LED/Q/R坐标与数据包原始值
  逐项一致（LED 规则见铁律5）；任何变动=FAIL 退回重做

交付（每板独立子目录，避免并行覆盖）：
- tools/<组名>_batch/plans/<板名>/layout.json  {"<des>":{"x":..,"y":..,"rot":..,"layer":..}, ...}
- tools/<组名>_batch/plans/<板名>/report.md  列分配、指标对比、0重合PASS原文、固定对象未动确认、异常

汇报：check_all_overlap.py 0重合PASS原文；排针偏差与走线跨度前后对比；
排针/板框/LED/Q/R 未变更确认；异常。
```

### 主代理验收
- 每板 check_all_overlap.py 必须 0 重合 PASS（任何器件/焊盘重合=FAIL）。
- 排针 J、板框 polygon(layer11)、LED/Q/R 与阶段 1 数据包逐项一致。
- 排针对齐/走线应尽量改善；若某板指标未改善但已满足全部硬约束（0重合、固定对象不动），
  不直接 FAIL，而是在 report 中标注并由主代理裁决是否接受（避免对已优化板强求改善而卡死）。
- 任一板 FAIL → 同一规划代理按 report 修正重验；不通过不进入阶段 3。

---

## 6. 阶段 3：应用代理（1 个，独占 EDA，串行）

### 派发提示词模板

```
你是坐标应用代理，负责把 <组名> 组所有规划坐标落地到 EDA。工程目录 D:\Document\tempPrj\74Series-CNN。

【铁律】你独占 EDA；本阶段不得并发其他碰 EDA 的任务。
【防坑】换列必须用 tools/layout_tools/apply_xy.py（同时 setState_X+Y），
        只设 Y 会造成芯片完全重叠（历史事故：DRC 391 Clearance Error）。

对每板依次执行（一次一板，串行）：
- 备份：先把当前 EDA 坐标导出为 tools/<组名>_batch/applied/<板名>_before.json
  （python -I tools/layout_tools/export_board.py <uuid> ...）
- 应用：python -I tools/layout_tools/apply_xy.py <uuid>
        tools/<组名>_batch/plans/<板名>/layout.json
        tools/<组名>_batch/applied/<板名>_apply_result.json
  （分批已内置；自动 save()；**回读一致性硬校验已内置**——实际 x/y 与目标偏差>0.5mil
   时 apply_xy.py 退出码 3 = FAIL，防止写错 X/Y 静默通过；result.json 内有 verify 明细）
- 验证（可执行命令；注意 `_after.json` 已是完整 dump，**不再需要 make_layout_dump**）：
  ```
  # 从 EDA 重新导出应用到后的真实状态
  python -I tools/layout_tools/export_board.py <uuid> tools/<组名>_batch/applied/<板名>_after.json
  # ① 全器件重合仿真(退出码0=PASS)
  python -I tools/layout_tools/check_all_overlap.py tools/<组名>_batch/applied/<板名>_after.json
  # ② 芯片级辅助(退出码0=PASS)
  python -I tools/layout_tools/simulate.py tools/<组名>_batch/applied/<板名>_after.json \
      tools/<组名>_batch/plans/<板名>/layout.json \
      tools/<组名>_batch/applied/<板名>_sim.md tools/<组名>_batch/applied/<板名>_sim.svg
  # ③ 真 DRC
  python -I tools/eda_drc.py <uuid>
  ```
  ④ 核对排针J/板框(layer11)/LED/Q/R 与阶段1数据包完全一致(未变更)。
  **关键**：验证必须用重新导出的 `_after.json`（EDA 实然），不要用 board.json+layout.json
  重新合成（那是应然，会掩盖 apply 错误）。
- 若发现任何器件/焊盘重合、DRC Clearance、固定对象被改：
  立即从 <板名>_before.json 回滚该板到应用前状态，**停下汇报该板失败**，
  应用代理不得自行大改、也不得自动重跑阶段2；是否重做由主代理裁决后重新派发。
  （与第3节"回退阶段2"的区别：那是主代理裁决后的动作，不是应用代理自动执行。）

交付：每板 tools/<组名>_batch/applied/<板名>_after.json + DRC/全器件仿真结果 + 备份路径。
汇报：每板应用统计(成功/回读一致/saved)、check_all_overlap 0重合PASS、
simulate 辅助、DRC计数、固定对象未变更确认、备份路径、异常。
```

### 主代理最终验收
- 全部板：check_all_overlap.py 0 重合 PASS + simulate 辅助 PASS + DRC 仅 Connection Error。
- 排针/板框/LED/Q/R 全部未变更（与阶段1数据包比对）。
- 全部坐标文件已归档，`BOARD_PROCESS_ORDER.json` 状态更新。

---

## 7. 异常处理总原则

- EDA 掉线/卡死：等 30 秒重试 health；连续 3 次失败 → 用 `python tools/eda_recover.py --recover`
  自动检测+关 lceda-pro 进程重开+恢复工程（用户已授权，见铁律16）；恢复后必须 fresh dump 验证。
- 换列方案若 DRC 报 Clearance：检查是否用了只设 Y 的脚本 → 用 apply_xy.py 重应用。
- 规划发现板上空间不够（满员列）：不强塞 12mil，保持物理极限间隙（经验 §2.3）。
- 任何失败都保留现场（dump + report），如实汇报，不隐瞒。
- **板框/排针已被用户修好且正常**：若导出后发现异常，向用户确认，不自行修改。

---

## 8. 工具与文件索引（全部为泛化/通用，不含历史文件）

| 工具 | 用途 |
|---|---|
| `tools/layout_tools/export_board.py <uuid> <out>` | 导出指定 uuid 的 PCB 完整状态（阶段1） |
| `tools/layout_tools/make_layout_dump.py <board.json> <layout.json> <out_dump>` | **把规划坐标合成为可仿真的 dump（阶段2必做，见下）** |
| `tools/layout_tools/check_all_overlap.py <dump>` | **全器件重合仿真（阶段2/3必做，退出码0=0重合PASS）** |
| `tools/layout_tools/simulate.py <dump> <layout.json> <report.md> <preview.svg>` | 芯片级辅助仿真（退出码0=PASS） |
| `tools/layout_tools/wire_span.py <dump>` | 总网络布线跨度 |
| `tools/layout_tools/pin_deviation.py <dump> [out]` | 排针 y 偏差总和/平均 |
| `tools/layout_tools/optimize_v4.py <dump> <out> [iters] [gap]` | 排针对齐优化器（阶段2参考） |
| `tools/layout_tools/apply_xy.py <uuid> <layout.json> <result>` | 同时设 X+Y 应用（阶段3必须） |
| `tools/layout_tools/render.py` | 可视化对比 PNG |
| `tools/eda_recover.py --check` | EDA 卡死检测（只读；windows=[] + doc ls 失败双确认） |
| `tools/eda_recover.py --recover [--doc <uuid>]` | 卡死恢复：关 lceda-pro→重开→等连接器→openProject→fresh dump（用户授权，见铁律16） |
| `tools/bridge_run.py` | EDA 桥接执行封装 |
| `tools/eda_drc.py <uuid>` | 真 DRC（在 tools/ 下，不在 layout_tools/） |
| `BOARD_PROCESS_ORDER.json` | 板卡清单与 uuid（只解析 done/queue 数组的 board/pcb 字段） |

**离线仿真的完整链（阶段2关键，规划代理必须执行）**：
```
# layout.json 只含要改动的芯片坐标；固定对象(LED/Q/R/J)不在其中=保持原坐标
python -I tools/layout_tools/make_layout_dump.py <板_board.json> <板_layout.json> <板_sim_dump.json>
python -I tools/layout_tools/check_all_overlap.py <板_sim_dump.json>   # 硬判据: 退出码0=PASS
python -I tools/layout_tools/simulate.py <板_sim_dump.json> <板_layout.json> <板_report> <板_preview.svg>  # 硬判据: 退出码0=PASS
python -I tools/layout_tools/pin_deviation.py <板_sim_dump.json>       # 纯报告: 新值,退出码恒0
python -I tools/layout_tools/wire_span.py <板_sim_dump.json>           # 纯报告: 新值,退出码恒0
# 原值基线(同一工具跑原始 board.json),与前两行对比:
python -I tools/layout_tools/pin_deviation.py <板_board.json>
python -I tools/layout_tools/wire_span.py <板_board.json>
```
**硬判据只有前两个（check_all_overlap.py / simulate.py）看进程退出码（0=PASS，非0=FAIL），
stdout 仅留档、不作判据**；`check_all_overlap.py` 退出码 0 即代表 0 器件/焊盘重合、0 越界。
`pin_deviation.py`/`wire_span.py` 是纯报告工具（退出码恒 0），改善与否看数值前后对比，
由主代理裁决，不设退出码判据。

**历史文件一律不参考**：`tools/b04_1_relayout/`、`tools/b0X_*_work/`、`tools/b0X_*_exec/`、
旧备份 JSON、旧规范中记录的异常结论——全部忽略。
