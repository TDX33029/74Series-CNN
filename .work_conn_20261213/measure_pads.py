import subprocess,os,json
WIN="b2f658ce-797f-49e6-af4a-6c450feee4b4"
PCB="d37f0e53933ec064"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
def run(args,timeout=300):
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    return p.returncode,p.stdout,p.stderr
rc,out,err=run(["easyeda","pcb","list","--doc",PCB,"--window",WIN,"--include-bbox","--include-pads"])
print("rc",rc)
if rc!=0:
    print(out[:1500]); print(err[:1500]); raise SystemExit(1)
d=json.loads(out)
comps=d["result"]["components"]
data={}
for c in comps:
    ds=c["designator"]; pads=c.get("pads") or []
    data[ds]={"layer":c.get("layer"),"rotation":c.get("rotation"),"center":c.get("center"),"bbox":c.get("bbox"),"primitiveId":c.get("primitiveId"),"pads":pads}
    print(ds,"L"+str(c.get("layer")),"rot"+str(c.get("rotation")),"ctr("+str(round(c["center"]["x"],1))+","+str(round(c["center"]["y"],1))+")","npads",len(pads))
json.dump(data,open(r".work_conn_20261213/plan/pads_live.json","w",encoding="utf-8"),ensure_ascii=False)
print("saved pads_live.json, comps:",len(data))
# show power pads for J20001
j=data["J20001"]["pads"]
print("J20001 pad sample keys:", list(j[0].keys()) if j else "none")
for p in j[:3]: print(json.dumps(p,ensure_ascii=False)[:500])
