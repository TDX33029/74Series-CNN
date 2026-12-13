import subprocess,os,json,time
WIN="b2f658ce-797f-49e6-af4a-6c450feee4b4"; PCB="d37f0e53933ec064"; PROJ="5218875c427a46369f7d4bcb0aa34f82"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
def run(args,timeout=1800):
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    return p.returncode,p.stdout,p.stderr
rc,out,err=run(["easyeda","pcb","rip-up","--doc",PCB,"--window",WIN],timeout=600)
print("rip-up rc",rc,out[:500].replace("\n"," "),flush=True)
rc,out,err=run(["easyeda","pcb","save","--doc",PCB,"--window",WIN],timeout=300)
print("save rc",rc,'"saved": true' in out,flush=True)
rc,out,err=run(["easyeda","doc","reload","--doc",PCB,"--window",WIN],timeout=300)
print("reload rc",rc,flush=True)
plan=json.load(open(r".work_conn_20261213/plan/plan_v15_sub.json",encoding="utf-8"))
nets=[e["net"] for e in plan]
CH=25; fails=[]
for ci in range(0,len(nets),CH):
    chunk=nets[ci:ci+CH]
    sub=[e for e in plan if e["net"] in chunk]
    fn=rf".work_conn_20261213/plan/chunk15_{ci//CH:02d}.json"
    json.dump(sub,open(fn,"w",encoding="utf-8"))
    t0=time.time()
    rc,out,err=run(["easyeda","pcb","plan-apply","--plan",fn,"--project-uuid",PROJ,"--layer-map","0=1,1=2,2=15,3=16,4=17,5=18","--passes","1","--doc",PCB,"--window",WIN],timeout=1800)
    ok = rc==0 and '"ok": true' in out
    print(f"chunk {ci//CH} nets={len(chunk)} rc={rc} ok={ok} t={time.time()-t0:.0f}s",flush=True)
    if not ok:
        fails.append(ci//CH); print(" FAIL:",out[-700:].replace("\n"," "),flush=True)
    rc2,out2,err2=run(["easyeda","pcb","save","--doc",PCB,"--window",WIN],timeout=300)
    print(" save",rc2,'"saved": true' in out2,flush=True)
print("APPLY DONE fails:",fails)
