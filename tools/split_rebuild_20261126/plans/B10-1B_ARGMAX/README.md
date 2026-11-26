# B10-1B_ARGMAX 离线规划输入

- 来源板：B10-1_ARGMAX
- 分配器件数：102（LED/Q/R/RP 已跟随其主 IC）
- 信号网：64 个；64 针连接器：2 片（每片 4GND+4x+5V+2VLED，54 数据脚）
- 板框：100 mm x 82 mm（由用户最终确认）

规划要求（见 PCB_BATCH_PROCESS.md / PLANNER_PLAYBOOK.md）：
1. 严禁 EDA / autoroute / route-short；只产出显式坐标 plan.json。
2. U 正面 rot90 列布局；LED/Q/R/RP 跟随主 IC 模块，绝不拆散 LED-Q-R 的 $-local 网。
3. 6 层显式坐标，Layer 0..5 -> 1/2/15/16/17/18；mil，y 向下为负。
4. 信号网必须 100% 布通，plan.json 不得出现 failed:true。
5. GND/+5V/+VLED 不规划铜/过孔，留用户手动。
6. 硬门禁：check_all_overlap / strict_check_all / verify_led_layout 全部 PASS。
