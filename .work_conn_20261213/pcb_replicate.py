import subprocess,os,json
WIN="b2f658ce-797f-49e6-af4a-6c450feee4b4"; PCB="d37f0e53933ec064"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
tgt=json.load(open(r".work_conn_20261213/plan/cap_template_targets.json",encoding="utf-8"))
live=json.load(open(r".work_conn_20261213/plan/pads_live6.json",encoding="utf-8"))
def run(args,timeout=180):
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    return p.returncode,p.stdout,p.stderr
ok=[]; fail=[]; skip=[]
for cap,v in sorted(tgt.items()):
    if cap in ("C1","C2"): skip.append(cap); continue
    pid=live[cap]["primitiveId"]; cur=live[cap]
    if cur["rotation"]!=v["rot"]:
        rc,out,err=run(["easyeda","pcb","modify","--id",pid,"--patch",json.dumps({"rotation":v["rot"]}),"--doc",PCB,"--window",WIN])
        if rc!=0 or '"ok": true' not in out:
            print(cap,"rotate FAIL rc",rc,out[:250]); fail.append(cap); continue
    rc,out,err=run(["easyeda","pcb","modify","--id",pid,"--center","--x",str(v["cx"]),"--y",str(v["cy"]),"--doc",PCB,"--window",WIN])
    if rc!=0 or '"ok": true' not in out:
        print(cap,"center FAIL rc",rc,out[:250]); fail.append(cap); continue
    ok.append(cap)
print(f"replicated ok={len(ok)} fail={fail} skipped(user template)={skip}")
rc,out,err=run(["easyeda","pcb","save","--doc",PCB,"--window",WIN]); print("save",rc,'"saved": true' in out)
rc,out,err=run(["easyeda","doc","reload","--doc",PCB,"--window",WIN]); print("reload",rc)
rc,out,err=run(["easyeda","pcb","list","--doc",PCB,"--window",WIN,"--include-bbox","--include-pads"],timeout=300)
d=json.loads(out); comps=d["result"]["components"]
data={c["designator"]:{k:c.get(k) for k in ("layer","rotation","center","bbox","primitiveId","pads")} for c in comps}
json.dump(data,open(r".work_conn_20261213/plan/pads_final_layout.json","w",encoding="utf-8"),ensure_ascii=False)
bad=[]
for cap,v in tgt.items():
    c=data.get(cap)
    if not c or c["layer"]!=2 or abs(c["center"]["x"]-v["cx"])>2 or abs(c["center"]["y"]-v["cy"])>2 or c["rotation"]!=v["rot"]:
        bad.append((cap, c["center"] if c else None, c["rotation"] if c else None, v))
print("verify bad:",bad)
old=json.load(open(r".work_conn_20261213/plan/pads_live.json",encoding="utf-8"))
drift=[ds for ds in old if ds not in data or abs(data[ds]["center"]["x"]-old[ds]["center"]["x"])>1 or abs(data[ds]["center"]["y"]-old[ds]["center"]["y"])>1 or data[ds]["layer"]!=1]
print("connector drift:",drift)
