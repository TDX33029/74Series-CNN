import subprocess,os,json
WIN="b2f658ce-797f-49e6-af4a-6c450feee4b4"; PCB="d37f0e53933ec064"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
def run(args,timeout=300):
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    return p.returncode,p.stdout,p.stderr
rc,out,err=run(["easyeda","pcb","track-list","--doc",PCB,"--window",WIN])
d=json.loads(out); r=d.get("result") or d
tracks=r.get("tracks") or r.get("lines") or (r if isinstance(r,list) else [])
print("track-list type:",type(r).__name__,"keys:",list(r.keys())[:8] if isinstance(r,dict) else len(r))
print(json.dumps(r,ensure_ascii=False)[:1200])
