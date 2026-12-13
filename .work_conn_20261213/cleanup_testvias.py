import subprocess,os,json
WIN="b2f658ce-797f-49e6-af4a-6c450feee4b4"; PCB="d37f0e53933ec064"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
def run(args,timeout=300):
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    return p.returncode,p.stdout,p.stderr
ids=["7f490b5608ebee5d","7b2da139940ce878","e8d68fc57a099530"]
rc,out,err=run(["easyeda","pcb","via-delete","--ids",",".join(ids),"--doc",PCB,"--window",WIN])
print("via-delete rc",rc,out[:600].replace("\n"," "))
rc,out,err=run(["easyeda","pcb","save","--doc",PCB,"--window",WIN])
print("save",rc,'"saved": true' in out)
