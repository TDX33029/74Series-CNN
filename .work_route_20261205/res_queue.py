import json, os, subprocess, sys, time
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0,'work')
import residual_batch as R
boards=sorted(R.residuals())
MAX=1
run={}
def log(s):
    print('[%s] %s'%(time.strftime('%H:%M:%S'),s), flush=True)
while boards or run:
    for b in list(boards):
        if len(run)>=MAX: break
        d=os.path.join(R.OUTD,b)
        if os.path.exists(os.path.join(d,'plan_r1.json')):
            log('%s 已有计划，跳过'%b); boards.remove(b); continue
        os.makedirs(d,exist_ok=True)
        lf=open(os.path.join(d,'run.log'),'w')
        run[b]=subprocess.Popen([sys.executable,'work/residual_batch.py','route',b],stdout=lf,stderr=subprocess.STDOUT)
        boards.remove(b); log('start %s (running %d)'%(b,len(run)))
    time.sleep(20)
    for b,p in list(run.items()):
        if p.poll() is not None:
            log('done %s rc=%s'%(b,p.returncode)); del run[b]
log('ALL DONE')

