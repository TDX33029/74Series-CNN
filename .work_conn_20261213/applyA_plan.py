import subprocess,os,json,time
WIN="fac2d29c-4127-4828-a493-5b40fa09322f"; PCB="d37f0e53933ec064"; PROJ="5218875c427a46369f7d4bcb0aa34f82"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
def run(args,timeout=1800,tag=""):
    t0=time.time()
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    print(tag,"rc",p.returncode,f"t={time.time()-t0:.0f}s",flush=True)
    if p.returncode!=0:
        print(" OUTtail:",(p.stdout or "")[-800:].replace("\n"," "),flush=True)
        print(" ERR:",(p.stderr or "")[-300:].replace("\n"," "),flush=True)
    return p.returncode,p.stdout,p.stderr
plan=json.load(open(r".work_conn_20261213/plan/subA_v41_plan.json",encoding="utf-8"))
nets=[e for e in plan if not e["failed"]]
print("to apply nets:",len(nets),"segs:",sum(len(e['lines']) for e in nets),"vias:",sum(len(e['vias']) for e in nets),flush=True)
assert all(e.get("width")==6 for e in plan), "width!=6!"
CH=15; fails=[]
for ci in range(0,len(nets),CH):
    chunk=nets[ci:ci+CH]
    fn=rf".work_conn_20261213/plan/chunkA_{ci//CH:02d}.json"
    json.dump(chunk,open(fn,"w",encoding="utf-8"))
    t0=time.time()
    rc,out,err=run(["easyeda","pcb","plan-apply","--plan",fn,"--project-uuid",PROJ,"--layer-map","0=1,1=2,2=15,3=16,4=17,5=18","--passes","1","--doc",PCB,"--window",WIN],timeout=1800,tag=f"chunk{ci//CH}")
    ok = rc==0 and '"ok": true' in out
    print(f" chunk{ci//CH} nets={len(chunk)} ok={ok}",flush=True)
    if not ok:
        fails.append(ci//CH)
        # tail retry single-net chunks for this chunk
        print("  retry per-net...",flush=True)
        for e in chunk:
            fn1=rf".work_conn_20261213/plan/chunkA_{ci//CH:02d}_single.json"
            json.dump([e],open(fn1,"w",encoding="utf-8"))
            rc1,out1,err1=run(["easyeda","pcb","plan-apply","--plan",fn1,"--project-uuid",PROJ,"--layer-map","0=1,1=2,2=15,3=16,4=17,5=18","--passes","1","--doc",PCB,"--window",WIN],timeout=1800,tag="single-"+e["net"][:20])
            print("   single",e["net"],"ok=",rc1==0 and '"ok": true' in out1,flush=True)
            run(["easyeda","pcb","save","--doc",PCB,"--window",WIN],timeout=300,tag="save-single")
    run(["easyeda","pcb","save","--doc",PCB,"--window",WIN],timeout=300,tag=f"save{ci//CH}")
print("APPLY DONE fails:",fails,flush=True)
json.dump({"fails":fails},open(r".work_conn_20261213/plan/applyA_result.json","w",encoding="utf-8"))
# resize all vias to hole12 outer20
rc,out,err=run(["easyeda","pcb","via-list","--fast","--doc",PCB,"--window",WIN],timeout=300,tag="via-list")
i=out.find('{'); d,_=json.JSONDecoder().raw_decode(out[i:]); r=d.get("result") or d
vias=r.get("vias") or (r if isinstance(r,list) else [])
todo=[v for v in vias if v.get("diameter")!=20 or v.get("holeDiameter")!=12]
print("vias",len(vias),"todo",len(todo),flush=True)
vf=[]
for v in todo:
    vid=v.get("primitiveId") or v.get("id")
    rc,out,err=run(["easyeda","pcb","via-modify","--id",vid,"--hole","12","--diameter","20","--doc",PCB,"--window",WIN],timeout=300,tag="via-mod")
    if rc!=0 or '"ok": true' not in out: vf.append(vid)
print("VIA DONE fails:",len(vf),flush=True)
run(["easyeda","pcb","save","--doc",PCB,"--window",WIN],timeout=300,tag="save-final")
run(["easyeda","doc","reload","--doc",PCB,"--window",WIN],timeout=600,tag="reload-final")
print("APPLY-ALL-DONE",flush=True)
