import json,os,subprocess,sys,time
BASE='.work_b05r_route_20261202'
ENV=dict(os.environ,MSYS_NO_PATHCONV='1')
sys.path.insert(0,BASE)
from win import live_window
PROJ='5e8116b7091c4a7cbbeb685238d0ff3b'; PCB='b3e6eeccfc3d7564'
OUT='work/B10A-3'
def run(a,out=None,timeout=1200):
    for i in range(3):
        w=live_window()
        args=['easyeda']+a+['--window',w]
        try:
            r=subprocess.run(args,capture_output=True,text=True,encoding='utf-8',errors='replace',env=ENV,timeout=timeout)
            rc,so,se=r.returncode,r.stdout,r.stderr
        except subprocess.TimeoutExpired as e:
            rc,so,se=124,(e.stdout or ''),'TIMEOUT'
        t=so+('\n'+se if se.strip() else '')
        if out: open(out,'w',encoding='utf-8').write(t)
        if rc==0: return rc,t
        print('  retry',i+1,t.strip().splitlines()[-1][:100] if t.strip() else '',flush=True); time.sleep(5)
    return 1,t
common=['--project',PROJ,'--doc',PCB]
print('project open',run(['project','open','--window',live_window(),'--project-uuid',PROJ,'--allow-discard-unsaved','--skip-version-check'],timeout=300)[0],flush=True)
print('doc open',run(['doc','open',PCB,'--project',PROJ],timeout=300)[0],flush=True)
print('dump',run(['pcb','dump','--include-copper']+common,out=OUT+'/model.json',timeout=1200)[0],flush=True)
print('tracks',run(['pcb','track-list']+common,out=OUT+'/tracks.json')[0],flush=True)
print('vias',run(['pcb','via-list']+common,out=OUT+'/vias.json')[0],flush=True)
def jl(p):
    s=open(p,encoding='utf-8').read(); i=s.find('{'); return json.JSONDecoder().raw_decode(s[i:])[0]
tr=jl(OUT+'/tracks.json')['result']; vl=jl(OUT+'/vias.json')['result']
print('copper',tr.get('count'),vl.get('count'),flush=True)
d=jl(OUT+'/model.json')
print('components',len(d.get('components') or []),'cuLines',len((d.get('copper') or {}).get('lines') or []),flush=True)
json.dump([],open(OUT+'/seed_empty.json','w'))
json.dump(["RESET_N","ARGMAX_DONE","ARGMAX_BUSY_N","SCORE_RD","SCORE_ADDR3","SCORE_ADDR4","SCORE_ADDR5","RESULT_IN2","RESULT_IN3"],open(OUT+'/only.json','w'),indent=1)
