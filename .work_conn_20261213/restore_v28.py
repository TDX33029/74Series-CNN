import subprocess,os,json,time
WIN="95a8f2e1-84f4-4ab0-88b4-bf1021fe877a"; PCB="d37f0e53933ec064"; PROJ="5218875c427a46369f7d4bcb0aa34f82"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
def run(args,timeout=1800,tag=""):
    t0=time.time()
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    print(tag,"rc",p.returncode,f"t={time.time()-t0:.0f}s",flush=True)
    if p.returncode!=0: print((p.stdout or "")[-400:],(p.stderr or "")[-200:],flush=True)
    return p.returncode,p.stdout,p.stderr
run(["easyeda","doc","reload","--doc",PCB,"--window",WIN],timeout=600,tag="reload")
plan=json.load(open(r".work_conn_20261213/plan/plan_final_v28.json",encoding="utf-8"))
nets=[e["net"] for e in plan if not e["failed"]]
CH=15; fails=[]
for ci in range(0,len(nets),CH):
    chunk=nets[ci:ci+CH]
    sub=[e for e in plan if e["net"] in chunk and not e["failed"]]
    fn=rf".work_conn_20261213/plan/chunkr_{ci//CH:02d}.json"
    json.dump(sub,open(fn,"w",encoding="utf-8"))
    rc,out,err=run(["easyeda","pcb","plan-apply","--plan",fn,"--project-uuid",PROJ,"--layer-map","0=1,1=2,2=15,3=16,4=17,5=18","--passes","1","--doc",PCB,"--window",WIN],timeout=1800,tag=f"chunk{ci//CH}")
    ok = rc==0 and '"ok": true' in out
    print("  ok:",ok,flush=True)
    if not ok: fails.append(ci//CH)
    run(["easyeda","pcb","save","--doc",PCB,"--window",WIN],timeout=300,tag="save")
print("RESTORE DONE fails:",fails,flush=True)
rc,out,err=run(["easyeda","pcb","via-list","--fast","--doc",PCB,"--window",WIN],timeout=300,tag="via-list")
import json as j
i=out.find('{'); d,_=j.JSONDecoder().raw_decode(out[i:]); r=d.get("result") or d
vias=r.get("vias") or (r if isinstance(r,list) else [])
todo=[v for v in vias if v.get("diameter")!=20 or v.get("holeDiameter")!=12]
print("vias",len(vias),"todo",len(todo),flush=True)
vf=[]
for v in todo:
    vid=v.get("primitiveId") or v.get("id")
    rc,out,err=run(["easyeda","pcb","via-modify","--id",vid,"--hole","12","--diameter","20","--doc",PCB,"--window",WIN],timeout=300,tag="via-mod")
    if rc!=0 or '"ok": true' not in out: vf.append(vid)
print("VIA DONE fails:",len(vf),flush=True)
run(["easyeda","pcb","save","--doc",PCB,"--window",WIN],timeout=300,tag="save2")
run(["easyeda","doc","reload","--doc",PCB,"--window",WIN],timeout=600,tag="reload2")
print("RESTORE-ALL-DONE",flush=True)
