import json,math,sys
pf=sys.argv[1]
plan=json.load(open(pf,encoding="utf-8"))
badseg=0; right=0; total=0; examples=[]
for e in plan:
    if e["failed"]: continue
    L=e["lines"]
    for ln in L:
        total+=1
        dx,dy=ln["X2"]-ln["X1"],ln["Y2"]-ln["Y1"]
        if not (dy==0 or dx==0 or abs(dx)==abs(dy)):
            badseg+=1
            if len(examples)<3: examples.append((e["net"],ln))
    for a,b in zip(L,L[1:]):
        if a["Layer"]==b["Layer"] and a["X2"]==b["X1"] and a["Y2"]==b["Y1"]:
            v1=(a["X2"]-a["X1"],a["Y2"]-a["Y1"]); v2=(b["X2"]-b["X1"],b["Y2"]-b["Y1"])
            l1=math.hypot(*v1); l2=math.hypot(*v2)
            if l1 and l2 and abs((v1[0]*v2[0]+v1[1]*v2[1])/(l1*l2))<0.01:
                right+=1
                if len(examples)<6: examples.append((e["net"],"90deg",a,b))
print("segs:",total,"non-HV45:",badseg,"90deg joints:",right)
for x in examples: print(x)
