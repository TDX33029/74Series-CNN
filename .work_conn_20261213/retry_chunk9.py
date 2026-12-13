import subprocess,os,json,time
WIN="b2f658ce-797f-49e6-af4a-6c450feee4b4"; PCB="d37f0e53933ec064"; PROJ="5218875c427a46369f7d4bcb0aa34f82"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
def run(args,timeout=1800):
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    return p.returncode,p.stdout,p.stderr
fn=r".work_conn_20261213/plan/chunk15_09.json"
for att in (1,2):
    t0=time.time()
    rc,out,err=run(["easyeda","pcb","plan-apply","--plan",fn,"--project-uuid",PROJ,"--layer-map","0=1,1=2,2=15,3=16,4=17,5=18","--passes","1","--doc",PCB,"--window",WIN],timeout=1800)
    okflag=('"ok": true' in out)
    print("attempt",att,"rc",rc,"ok",okflag,"t",round(time.time()-t0),flush=True)
    if rc==0 and okflag: break
    print(out[-1200:].replace("\n"," "),flush=True)
rc,out,err=run(["easyeda","pcb","save","--doc",PCB,"--window",WIN],timeout=300)
print("save",rc,'"saved": true' in out,flush=True)
