import subprocess,os,json
WIN="b2f658ce-797f-49e6-af4a-6c450feee4b4"
PCB="d37f0e53933ec064"; SCH="34935b5642fc0c34"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
def run(args,timeout=300):
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    return p.returncode,p.stdout,p.stderr
rc,out,err=run(["easyeda","pcb","import-changes","--schematic",SCH,"--doc",PCB,"--window",WIN],timeout=600)
print("import-changes rc",rc)
print(out[:2500])
print("ERR:",err[:600])
