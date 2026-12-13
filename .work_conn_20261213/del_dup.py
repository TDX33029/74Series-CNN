import subprocess,os,json
WIN="b2f658ce-797f-49e6-af4a-6c450feee4b4"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
PAGE="0929d67f8e9eb887"  # B01_SUPERVISOR
def run(args,timeout=180):
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    return p.returncode,p.stdout,p.stderr
# 1) find C200011/C200012 primitive ids
rc,out,err=run(["easyeda","sch","connectivity","--doc",PAGE,"--window",WIN])
d=json.loads(out)
ids={c["ref"]:c["id"] for c in d.get("components",[])}
print({k:ids.get(k) for k in ("C1","C2","C200011","C200012","J20001")})
# connectivity component id is 'cmp-C200011' style? prim-delete needs primitiveId: use sch list instead
rc,out,err=run(["easyeda","sch","list","--doc",PAGE,"--window",WIN])
print("list rc",rc,out[:1200])
