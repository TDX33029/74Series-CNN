import subprocess,os,json
WIN="b2f658ce-797f-49e6-af4a-6c450feee4b4"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
PAGE="0929d67f8e9eb887"
def run(args,timeout=180):
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    return p.returncode,p.stdout,p.stderr
rc,out,err=run(["easyeda","sch","list","--doc",PAGE,"--window",WIN])
d=json.loads(out)
targets={}
for c in d["result"]["components"]:
    if c.get("designator") in ("C1","C2","C200011","C200012"):
        targets[c["designator"]]=c["primitiveId"]
print(targets)
victims=[targets["C200011"],targets["C200012"]]
print("deleting:",victims)
rc,out,err=run(["easyeda","sch","prim-delete","--ids",",".join(victims),"--doc",PAGE,"--window",WIN])
print("prim-delete rc",rc,out[:1200])
# verify
rc,out,err=run(["easyeda","sch","connectivity","--doc",PAGE,"--window",WIN])
d=json.loads(out); netname={n["id"]:n["name"] for n in d.get("nets",[])}
for c in d.get("components",[]):
    if c.get("ref","").startswith("C"):
        print(c["ref"],{cc["pinNumber"]:netname.get(cc["netId"]) for cc in d.get("connections",[]) if cc.get("componentId")==c["id"]})
