import subprocess,os,json
WIN="b2f658ce-797f-49e6-af4a-6c450feee4b4"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
PAGE="a86cafedca736d06"
def run(args,timeout=120):
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    return p.returncode,p.stdout,p.stderr
for pin,kind,net in [("C204042:1","net_label","+VLED"),("C204042:2","gnd","GND")]:
    rc,out,err=run(["easyeda","sch","connect","--pin",pin,"--kind",kind,"--net",net,"--doc",PAGE,"--window",WIN])
    print(pin,net,"rc",rc,"ok:",'"ok": true' in out)
rc,out,err=run(["easyeda","sch","connectivity","--doc",PAGE,"--window",WIN],timeout=180)
d=json.loads(out); netname={n["id"]:n["name"] for n in d.get("nets",[])}
for c in d.get("components",[]):
    if c.get("ref","").startswith("C2"):
        print(c["ref"],{cc["pinNumber"]:netname.get(cc["netId"]) for cc in d.get("connections",[]) if cc.get("componentId")==c["id"]})
