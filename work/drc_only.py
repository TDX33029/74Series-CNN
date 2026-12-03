import collections,json,os,subprocess,sys,time
BASE='.work_b05r_route_20261202'
ENV=dict(os.environ,MSYS_NO_PATHCONV='1')
sys.path.insert(0,BASE)
from win import live_window
proj,pcb,outfile=sys.argv[1],sys.argv[2],sys.argv[3]
def run(a,timeout=3600):
    for i in range(3):
        w=live_window()
        try:
            r=subprocess.run(['easyeda']+a+['--window',w],capture_output=True,text=True,
                             encoding='utf-8',errors='replace',env=ENV,timeout=timeout)
            return r.returncode,r.stdout+r.stderr
        except subprocess.TimeoutExpired:
            time.sleep(5)
    return 1,''
rc,txt=run(['pcb','drc','--project',proj,'--doc',pcb])
open(outfile,'w',encoding='utf-8').write(txt)
i=txt.find('{')
if i<0: print('no json'); sys.exit(1)
d=json.JSONDecoder().raw_decode(txt[i:])[0]
c=collections.Counter(); nets=collections.Counter(); det=[]
def walk(n):
    if isinstance(n,dict):
        if isinstance(n.get('errorType'),str):
            et=n['errorType']
            ex=n.get('explanation',{}).get('errData',{})
            if ex.get('errorType') and ex.get('errorType')!=et: et=ex['errorType']
            c[et]+=1
            if et=='Connection Error':
                nets[ex.get('net') or ex.get('obj1')]+=1
            elif et in ('Clearance Error','Safe Spacing'):
                det.append((ex.get('obj1Suffix'),ex.get('obj2Suffix'),
                            ex.get('minDistance'),ex.get('clearance'),ex.get('layerIds')))
        for v in n.values(): walk(v)
    elif isinstance(n,list):
        for v in n: walk(v)
walk(d.get('result'))
print('drc',dict(c))
print('conn nets',sorted(nets.items(),key=lambda t:-t[1])[:10])
for x in det[:10]: print('  clearance',x)
