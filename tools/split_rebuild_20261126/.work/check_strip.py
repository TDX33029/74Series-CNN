import json,sys
g,b=sys.argv[1],int(sys.argv[2]); x0,x1=float(sys.argv[3]),float(sys.argv[4])
p=fr'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\auth\{g}_pcb_b{b}.json'
d=json.load(open(p,encoding='utf-8'))
for q in d['parts']:
    if q['x']+q['w']/2> x0 and q['x']-q['w']/2 < x1:
        print(q['ref'],q['x'],q['y'],q['w'],q['h'],q.get('layer'))
print('conns',d.get('conns'))
