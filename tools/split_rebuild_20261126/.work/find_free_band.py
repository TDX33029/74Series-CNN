import json,sys
g,b=sys.argv[1],int(sys.argv[2])
p=fr'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\auth\{g}_pcb_b{b}.json'
d=json.load(open(p,encoding='utf-8'))
ps=d['parts']
# occupancy sweep at 1 mil, count parts whose bbox intersects x [200,3300] and y band center
for y in range(0,3228,10):
    hits=[]
    for q in ps:
        x0=q['x']-q['w']/2; x1=q['x']+q['w']/2
        y0=q['y']-q['h']/2; y1=q['y']+q['h']/2
        if x1>200 and x0<3300 and y1>y-100 and y0<y+100:
            hits.append(q['ref'])
    if not hits:
        print('free',y)
