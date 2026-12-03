import json,os,subprocess,sys,time
BASE='.work_b05r_route_20261202'
ENV=dict(os.environ,MSYS_NO_PATHCONV='1')
sys.path.insert(0,BASE)
from win import live_window
proj,pcb,des,sx,sy,outdir=sys.argv[1],sys.argv[2],sys.argv[3],float(sys.argv[4]),float(sys.argv[5]),sys.argv[6]
os.makedirs(outdir,exist_ok=True)
def run(a,out=None,timeout=900):
    for i in range(3):
        w=live_window()
        try:
            r=subprocess.run(['easyeda']+a+['--window',w],capture_output=True,text=True,
                             encoding='utf-8',errors='replace',env=ENV,timeout=timeout)
            rc,so,se=r.returncode,r.stdout,r.stderr
        except subprocess.TimeoutExpired as e:
            rc,so,se=124,(e.stdout or ''),'TIMEOUT'
        t=so+('\n'+se if se.strip() else '')
        if out: open(out,'w',encoding='utf-8').write(t)
        if rc==0: return rc,t
        print('  retry',i+1,t.strip().splitlines()[-1][:100] if t.strip() else '',flush=True); time.sleep(5)
    return 1,t
def jl(p):
    s=open(p,encoding='utf-8').read(); i=s.find('{'); return json.JSONDecoder().raw_decode(s[i:])[0]
common=['--project',proj,'--doc',pcb]
print('project open',run(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check'],timeout=300)[0],flush=True)
print('doc open',run(['doc','open',pcb,'--project',proj],timeout=300)[0],flush=True)
lp=os.path.join(outdir,'nudge_list.json')
run(['pcb','list','--include-bbox']+common,out=lp)
lst=jl(lp); comps=lst.get('result',lst).get('components') or lst.get('components') or []
c=next((x for x in comps if (x.get('designator') or x.get('des'))==des),None)
if not c: print('FAIL not found'); sys.exit(1)
pid=c.get('primitiveId') or c.get('id')
bb=c['bbox']; cx=(bb['minX']+bb['maxX'])/2; cy=(bb['minY']+bb['maxY'])/2
print(f'{des} pid={pid} layer={c.get("layer")} rot={c.get("rotation")} center=({cx:.3f},{cy:.3f})',flush=True)
rc,txt=run(['pcb','modify','--id',pid,'--center','--x',f'{cx+sx:.4f}','--y',f'{cy+sy:.4f}']+common,
           out=os.path.join(outdir,'nudge_modify.json'))
print('modify rc',rc,flush=True)
run(['pcb','save']+common)
print('save+reload',run(['doc','reload']+common,timeout=900)[0],flush=True)
run(['doc','open',pcb,'--project',proj],timeout=300)
run(['pcb','dump']+common,out=os.path.join(outdir,'nudge_dump.json'))
d=jl(os.path.join(outdir,'nudge_dump.json'))
c2=next((x for x in d['components'] if x['designator']==des),None)
bb2=c2['bbox']; ncx=(bb2['minX']+bb2['maxX'])/2; ncy=(bb2['minY']+bb2['maxY'])/2
print(f'after center=({ncx:.3f},{ncy:.3f}) delta=({ncx-cx:.3f},{ncy-cy:.3f})',flush=True)
