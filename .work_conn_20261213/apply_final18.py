import subprocess,os,json,time
WIN="b2f658ce-797f-49e6-af4a-6c450feee4b4"; PCB="d37f0e53933ec064"; PROJ="5218875c427a46369f7d4bcb0aa34f82"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
def run(args,timeout=1800,tag=""):
    t0=time.time()
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    print(tag,"rc",p.returncode,f"t={time.time()-t0:.0f}s",flush=True)
    if p.returncode!=0: print((p.stdout or "")[-600:],(p.stderr or "")[-300:],flush=True)
    return p.returncode,p.stdout,p.stderr
# 1) rip-up all old copper
rc,out,err=run(["easyeda","pcb","rip-up","--doc",PCB,"--window",WIN],timeout=600,tag="rip-up")
rc,out,err=run(["easyeda","pcb","save","--doc",PCB,"--window",WIN],timeout=300,tag="save-after-rip")
rc,out,err=run(["easyeda","doc","reload","--doc",PCB,"--window",WIN],timeout=600,tag="reload")
# 2) chunked plan-apply, 15 nets/chunk
plan=json.load(open(r".work_conn_20261213/plan/plan_final_v18.json",encoding="utf-8"))
nets=[e["net"] for e in plan if not e["failed"]]
CH=15; fails=[]
for ci in range(0,len(nets),CH):
    chunk=nets[ci:ci+CH]
    sub=[e for e in plan if e["net"] in chunk and not e["failed"]]
    fn=rf".work_conn_20261213/plan/chunk18_{ci//CH:02d}.json"
    json.dump(sub,open(fn,"w",encoding="utf-8"))
    rc,out,err=run(["easyeda","pcb","plan-apply","--plan",fn,"--project-uuid",PROJ,"--layer-map","0=1,1=2,2=15,3=16,4=17,5=18","--passes","1","--doc",PCB,"--window",WIN],timeout=1800,tag=f"chunk{ci//CH}")
    ok = rc==0 and '"ok": true' in out
    print("  ok:",ok,flush=True)
    if not ok:
        fails.append(ci//CH); print("  tail:",out[-500:].replace("\n"," "),flush=True)
    rc2,out2,err2=run(["easyeda","pcb","save","--doc",PCB,"--window",WIN],timeout=300,tag="save")
print("APPLY DONE fails:",fails,flush=True)
json.dump({"fails":fails},open(r".work_conn_20261213/plan/apply18_result.json","w",encoding="utf-8"))
