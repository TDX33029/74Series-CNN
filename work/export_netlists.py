import json,os,subprocess,sys,time
BASE='.work_b05r_route_20261202'
ENV=dict(os.environ,MSYS_NO_PATHCONV='1')
sys.path.insert(0,BASE)
from win import live_window
spec=json.load(open('work/netlist_export_spec.json',encoding='utf-8'))
names={'B05A-1':'Simulation3/B05/B05A-1_POOL1.net','B07A-1':'Simulation3/B07/B07A-1_POOL2.net',
       'B08A-1':'Simulation3/B08/B08A-1_FC1.net','B09A-12':'Simulation3/B09/B09A-12_FC2.net',
       'B10A-1':'Simulation3/B10/B10A-1_ARGMAX.net','B10A-2':'Simulation3/B10/B10A-2_ARGMAX.net',
       'B10A-3':'Simulation3/B10/B10A-3_ARGMAX.net'}
def run(a,timeout=900):
    for i in range(3):
        w=live_window()
        try:
            r=subprocess.run(['easyeda']+a+['--window',w],capture_output=True,text=True,
                             encoding='utf-8',errors='replace',env=ENV,timeout=timeout)
            if r.returncode==0: return 0,r.stdout
            msg=(r.stdout+r.stderr).strip().splitlines()[-1][:120] if (r.stdout+r.stderr).strip() else ''
        except subprocess.TimeoutExpired: msg='TIMEOUT'
        print('  retry',i+1,msg,flush=True); time.sleep(5)
    return 1,''
for s in spec:
    b=s['board']; proj=s['project']; pg=s['page']; out=names[b]
    print('===',b,flush=True)
    run(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check'],timeout=300)
    run(['doc','open',pg,'--project',proj],timeout=300)
    rc,txt=run(['sch','netlist','--type','protel','--doc',pg,'--project',proj],timeout=1200)
    ok='PROTEL' in txt
    if ok:
        open(out,'w',encoding='utf-8',newline='').write(txt)
        print('  wrote',out,len(txt),'chars PROTEL ok',flush=True)
    else:
        print('  FAIL no PROTEL rc',rc,'len',len(txt),flush=True)
