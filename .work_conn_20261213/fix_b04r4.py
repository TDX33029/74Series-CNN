import subprocess,os,json
WIN="b2f658ce-797f-49e6-af4a-6c450feee4b4"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
CAPLIB="0819f05c4eef4c71ace90d822a990e87"; CAPDEV="83f9d86cb8d64ab5a1119bf51bfd15af"
PAGE="a86cafedca736d06"  # B04R_CONV1-4
def run(args,timeout=120):
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    return p.returncode,p.stdout,p.stderr
for des in ["C204042","C20499"]:
    rc,out,err=run(["easyeda","sch","place","--lib",CAPLIB,"--uuid",CAPDEV,"--x","535","--y","395","--rotation","270","--designator",des,"--doc",PAGE,"--window",WIN])
    print(des,"rc",rc,out[:900].replace("\n"," ")[:900])
    if rc==0: break
