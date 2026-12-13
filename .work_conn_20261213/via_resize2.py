import subprocess,os,json,time,collections
WIN="b2f658ce-797f-49e6-af4a-6c450feee4b4"; PCB="d37f0e53933ec064"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
def run(args,timeout=300):
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    return p.returncode,p.stdout,p.stderr
rc,out,err=run(["easyeda","pcb","via-list","--fast","--doc",PCB,"--window",WIN])
d=json.loads(out); r=d.get("result") or d
vias=r.get("vias") or (r if isinstance(r,list) else [])
todo=[v for v in vias if v.get("diameter")!=14 or v.get("holeDiameter")!=12]
print("vias total",len(vias),"todo",len(todo),flush=True)
fails=[]
t0=time.time()
for i,v in enumerate(todo):
    vid=v.get("primitiveId") or v.get("id")
    rc,out,err=run(["easyeda","pcb","via-modify","--id",vid,"--hole","12","--diameter","14","--doc",PCB,"--window",WIN])
    if rc!=0 or '"ok": true' not in out:
        fails.append(vid); print("FAIL",vid,out[:300],flush=True)
    if (i+1)%50==0: print(f"{i+1}/{len(todo)} fails={len(fails)} t={time.time()-t0:.0f}s",flush=True)
print("DONE fails:",len(fails),flush=True)
json.dump({"fails":fails},open(r".work_conn_20261213/plan/viaresize_result.json","w",encoding="utf-8"))
run(["easyeda","pcb","save","--doc",PCB,"--window",WIN])
run(["easyeda","doc","reload","--doc",PCB,"--window",WIN])
rc,out,err=run(["easyeda","pcb","via-list","--fast","--doc",PCB,"--window",WIN])
d=json.loads(out); r=d.get("result") or d
v2=r.get("vias") or (r if isinstance(r,list) else [])
print("diameter hist:",dict(collections.Counter(str(v.get("diameter")) for v in v2)),flush=True)
print("hole hist:",dict(collections.Counter(str(v.get("holeDiameter")) for v in v2)),flush=True)
