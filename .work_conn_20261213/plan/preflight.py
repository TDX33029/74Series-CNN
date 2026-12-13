import subprocess,os,json
WIN="b2f658ce-797f-49e6-af4a-6c450feee4b4"; PCB="d37f0e53933ec064"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
def run(args,timeout=300):
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    return p.returncode,p.stdout,p.stderr
rc,out,err=run(["easyeda","pcb","layers","--doc",PCB,"--window",WIN])
print("layers rc",rc); print(out[:1800])
rc,out,err=run(["easyeda","pcb","drc-rules","--doc",PCB,"--window",WIN])
import re
txt=out
for kw in ("clearance","Clearance","trkWidth","trackWidth","0.254"):
    for m in re.finditer(kw,txt):
        print(kw, txt[max(0,m.start()-120):m.start()+240].replace("\n"," ")[:360]); break
