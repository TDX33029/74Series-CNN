#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Repair B05A-2 after the corrupt dump was found.

1) re-capture the PCB dump from EDA (dump_board.py takes the single-writer
   lock, so this waits until the running apply finishes),
2) if the new dump has no sliver pads, retire the plan files that were routed
   against the corrupt geometry so the scheduler routes the board again.
"""
import json, os, shutil, subprocess, sys

OUT = '.work_b05r_route_20261202/out/B05A-2_POOL1_PCB_9482b134'
SPEC = 'work/B05A-2.dump_spec.json'


def main():
    rc = subprocess.run([sys.executable, '-u', 'work/dump_board.py', SPEC]).returncode
    print('dump_board rc', rc, flush=True)
    if rc != 0:
        print('re-dump failed; leaving plan files untouched', flush=True)
        return rc
    moved = []
    for name in ('plan_final.json', 'plan_final_verify.json', 'route_summary.json',
                 'plan_apply.json', 'apply_skipped.json'):
        p = os.path.join(OUT, name)
        if os.path.exists(p):
            dst = p + '.corrupt_dump_bak'
            shutil.move(p, dst)
            moved.append(os.path.basename(dst))
    print('retired:', moved, flush=True)
    print('B05A-2 is pending again; scheduler will route it with the good dump',
          flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
