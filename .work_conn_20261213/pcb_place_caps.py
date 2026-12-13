import subprocess,os,json
WIN="b2f658ce-797f-49e6-af4a-6c450feee4b4"
PCB="d37f0e53933ec064"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
def run(args,timeout=300):
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    return p.returncode,p.stdout,p.stderr
rc,out,err=run(["easyeda","pcb","save","--doc",PCB,"--window",WIN])
print("save rc",rc,'"saved": true' in out)
rc,out,err=run(["easyeda","doc","reload","--doc",PCB,"--window",WIN])
print("reload rc",rc)
rc,out,err=run(["easyeda","pcb","list","--doc",PCB,"--window",WIN,"--include-bbox","--include-pads"],timeout=300)
d=json.loads(out); comps=d["result"]["components"]
data={c["designator"]:{k:c.get(k) for k in ("layer","rotation","center","bbox","primitiveId","pads")} for c in comps}
json.dump(data,open(r".work_conn_20261213/plan/pads_live2.json","w",encoding="utf-8"),ensure_ascii=False)
print("ncomp",len(comps))
NEW=[c for c in comps if c["designator"].startswith("C2")]
print("new caps:",len(NEW))
for c in NEW[:6]:
    print(c["designator"],"L"+str(c["layer"]),"rot"+str(c["rotation"]),"ctr",c["center"],"bbox",c["bbox"])
# connector alignment check vs before
old=json.load(open(r".work_conn_20261213/plan/pads_live.json",encoding="utf-8"))
bad=[]
for ds,info in old.items():
    nc=data.get(ds)
    if not nc: bad.append((ds,"missing")); continue
    if abs(nc["center"]["x"]-info["center"]["x"])>1 or abs(nc["center"]["y"]-info["center"]["y"])>1 or nc["rotation"]!=info["rotation"] or nc["layer"]!=info["layer"]:
        bad.append((ds,"moved",info["center"],nc["center"],info["rotation"],nc["rotation"]))
print("connector drift:",bad)
