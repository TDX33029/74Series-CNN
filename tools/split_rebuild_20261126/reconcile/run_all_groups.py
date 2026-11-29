#!/usr/bin/env python3
"""B05~B13 全链一键重跑 —— 改任何上游后必须整条重跑。

为什么必须有这个脚本（B04 的血教训）：
  曾经改了 B04_build.json 但没重跑 conn_pinmap，导致 285 个跨板网里
  234 个没接上，而验证脚本报 100%。顺序错了就是假通过。

本脚本固定正确顺序，任一步非 0 退出即中止：
  1. build_group_model.py --all     从 PCB dump 建组模型
  2. plan_group_v2.py --all         递归二分切板
  3. renumber_group.py --all        位号全局唯一化
  4. build_group_list.py --all      生成每板 build 清单（读重编号后的模型）
  5. gate_group.py --all            7 项离线闸门

注意：build_group_list **必须**在 renumber 之后跑，否则 ref 写回旧位号，
闸门 C1 会报"漏器件/多出器件"。

用法：
  python -I reconcile/run_all_groups.py
  python -I reconcile/run_all_groups.py --skip-gate
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable or "python"

STEPS = [
    ("① 建组模型", ["build_group_model.py", "--all"]),
    ("② 切板规划", ["plan_group_v2.py", "--all"]),
    ("③ 位号重编", ["renumber_group.py", "--all"]),
    ("④ build 清单", ["build_group_list.py", "--all"]),
    ("⑤ 离线闸门", ["gate_group.py", "--all"]),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-gate", action="store_true")
    a = ap.parse_args()

    steps = STEPS[:-1] if a.skip_gate else STEPS
    for name, args in steps:
        cmd = [PY, "-I", os.path.join(HERE, args[0])] + args[1:]
        print("\n" + "=" * 70)
        print(name, " ", " ".join(args))
        print("=" * 70)
        sys.stdout.flush()
        r = subprocess.run(cmd, cwd=ROOT)
        if r.returncode != 0:
            print("\n!! %s 失败（退出码 %d），中止" % (name, r.returncode))
            return r.returncode
    print("\n全链完成")
    return 0


if __name__ == "__main__":
    sys.exit(main())
