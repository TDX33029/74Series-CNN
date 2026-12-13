import subprocess,os,json,time
WIN="b2f658ce-797f-49e6-af4a-6c450feee4b4"; PCB="d37f0e53933ec064"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
plan=json.load(open(r".work_conn_20261213/plan/cap_place.json",encoding="utf-8"))
live=json.load(open(r".work_conn_20261213/plan/pads_live3.json",encoding="utf-8"))
def run(args,timeout=180):
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    return p.returncode,p.stdout,p.stderr
ok=[]; fail=[]
for cap,v in sorted(plan.items()):
    pid=live[cap]["primitiveId"]
    # step1: flip to bottom layer
    rc,out,err=run(["easyeda","pcb","modify","--id",pid,"--patch",'{"layer":2}',"--doc",PCB,"--window",WIN])
    if rc!=0 or '"ok": true' not in out:
        print(cap,"flip FAIL rc",rc,out[:300]); fail.append(cap); continue
    # step2: center to target (rotation 0 bottom: bbox center == footprint center symmetric)
    rc,out,err=run(["easyeda","pcb","modify","--id",pid,"--center","--x",str(v["cx"]),"--y",str(v["cy"]),"--doc",PCB,"--window",WIN])
    if rc!=0 or '"ok": true' not in out:
        print(cap,"center FAIL rc",rc,out[:300]); fail.append(cap); continue
    ok.append(cap)
print(f"moved ok={len(ok)} fail={len(fail)} {fail}")
rc,out,err=run(["easyeda","pcb","save","--doc",PCB,"--window",WIN]); print("save",rc,'"saved": true' in out)
rc,out,err=run(["easyeda","doc","reload","--doc",PCB,"--window",WIN]); print("reload",rc)
rc,out,err=run(["easyeda","pcb","list","--doc",PCB,"--window",WIN,"--include-bbox","--include-pads"],timeout=300)
d=json.loads(out); comps=d["result"]["components"]
data={c["designator"]:{k:c.get(k) for k in ("layer","rotation","center","bbox","primitiveId","pads")} for c in comps}
json.dump(data,open(r".work_conn_20261213/plan/pads_live4.json","w",encoding="utf-8"),ensure_ascii=False)
bad=[]
for cap,v in plan.items():
    c=data.get(cap)
    if not c: bad.append((cap,"missing")); continue
    if c["layer"]!=2: bad.append((cap,"layer",c["layer"]))
    if abs(c["center"]["x"]-v["cx"])>2 or abs(c["center"]["y"]-v["cy"])>2: bad.append((cap,"ctr",c["center"],v["cx"],v["cy"]))
print("verify bad:",bad)
old=json.load(open(r".work_conn_20261213/plan/pads_live.json",encoding="utf-8"))
drift=[ds for ds in old if ds not in data or abs(data[ds]["center"]["x"]-old[ds]["center"]["x"])>1 or abs(data[ds]["center"]["y"]-old[ds]["center"]["y"])>1 or data[ds]["layer"]!=1]
print("connector drift:",drift)
