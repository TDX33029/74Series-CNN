#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Inner worker for launch_detached.py: runs route_board.py stage then writes done marker."""
import os
import subprocess
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable
board, tag, done = sys.argv[1:4]
extra = sys.argv[4:]
env = os.environ.copy()
env["MSYS_NO_PATHCONV"] = "1"
rc = 1
try:
    cmd = [PY, "-I", os.path.join(HERE, "route_board.py"), "resume_all",
           "--board", board] + extra
    print("RUN:", " ".join(cmd), flush=True)
    rc = subprocess.call(cmd, cwd=HERE, env=env)
except Exception:
    traceback.print_exc()
    rc = 99
with open(done, "w", encoding="utf-8") as f:
    f.write(str(rc))
print("CHAIN_DONE rc=%s" % rc, flush=True)
