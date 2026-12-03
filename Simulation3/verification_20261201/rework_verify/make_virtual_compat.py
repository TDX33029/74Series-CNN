# -*- coding: utf-8 -*-
"""Step 6b: produce the *virtual post-rework* 70-board compat model.

Input : Simulation3/current_full_compat_patch2.json  (do NOT hand-edit it)
Output: Simulation3/verification_20261201/rework_verify/
        current_full_compat_patch2_VIRTUAL_REWORK.json

Edits are net-name only (connector moves keep every pin's net):
  B10A-1.J4.50/51  SPARE_50/51 -> RESULT_IN2/RESULT_IN3
  B10A-2.J2.50/51  SPARE_50/51 -> RESULT_IN2/RESULT_IN3
  B10A-2.J3.50..58 SPARE_n     -> nine nets
  B10A-3.J1.50..58 SPARE_n     -> nine nets
Everything else is carried through untouched.
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SIM3 = os.path.dirname(os.path.dirname(HERE))
SRC = os.path.join(SIM3, "current_full_compat_patch2.json")
DST = os.path.join(HERE, "current_full_compat_patch2_VIRTUAL_REWORK.json")

NINE = [(50, "RESET_N"), (51, "ARGMAX_DONE"), (52, "ARGMAX_BUSY_N"),
        (53, "SCORE_RD"), (54, "SCORE_ADDR3"), (55, "SCORE_ADDR4"),
        (56, "SCORE_ADDR5"), (57, "RESULT_IN2"), (58, "RESULT_IN3")]

EDITS = []
for p, net in NINE:
    EDITS.append(("B10A-2_ARGMAX", "J3", p, net))
    EDITS.append(("B10A-3_ARGMAX", "J1", p, net))
EDITS += [("B10A-1_ARGMAX", "J4", 50, "RESULT_IN2"),
          ("B10A-1_ARGMAX", "J4", 51, "RESULT_IN3"),
          ("B10A-2_ARGMAX", "J2", 50, "RESULT_IN2"),
          ("B10A-2_ARGMAX", "J2", 51, "RESULT_IN3")]


def key(board, ref, pin):
    return "%s|%s__%s.%s" % (board, board.replace("-", "_"), ref, pin)


def main():
    m = json.load(open(SRC, encoding="utf-8"))
    pins = dict(m["pins"])
    log = []
    for board, ref, pin, net in EDITS:
        k = key(board, ref, pin)
        if k not in pins:
            raise SystemExit("missing pin key: %s" % k)
        old = pins[k]
        pins[k] = "G::" + net
        log.append({"board": board, "ref": ref, "pin": pin,
                    "old": old, "new": pins[k]})

    # rebuild nets from pins so SPARE groups shrink correctly
    nets = {}
    for k, v in pins.items():
        nets.setdefault(v, set()).add(k)
    m["pins"] = {k: pins[k] for k in sorted(pins)}
    m["nets"] = {k: sorted(v) for k, v in sorted(nets.items())}
    m["meta"] = dict(m.get("meta", {}))
    m["meta"]["virtual_rework"] = {
        "source": "current_full_compat_patch2.json",
        "edits": len(log),
        "note": "connector moves are net-name preserving; only B10A nine-net "
                "jumpers and J4/J2 tail pins are edited",
    }
    with open(DST, "w", encoding="utf-8", newline="\n") as f:
        json.dump(m, f, ensure_ascii=False, indent=1)

    print("edits %d  comps %d  nets %d  pins %d"
          % (len(log), len(m["comps"]), len(m["nets"]), len(m["pins"])))
    for x in log:
        print("   %-16s %-2s.%-2d %-12s -> %s"
              % (x["board"], x["ref"], x["pin"], x["old"], x["new"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
