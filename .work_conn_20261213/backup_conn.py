import subprocess,os,json,sys
WIN="b2f658ce-797f-49e6-af4a-6c450feee4b4"
PROJ="5218875c427a46369f7d4bcb0aa34f82"
PCB="d37f0e53933ec064"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
def run(args,timeout=300):
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    return p.returncode,p.stdout,p.stderr
# 1) save PCB doc
rc,out,err=run(["easyeda","pcb","save","--doc",PCB,"--window",WIN])
print("pcb save rc",rc,"saved_true:",'"saved": true' in out or '"saved":true' in out)
print(out[:600])
# 2) export archive (no overwrite)
outp=r"D:\Document\tempPrj\74Series-CNN\.work_conn_20261213\backup\74CNN-BRD-CONN_backup_20261213.epro2"
if os.path.exists(outp):
    print("backup exists, skip:",outp)
else:
    rc,out,err=run(["easyeda","project","export","--out",outp,"--project-uuid",PROJ,"--window",WIN],timeout=600)
    print("export rc",rc); print(out[:1200]); print("STDERR:",err[:800])
    print("exists:",os.path.exists(outp), "size:", os.path.getsize(outp) if os.path.exists(outp) else 0)
