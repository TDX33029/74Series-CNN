import json,os,re,sys
sys.path.insert(0,'Simulation3')
from merge_export import parse_protel2
m=json.load(open('Simulation4/work/merged_72.json',encoding='utf-8'))
new={}
for c in m['comps'].values():
    new.setdefault(c['board'],set()).add(c['ref'])
# old exports per module -> board index
GROUPS={'B04':'Simulation3/B04','B05':'Simulation3/B05','B06':'Simulation3/B06',
        'B07':'Simulation3/B07','B08':'Simulation3/B08','B09':'Simulation3/B09',
        'B10':'Simulation3/B10','B11':'Simulation3/B11','B12':'Simulation3/B12'}
NAME={'B05':'POOL1','B06':'CONV2','B07':'POOL2','B08':'FC1','B09':'FC2','B10':'ARGMAX','B11':'BUSFAB','B12':'HOSTIO'}
total_missing=0
for mod,d in GROUPS.items():
    oldall=set()
    per={}
    for f in sorted(os.listdir(d)):
        if not f.endswith('.net'): continue
        bc,bn=parse_protel2(os.path.join(d,f))
        us={r for r in bc if re.match(r'U\d+$',r)}
        per[f]=us; oldall |= us
    # new side
    if mod=='B04': boards=[b for b in new if b.startswith('B04R')]
    else: boards=[b for b in new if b.startswith(mod+'A')]
    newall=set().union(*[new[b] for b in boards]) if boards else set()
    newall={r for r in newall if re.match(r'U\d+$',r)}
    miss=sorted(oldall-newall, key=lambda x:int(x[1:]))
    extra=sorted(newall-oldall, key=lambda x:int(x[1:]))
    print('%-4s old=%3d new=%3d  missing_in_new=%2d extra_in_new=%2d'
          % (mod,len(oldall),len(newall),len(miss),len(extra)))
    if miss: print('     missing:',miss)
    if extra: print('     extra  :',extra)
    total_missing += len(miss)
print('TOTAL MISSING',total_missing)
