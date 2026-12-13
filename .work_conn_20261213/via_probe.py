import subprocess,os,json,time
WIN="b2f658ce-797f-49e6-af4a-6c450feee4b4"; PCB="d37f0e53933ec064"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
def run(args,timeout=300):
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    return p.returncode,p.stdout,p.stderr
rc,out,err=run(["easyeda","pcb","via-list","--fast","--doc",PCB,"--window",WIN])
d=json.loads(out); r=d.get("result") or d
vias=r.get("vias") or (r if isinstance(r,list) else [])
print("vias:",len(vias),flush=True)
print(json.dumps(vias[0],ensure_ascii=False)[:600],flush=True)
v0=vias[0]; vid=v0.get("id") or v0.get("primitiveId")
print("via id:",vid,flush=True)
t0=time.time()
rc,out,err=run(["easyeda","pcb","via-modify","--id",vid,"--hole","12","--diameter","14","--doc",PCB,"--window",WIN])
print("modify rc",rc,f"t={time.time()-t0:.1f}s",out[:800],flush=True)
