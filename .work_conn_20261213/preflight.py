import subprocess,os,json,re
WIN="b2f658ce-797f-49e6-af4a-6c450feee4b4"; PCB="d37f0e53933ec064"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
def run(args,timeout=300):
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    return p.returncode,p.stdout,p.stderr
rc,out,err=run(["easyeda","pcb","layers","--doc",PCB,"--window",WIN])
print("layers rc",rc); print(out[:2200])
rc,out,err=run(["easyeda","pcb","drc-rules","--doc",PCB,"--window",WIN])
print("drc-rules rc",rc,"len",len(out))
# find clearance-related numbers
for kw in ("clearance","Clearance","spacing","Spacing"):
    idxs=[m.start() for m in re.finditer(kw,out)][:3]
    for i in idxs:
        print("---",kw,"---",out[max(0,i-160):i+300].replace("\n"," ")[:460])
