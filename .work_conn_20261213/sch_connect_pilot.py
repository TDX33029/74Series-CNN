import subprocess,os,json
WIN="b2f658ce-797f-49e6-af4a-6c450feee4b4"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
def run(args,timeout=120):
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    return p.returncode,p.stdout,p.stderr
PAGE="e0c6c739c7c67dda"
for pin,kind,net in [("C21001:1","net_label","+5V"),("C21001:2","gnd","GND"),("C21002:1","net_label","+VLED"),("C21002:2","gnd","GND")]:
    rc,out,err=run(["easyeda","sch","connect","--pin",pin,"--kind",kind,"--net",net,"--doc",PAGE,"--window",WIN])
    print(pin,net,"rc",rc,"ok:",'"ok": true' in out, out[:400].replace("\n"," ")[:400])
