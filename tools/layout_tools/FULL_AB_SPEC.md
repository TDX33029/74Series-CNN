# 完整阶段A+B布局规范（pending板通用，2026-11-21）

> 适用：从未预处理的板（元件在板外默认位置）。需把 U/LED/Q/R/RP 全部从板外搬到板内并摆正。
> 固定对象只有：板框 polygon 和排针 J（二者绝对不动，不列入 layout.json）。

## 阶段A：U 分列
- U 全 rot=90, layer=1，按信号流分成若干列（列数参考：U<=10→3~4列，U=15→5~6列，U=18→6列，U=24→7~8列，U=26→8列，U=31→8列，U=33→9列）。
- 列 x 参考模板（8列）：375/770/1184/1592/1989/2400/2818/3236；9列加 3545。
- 列内按"排针理想y"排序，排针连接多的靠左列，强连接相邻。
- 逐片从 footprint L##.#-W##.# 解析本体长(×1000/25.4)，不套表。
- 硬约束：本体零重叠；同列相邻本体间隙8~12mil(满员可4~6mil但不0紧贴)；**同层不同网络焊盘真实间隙≥10mil**(真DRC阈值6mil,留余量;见CLEARANCE_FIX_GUIDE.md,跨列冲突用不等距列间距解决)。

## 阶段B：LED + 阻容背面
★从上往下 = 数据指示 → 控制线指示 → 电源指示★（y向下为负，故数据组y最大在最上，电源灯LEDP1在最下）
- **LED**：全部正面 layer1、rot=0、单列 x≈3845（最右，与排针相对）。
  - 21灯：节距122mil、跨组距192mil、y范围约-560~-3140（LEDP1=-3140）。
  - 32灯：节距95mil、跨组距165mil、LEDP1=-3150。
  - 分组按名称语义：数据(含DATA/OUT_DATA/IN_ADDR/OUT_ADDR/ADC/PSUM等)→控制(含MEM/BUSY/CLK/REQ/control等)→电源(LEDP1)。参考同构已完成板的 LED 顺序。
- **Q**：每个非电源LED同y配1个Q，背面layer2，x≈3535，rot=90。
- **R**：每个非电源LED同y配2个R，背面layer2，x≈3467+3603（若与Q焊盘重叠则微调，如3455/3615）。
- **RP**：背面layer2，与电源灯(LEDP*)同y，x≈3535（★必须远离LED列x3845至少300mil，不可放x3700+，否则RP(SMD+5V)与LEDP(TH GND)焊盘Clearance=0会真DRC失败——B09-4教训）。多电源灯板每个LEDP*各配1个RP，均放x≈3535。
- Q/R/RP 严格按网表 net 连通配对（每LED的Q接其控制信号、R配对），不遗漏不重复。

## 验证链（全部用 -I）
1. mkdir -p tools/<组>_batch/plans/<板名>/
2. 写完整 layout.json（全部 U+LED+Q/R/RP；板框/J 不列入）
3. python -I tools/layout_tools/make_layout_dump.py <board.json> <layout.json> <sim_dump.json>
4. python -I tools/layout_tools/verify_led_layout.py <sim_dump.json> <board.json>  【须 rc=0】
5. python -I tools/layout_tools/strict_check_all.py <sim_dump.json>  【须 rc=0】
6. pin_deviation/wire_span 新值 vs 原板基线写 report.md

## 交付
layout.json + sim_dump.json + report.md + preview.svg，均在 tools/<组>_batch/plans/<板名>/。
report.md 须含：两校验PASS原文、同层U-U最小焊盘gap值、LED分组顺序表、U列分配、固定对象未动确认。

## 样板（可读参考）
- tools/B07_batch/plans/B07-1_POOL2/（32LED，真DRC=0）
- tools/B08_batch/plans/B08-3_FC1/（24U/21LED重做版，同层U-U最小11.23mil，真DRC=0）
- tools/B06_batch/applied/B06-3_CONV2_before.json（21LED标准分组）

## 注意
- 真DRC是最终判据（阶段3做），离线PASS≠真DRC PASS，故间隙目标设10mil留余量。
- 非标准板（LED数≠21/32、RP数≠1、无J如B13）需据实测数量调整分组，节距用邻近值。
