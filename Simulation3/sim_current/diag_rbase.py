import json,sys
sys.path.insert(0,r'D:\Document\tempPrj\74Series-CNN\Simulation3')
from merge_export import parse_protel2
p=r'D:\Document\tempPrj\74Series-CNN\Simulation3\B12\B12A-2_HOSTIO.net'
c,n=parse_protel2(p)
members={k:set(v) for k,v in n.items()}
for r in ['R30126','R30128','R30138']:
    if r not in c: continue
    nets=[k for k,v in n.items() if any(rr==r for rr,_ in v)]
    print(r,c[r]['parttype'],nets)
    for net in nets:
        print(' ',net,sorted(members[net]))
