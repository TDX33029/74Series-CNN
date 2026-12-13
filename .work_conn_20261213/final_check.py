import subprocess,os,json,collections
WIN="d6dcf3fc-d17e-4d9d-9cff-22bdb86ea5ab"; PCB="d37f0e53933ec064"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
def run(args,timeout=900):
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    return p.returncode,p.stdout,p.stderr
rc,out,err=run(["easyeda","pcb","save","--doc",PCB,"--window",WIN])
print("save rc",rc,'"saved": true' in out,flush=True)
rc,out,err=run(["easyeda","doc","reload","--doc",PCB,"--window",WIN])
print("reload rc",rc,flush=True)
rc,out,err=run(["easyeda","pcb","track-list","--doc",PCB,"--window",WIN],timeout=300)
d=json.loads(out); r=d.get("result") or d
print("tracks count:",r.get("count"),"arcs:",r.get("arcCount"),flush=True)
rc,out,err=run(["easyeda","pcb","via-list","--doc",PCB,"--window",WIN],timeout=300)
try:
    d=json.loads(out); r=d.get("result") or d
    vias=r.get("vias") or (r if isinstance(r,list) else [])
    print("vias count:",r.get("count",len(vias)),flush=True)
except Exception as e: print("via-list parse err",e,out[:600])
rc,out,err=run(["easyeda","pcb","drc","--doc",PCB,"--window",WIN],timeout=900)
print("drc rc",rc,"len",len(out),flush=True)
d=json.loads(out); r=d.get("result") or d
json.dump(r,open(r".work_conn_20261213/plan/drc_final.json","w",encoding="utf-8"),ensure_ascii=False)
print("passed:",r.get("passed"),flush=True)
viol=r.get("violations") or []
for v in viol:
    print("VIOL:",v.get("name"),"count:",v.get("count"),flush=True)
    for sub in (v.get("list") or [])[:14]:
        nm=(sub.get("obj1") or {}).get("suffix","") if isinstance(sub.get("obj1"),dict) else ""
        nm2=(sub.get("obj2") or {}).get("suffix","") if isinstance(sub.get("obj2"),dict) else ""
        nd=sub.get("net","")
        print("   -",sub.get("errorObjType"),"net:",nd,nm,nm2,flush=True)
# netlist sanity: component count
rc,out,err=run(["easyeda","pcb","list","--doc",PCB,"--window",WIN,"--include-bbox"],timeout=300)
d=json.loads(out); comps=d["result"]["components"]
print("components:",len(comps),"connectors:",sum(1 for c in comps if c["designator"].startswith("J")),"caps:",sum(1 for c in comps if c["designator"].startswith("C")),flush=True)
order=sorted([c["designator"] for c in comps if c["designator"].startswith("J")],key=lambda k:-next(c["center"]["x"] for c in comps if c["designator"]==k))
print("order R->L:",order,flush=True)
