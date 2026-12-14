import json,collections,math,random
P=json.load(open('.work_conn_20261213/plan/pads_new_layout.json',encoding='utf-8'))
S=json.load(open('.work_conn_20261213/plan/signal_nets_new.json',encoding='utf-8'))
POWER={'GND','+5V','+VLED'}
CONNS=sorted([d for d in P if d.startswith('J')],key=lambda d:min(q['x'] for q in P[d]['pads']))
XC={d:min(q['x'] for q in P[d]['pads']) for d in CONNS}
IDX={d:i for i,d in enumerate(CONNS)}
# all pads: (x,y,r,net)
PADS=[]
for ds,info in P.items():
    for q in info['pads']:
        w=q.get('width') or 63; h=q.get('height') or 63
        if min(w,h)<5: w=h=max(w,h)
        r=max(w,h)/2.0
        PADS.append((q['x'],q['y'],r,q.get('net') or ''))
# signal nets
NETS={}
for k,v in S.items():
    if k in POWER or len(v)<2: continue
    items=[]
    for e in v:
        i=IDX[e['conn']]; pn=int(e['pin'])
        x,y=e['x'],e['y']
        ch=i if pn%2==1 else i-1
        wall='L' if pn%2==1 else 'R'
        row=(64-pn)//2
        items.append(dict(ch=ch,wall=wall,x=x,y=y,row=row,conn=e['conn'],pin=pn))
    items.sort(key=lambda t:(t['ch'], t['wall']=='R', t['row']))
    NETS[k]=items
# channel geometry
def chan_geo(c):
    if c<0:
        return 12.0, XC[CONNS[0]], 12.0, XC[CONNS[0]]  # left edge 'wall', right wall pads
    if c>=25:
        return XC[CONNS[25]]+100, 12598.4252, XC[CONNS[25]]+100, 12598.4252
    return XC[CONNS[c]]+100, XC[CONNS[c+1]], XC[CONNS[c]]+100, XC[CONNS[c+1]]
