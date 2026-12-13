import subprocess,os,json
WIN="b2f658ce-797f-49e6-af4a-6c450feee4b4"; PCB="d37f0e53933ec064"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
nl=json.load(open(r".work_conn_20261213/plan/new_layout.json",encoding="utf-8"))
newctr=nl["newctr"]; newtg=nl["newtg"]
live=json.load(open(r".work_conn_20261213/plan/pads_final_layout.json",encoding="utf-8"))
def run(args,timeout=180):
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    return p.returncode,p.stdout,p.stderr
# 1) move connectors (x only, y unchanged) via --center with both X+Y
fails=[]
for conn,nx in newctr.items():
    pid=live[conn]["primitiveId"]; cy=live[conn]["center"]["y"]
    rc,out,err=run(["easyeda","pcb","modify","--id",pid,"--center","--x",str(nx),"--y",str(cy),"--doc",PCB,"--window",WIN])
    ok = rc==0 and '"ok": true' in out
    print(conn,"->",round(nx,1),"ok:",ok)
    if not ok: fails.append(conn)
print("connector fails:",fails)
rc,out,err=run(["easyeda","pcb","save","--doc",PCB,"--window",WIN]); print("save",rc,'"saved": true' in out)
rc,out,err=run(["easyeda","doc","reload","--doc",PCB,"--window",WIN]); print("reload",rc)
# 2) move caps to new targets (rotate first if needed, then center)
cfail=[]
for cap,v in sorted(newtg.items()):
    pid=live[cap]["primitiveId"]
    if live[cap]["rotation"]!=v["rot"]:
        rc,out,err=run(["easyeda","pcb","modify","--id",pid,"--patch",json.dumps({"rotation":v["rot"]}),"--doc",PCB,"--window",WIN])
        if rc!=0 or '"ok": true' not in out: cfail.append((cap,"rot")); continue
    rc,out,err=run(["easyeda","pcb","modify","--id",pid,"--center","--x",str(v["cx"]),"--y",str(v["cy"]),"--doc",PCB,"--window",WIN])
    if rc!=0 or '"ok": true' not in out: cfail.append((cap,"ctr"))
print("cap fails:",cfail)
rc,out,err=run(["easyeda","pcb","save","--doc",PCB,"--window",WIN]); print("save2",rc,'"saved": true' in out)
rc,out,err=run(["easyeda","doc","reload","--doc",PCB,"--window",WIN]); print("reload2",rc)
rc,out,err=run(["easyeda","pcb","list","--doc",PCB,"--window",WIN,"--include-bbox","--include-pads"],timeout=300)
d=json.loads(out); comps=d["result"]["components"]
data={c["designator"]:{k:c.get(k) for k in ("layer","rotation","center","bbox","primitiveId","pads")} for c in comps}
json.dump(data,open(r".work_conn_20261213/plan/pads_new_layout.json","w",encoding="utf-8"),ensure_ascii=False)
bad=[]
for conn,nx in newctr.items():
    c=data.get(conn)
    if not c or c["layer"]!=1 or abs(c["center"]["x"]-nx)>1 or abs(c["center"]["y"]-live[conn]["center"]["y"])>1: bad.append(conn)
print("connector verify bad:",bad)
cbad=[]
for cap,v in newtg.items():
    c=data.get(cap)
    if not c or c["layer"]!=2 or abs(c["center"]["x"]-v["cx"])>2 or abs(c["center"]["y"]-v["cy"])>2 or c["rotation"]!=v["rot"]: cbad.append(cap)
print("cap verify bad:",cbad)
order=sorted([k for k in data if k.startswith('J')],key=lambda k:-data[k]['center']['x'])
print("live order right->left:",order)
print("expected:",nl["new_seq"])
