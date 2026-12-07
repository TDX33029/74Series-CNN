# -*- coding: utf-8 -*-
"""Prove that the 12 group DUTs and the joint DUT come from ONE netlist.

The strongest available evidence that "the same strict netlist was used
everywhere" is set equality of the instantiated components:

    set(instances of joint DUT) == union(set(instances of the 12 group DUTs))

If either side has an extra instance, the two models were built from
different data and neither result can be trusted.

Note: the instance regex must allow a parameter override containing
parentheses, e.g. ``#(.INIT("init/x.hex"))``.  A naive ``[^)]*`` stops at the
first ``)`` inside the string and silently loses every memory instance --
which once produced a bogus "52 instances missing from the joint DUT".
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SIM5 = os.path.dirname(HERE)
ROOT = os.path.dirname(SIM5)

GROUP_DUTS = os.path.join(SIM5, "rtl")
JOINT = os.path.join(ROOT, "Simulation4", "rtl_eda", "cnn74_top_eda.v")
GROUPS = ["b01", "b02", "b03", "b04", "b05", "b06",
          "b07", "b08", "b09", "b10", "b11", "b12"]

# allows  m_mod #(.INIT("...")) NAME (   as well as  m_mod NAME (
INST = re.compile(r"^\s*m_\w+\s+(?:#\(.*?\)\s+)?(\w+)\s*\(", re.M)


def main():
    if not os.path.exists(JOINT):
        print("joint DUT missing:", JOINT)
        return 1
    joint = set(INST.findall(open(JOINT, encoding="utf-8", errors="replace").read()))

    union, per = set(), {}
    for g in GROUPS:
        p = os.path.join(GROUP_DUTS, "%s_dut.v" % g)
        if not os.path.exists(p):
            print("group DUT missing:", p)
            return 1
        ins = set(INST.findall(open(p, encoding="utf-8", errors="replace").read()))
        per[g] = len(ins)
        union |= ins

    print("joint DUT instances : %d" % len(joint))
    print("12 groups (sum)     : %d" % sum(per.values()))
    print("12 groups (union)   : %d" % len(union))
    print()
    print("per-group: " + "  ".join("%s=%d" % (g, per[g]) for g in GROUPS))
    print()

    only_joint = joint - union
    only_group = union - joint
    print("in joint but not in any group : %d" % len(only_joint))
    for x in sorted(only_joint)[:10]:
        print("   ", x)
    print("in groups but not in joint    : %d" % len(only_group))
    for x in sorted(only_group)[:10]:
        print("   ", x)

    ok = (not only_joint) and (not only_group)
    print()
    if ok:
        print("RESULT: PASS -- group and joint models instantiate the SAME "
              "%d components (single netlist source)" % len(joint))
        return 0
    print("RESULT: FAIL -- the two model sets differ; they were built from "
          "different data")
    return 1


if __name__ == "__main__":
    sys.exit(main())
