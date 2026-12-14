import json,collections,math
P=json.load(open('.work_conn_20261213/plan/pads_new_layout.json',encoding='utf-8'))
S=json.load(open('.work_conn_20261213/plan/signal_nets_new.json',encoding='utf-8'))
POWER={'GND','+5V','+VLED'}
conns=sorted([d for d in P if d.startswith('J')],key=lambda d:min(q['x'] for q in P[d]['pads']))
xc={d:min(q['x'] for q in P[d]['pads']) for d in conns}
idx={d:i for i,d in enumerate(conns)}
# pads map (conn,pin)->(x,y)
pm={}
for d in conns:
    for q in P[d]['pads']:
        pm[(d,int(q['padNumber']))]=(q['x'],q['y'])
nets={}
for k,v in S.items():
    if k in POWER or len(v)<2: continue
    items=[]
    for e in v:
        i=idx[e['conn']]; pn=int(e['pin']); x,y=pm[(e['conn'],pn)]
        ch = i if pn%2==1 else i-1   # odd pin = right col = channel i
        wall = 'L' if pn%2==1 else 'R'
        row = (64-pn)//2
        items.append((ch,wall,x,y,row,i,pn))
    items.sort(key=lambda t:(t[0], t[1]=='R', t[4]))
    nets[k]=items
# intervals in channel units, use x position of channel center
def chx(c):
    if c<0: return 12.0
    if c>=25: return xc[conns[25]]+100+200
    return xc[conns[c]]+100+186
spans={k:(min(chx(t[0]) for t in v),max(chx(t[0]) for t in v)) for k,v in nets.items()}
# partial overlap graph coloring (greedy by degree)
keys=list(nets)
def partial(a,b):
    la,ra=spans[a]; lb,rb=spans[b]
    if ra<=lb+1e-9 or rb<=la+1e-9: return False
    if (la<=lb and rb<=ra) or (lb<=la and ra<=rb): return False
    return True
# count partial conflicts
cnt=collections.Counter(); adj=collections.defaultdict(set)
for i in range(len(keys)):
    for j in range(i+1,len(keys)):
        if partial(keys[i],keys[j]):
            adj[keys[i]].add(keys[j]); adj[keys[j]].add(keys[i])
deg=sorted(((len(v),k) for k,v in adj.items()),reverse=True)
print('partial-overlap edges',sum(len(v) for v in adj.values())//2)
print('max degree',deg[:5])
# greedy DSATUR-ish
color={}
order=[k for _,k in deg]
for k in keys:
    used={color[n] for n in adj[k] if n in color}
    c=0
    while c in used: c+=1
    color[k]=c
print('greedy colors used',max(color.values())+1)
print('color histogram',collections.Counter(color.values()))
# span length histogram
print('span len (channels) hist',collections.Counter(int(round((spans[k][1]-spans[k][0])/472.35)) for k in keys))
# max overlap of spans
ev=collections.Counter()
for k in keys:
    l,r=spans[k]; ev[l]+=1; ev[r]-=1
cur=0;mx=0
for x in sorted(ev): cur+=ev[x]; mx=max(mx,cur)
print('max overlap',mx)
