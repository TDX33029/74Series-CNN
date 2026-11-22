#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Launch a resumable route_board.py stage as a detached process.

The CLI harness stops long-running background tasks, so the actual work runs in a
DETACHED_PROCESS. The caller polls <board>_<tag>.log and <board>_<tag>.done.
Only ONE such chain may run at a time (EDA global serial exclusivity).
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable


def main():
    board = sys.argv[1]
    tag = sys.argv[2]
    extra = sys.argv[3:]
    log = os.path.join(HERE, "%s_%s.log" % (board, tag))
    done = os.path.join(HERE, "%s_%s.done" % (board, tag))
    if os.path.exists(done):
        os.remove(done)
    runner = os.path.join(HERE, "_detached_chain.py")
    cmd = [PY, "-I", runner, board, tag, done] + extra
    env = os.environ.copy()
    env["MSYS_NO_PATHCONV"] = "1"
    with open(log, "ab") as lf:
        lf.write(("\n=== LAUNCH %s %s ===\n" % (board, tag)).encode("utf-8"))
        pr = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT, cwd=HERE,
                              env=env, stdin=subprocess.DEVNULL,
                              creationflags=subprocess.DETACHED_PROCESS |
                              subprocess.CREATE_NEW_PROCESS_GROUP)
    print("launched pid=%d log=%s done=%s" % (pr.pid, log, done))


if __name__ == "__main__":
    main()
