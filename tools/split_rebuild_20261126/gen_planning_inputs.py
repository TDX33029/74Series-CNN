"""Generate per-new-board offline planning input files from the final
partitions.  Each board gets a directory with:
  - board.json   : assigned comps (from source board JSON) + outline 100x82
  - netlist.txt  : the split Protel2 netlist (already generated)
  - plan_input.json : source, members, signal nets, header count, area
  - README.md    : planner instructions (LED follows main IC, 6 layers, etc.)

Run: python -I gen_planning_inputs.py
"""
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
PART = os.path.join(HERE, "partitions")
PLANS = os.path.join(HERE, "plans")
os.makedirs(PLANS, exist_ok=True)
NETLISTS = os.path.join(HERE, "split_netlists")


def main():
    boards = []
    import glob
    for fn in sorted(glob.glob(PART + "/*_final.json")):
        p = json.load(open(fn, encoding="utf-8"))
        for nb in p["new_boards"]:
            d = os.path.join(PLANS, nb["name"])
            os.makedirs(d, exist_ok=True)
            info = dict(nb)
            info["netlist"] = os.path.basename(
                os.path.join(NETLISTS, nb["name"] + ".txt"))
            json.dump(info, open(os.path.join(d, "plan_input.json"), "w",
                                 encoding="utf-8"), ensure_ascii=False, indent=1)
            shutil.copy(os.path.join(NETLISTS, nb["name"] + ".txt"),
                        os.path.join(d, "netlist.txt"))
            readme = """# %s 离线规划输入

- 来源板：%s
- 分配器件数：%d（LED/Q/R/RP 已跟随其主 IC）
- 信号网：%d 个；64 针连接器：%d 片（每片 4GND+4x+5V+2VLED，54 数据脚）
- 板框：100 mm x 82 mm（由用户最终确认）

规划要求（见 PCB_BATCH_PROCESS.md / PLANNER_PLAYBOOK.md）：
1. 严禁 EDA / autoroute / route-short；只产出显式坐标 plan.json。
2. U 正面 rot90 列布局；LED/Q/R/RP 跟随主 IC 模块，绝不拆散 LED-Q-R 的 $-local 网。
3. 6 层显式坐标，Layer 0..5 -> 1/2/15/16/17/18；mil，y 向下为负。
4. 信号网必须 100%% 布通，plan.json 不得出现 failed:true。
5. GND/+5V/+VLED 不规划铜/过孔，留用户手动。
6. 硬门禁：check_all_overlap / strict_check_all / verify_led_layout 全部 PASS。
""" % (nb["name"], nb["source"], len(nb["members"]),
            nb["signal_nets"], nb["headers"])
            open(os.path.join(d, "README.md"), "w", encoding="utf-8").write(readme)
            boards.append(nb["name"])
    json.dump(boards, open(os.path.join(HERE, "inventory", "new_boards.json"), "w",
                           encoding="utf-8"), ensure_ascii=False, indent=1)
    print("prepared", len(boards), "board planning dirs")


if __name__ == "__main__":
    main()
