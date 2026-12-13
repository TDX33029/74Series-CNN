import subprocess,os,json,time
WIN="b2f658ce-797f-49e6-af4a-6c450feee4b4"; PCB="d37f0e53933ec064"; PROJ="5218875c427a46369f7d4bcb0aa34f82"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
def run(args,timeout=1800,tag=""):
    t0=time.time()
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    print(tag,"rc",p.returncode,f"t={time.time()-t0:.0f}s",flush=True)
    if p.returncode!=0: print((p.stdout or "")[-500:],(p.stderr or "")[-300:],flush=True)
    return p.returncode,p.stdout,p.stderr
run(["easyeda","pcb","rip-up","--doc",PCB,"--window",WIN],timeout=600,tag="rip-up")
run(["easyeda","pcb","save","--doc",PCB,"--window",WIN],timeout=300,tag="save-rip")
run(["easyeda","doc","reload","--doc",PCB,"--window",WIN],timeout=600,tag="reload")
plan=json.load(open(r".work_conn_20261213/plan/plan_final_v21.json",encoding="utf-8"))
nets=[e["net"] for e in plan if not e["failed"]]
CH=15; fails=[]
for ci in range(0,len(nets),CH):
    chunk=nets[ci:ci+CH]
    sub=[e for e in plan if e["net"] in chunk and not e["failed"]]
    fn=rf".work_conn_20261213/plan/chunk21_{ci//CH:02d}.json"
    json.dump(sub,open(fn,"w",encoding="utf-8"))
    rc,out,err=run(["easyeda","pcb","plan-apply","--plan",fn,"--project-uuid",PROJ,"--layer-map","0=1,1=2,2=15,3=16,4=17,5=18","--passes","1","--doc",PCB,"--window",WIN],timeout=1800,tag=f"chunk{ci//CH}")
    ok = rc==0 and '"ok": true' in out
    print("  ok:",ok,flush=True)
    if not ok: fails.append(ci//CH)
    run(["easyeda","pcb","save","--doc",PCB,"--window",WIN],timeout=300,tag="save")
print("APPLY DONE fails:",fails,flush=True)
json.dump({"fails":fails},open(r".work_conn_20261213/plan/apply21_result.json","w",encoding="utf-8"))
# via resize to legal minimum outer 20 / hole 12
rc,out,err=run(["easyeda","pcb","via-list","--fast","--doc",PCB,"--window",WIN],timeout=300,tag="via-list")
d=json.loads(out); r=d.get("result") or d
vias=r.get("vias") or (r if isinstance(r,list) else [])
todo=[v for v in vias if v.get("diameter")!=20 or v.get("holeDiameter")!=12]
print("vias total",len(vias),"todo",len(todo),flush=True)
vfails=[]; t0=time.time()
for i,v in enumerate(todo):
    vid=v.get("primitiveId") or v.get("id")
    rc,out,err=run(["easyeda","pcb","via-modify","--id",vid,"--hole","12","--diameter","20","--doc",PCB,"--window",WIN],timeout=300,tag="via-mod")
    if rc!=0 or '"ok": true' not in out: vfails.append(vid)
    if (i+1)%50==0: print(f"via {i+1}/{len(todo)} fails={len(vfails)} t={time.time()-t0:.0f}s",flush=True)
print("VIA DONE fails:",len(vfails),flush=True)
json.dump({"fails":vfails},open(r".work_conn_20261213/plan/via21_result.json","w",encoding="utf-8"))
run(["easyeda","pcb","save","--doc",PCB,"--window",WIN],timeout=300,tag="save2")
run(["easyeda","doc","reload","--doc",PCB,"--window",WIN],timeout=600,tag="reload2")
