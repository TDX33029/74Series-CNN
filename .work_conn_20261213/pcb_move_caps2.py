import subprocess,os,json
WIN="b2f658ce-797f-49e6-af4a-6c450feee4b4"; PCB="d37f0e53933ec064"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
plan=json.load(open(r".work_conn_20261213/plan/cap_place_new.json",encoding="utf-8"))
live=json.load(open(r".work_conn_20261213/plan/pads_live4.json",encoding="utf-8"))
def run(args,timeout=180):
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    return p.returncode,p.stdout,p.stderr
ok=[]; fail=[]
for cap,v in sorted(plan.items()):
    pid=live[cap]["primitiveId"]
    rc,out,err=run(["easyeda","pcb","modify","--id",pid,"--center","--x",str(v["cx"]),"--y",str(v["cy"]),"--doc",PCB,"--window",WIN])
    if rc!=0 or '"ok": true' not in out:
        print(cap,"FAIL rc",rc,out[:300]); fail.append(cap)
    else: ok.append(cap)
print(f"moved ok={len(ok)} fail={fail}")
rc,out,err=run(["easyeda","pcb","save","--doc",PCB,"--window",WIN]); print("save",rc,'"saved": true' in out)
rc,out,err=run(["easyeda","doc","reload","--doc",PCB,"--window",WIN]); print("reload",rc)
rc,out,err=run(["easyeda","pcb","list","--doc",PCB,"--window",WIN,"--include-bbox","--include-pads"],timeout=300)
d=json.loads(out); comps=d["result"]["components"]
data={c["designator"]:{k:c.get(k) for k in ("layer","rotation","center","bbox","primitiveId","pads")} for c in comps}
json.dump(data,open(r".work_conn_20261213/plan/pads_live5.json","w",encoding="utf-8"),ensure_ascii=False)
bad=[]
for cap,v in plan.items():
    c=data.get(cap)
    if not c or c["layer"]!=2 or abs(c["center"]["x"]-v["cx"])>2 or abs(c["center"]["y"]-v["cy"])>2: bad.append((cap,c["center"] if c else None,c["layer"] if c else None))
print("verify bad:",bad)
old=json.load(open(r".work_conn_20261213/plan/pads_live.json",encoding="utf-8"))
drift=[ds for ds in old if ds not in data or abs(data[ds]["center"]["x"]-old[ds]["center"]["x"])>1 or abs(data[ds]["center"]["y"]-old[ds]["center"]["y"])>1]
print("connector drift:",drift)
# distance report: cap plus pad (observed) to conn src pad
for cap in ("C1","C202011","C211031"):
    c=data[cap]; v=plan[cap]
    plus=[p for p in c["pads"] if p["padNumber"]=="1"][0]
    print(cap,"plus xy",[round(plus["x"],1),round(plus["y"],1)],"src",v["src"])
