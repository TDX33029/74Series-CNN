"""Probe native board/pcb/schematic delete APIs."""
from __future__ import annotations

import json
import subprocess
import sys

WIN = sys.argv[1]
code = """const o={};
for(const [ns,fn] of [['dmt_Board','deleteBoard'],['dmt_Pcb','deletePcb'],['dmt_Schematic','deleteSchematic'],['dmt_Board','getBoardList']]){
  try{o[ns+'.'+fn]=typeof eda[ns][fn];}catch(e){o[ns+'.'+fn]='ERR:'+String(e);}
}
return JSON.stringify(o);"""
r = subprocess.run(["easyeda", "debug", "exec", "--window", WIN,
                    "--project", "74CNN-BRD", "--timeout", "30", "--code", code],
                   capture_output=True, timeout=60)
s = r.stdout.decode("utf-8", errors="replace")
print(s[:1500])
