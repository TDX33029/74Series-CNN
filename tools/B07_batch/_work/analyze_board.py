import json, sys, collections, re

path = sys.argv[1]
d = json.load(open(path, encoding='utf-8'))
comps = d['comps']

def kind(des):
    if des.startswith('LED'): return 'LED'
    if des.startswith('RP'): return 'RP'
    if des.startswith('U'): return 'U'
    if des.startswith('Q'): return 'Q'
    if des.startswith('R'): return 'R'
    if des.startswith('J'): return 'J'
    return 'OTHER'

# outline
outline = d['outline']
poly_info=[]
for o in outline:
    poly_info.append({'id':o['id'],'layer':o['layer'],'polygon':o['polygon']})

counts = collections.Counter(kind(c['des']) for c in comps)
pad_total = sum(len(c['pins']) for c in comps)
pad_total_allpads = d['nPads']

# y sign per kind (center y)
yinfo={}
for k in ['U','LED','Q','R','RP','J']:
    ys=[c['y'] for c in comps if kind(c['des'])==k]
    if ys:
        neg=sum(1 for y in ys if y<0); pos=sum(1 for y in ys if y>0); zero=sum(1 for y in ys if y==0)
        yinfo[k]={'n':len(ys),'neg':neg,'pos':pos,'zero':zero,'min':min(ys),'max':max(ys)}

# J y values
jys=[(c['des'],c['y'],c['x']) for c in comps if kind(c['des'])=='J']

# board-internal count for U/LED/Q/R (x in [0,3937], y in [-3228,0])
XB=(0,3937); YB=(-3228,0)
def inside(c):
    return XB[0]<=c['x']<=XB[1] and YB[0]<=c['y']<=YB[1]
internal={}
outside={}
for k in ['U','LED','Q','R']:
    cs=[c for c in comps if kind(c['des'])==k]
    ins=[c['des'] for c in cs if inside(c)]
    outs=[(c['des'],c['x'],c['y']) for c in cs if not inside(c)]
    internal[k]=len(ins)
    outside[k]=outs

# LED pitch (sort by y)
leds=sorted([c for c in comps if kind(c['des'])=='LED'], key=lambda c:c['y'])
pitches=[]
for i in range(1,len(leds)):
    pitches.append(abs(leds[i]['y']-leds[i-1]['y']))

# backside SMD (layer 2) components
back=[c for c in comps if c['layer']==2]
back_smd=[]
for c in back:
    # determine if smd by pad shape (no TH marker / rectangles) - just report all layer2
    back_smd.append({'des':c['des'],'x':c['x'],'y':c['y'],'fp':c['fp'],
                     'pad0':(c['pins'][0]['pad'] if c['pins'] else None)})

# layer distribution
layers=collections.Counter(c['layer'] for c in comps)

print('=== FILE:',path)
print('doc:',d['doc'])
print('n comps:',d['n'],'nPads(all):',pad_total_allpads,'pins-in-comps:',pad_total)
print('outline:',json.dumps(poly_info,ensure_ascii=False))
print('counts:',dict(counts))
print('layers:',dict(layers))
print('yinfo:',json.dumps(yinfo,ensure_ascii=False))
print('J(y,x):',json.dumps(jys,ensure_ascii=False))
print('internal(U/LED/Q/R):',json.dumps(internal,ensure_ascii=False))
print('outside(U/LED/Q/R):',json.dumps(outside,ensure_ascii=False))
print('LED pitches:',pitches)
print('LED n:',len(leds))
print('backside(layer2) n:',len(back_smd))
print('backside(layer2) detail:',json.dumps(back_smd,ensure_ascii=False))
