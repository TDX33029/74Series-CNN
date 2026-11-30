import json
p=r'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\backup_before_jclean_20261127\B06-1B_CONV2_composition.json'
d=json.load(open(p,encoding='utf-8'))
print(d.keys())
for c in d.get('components',[]):
    if c.get('ref','').startswith('J'):
        print('ref',c['ref'],'pos',c.get('position'),'rot',c.get('rotation'),'bbox',c.get('bbox'))
        pins=c.get('pins') or []
        print('npins',len(pins),'first',pins[:3],'last',pins[-3:])
        xs=[q.get('x') for q in pins if q.get('x') is not None]; ys=[q.get('y') for q in pins if q.get('y') is not None]
        print('ext',min(xs),max(xs),min(ys),max(ys))
