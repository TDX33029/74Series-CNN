import glob,sys
sys.path.insert(0,r'D:\Document\tempPrj\74Series-CNN\Simulation3')
from merge_export import parse_protel2
for p in glob.glob(r'D:\Document\tempPrj\74Series-CNN\Simulation3\original_74CNN-BRD\B03*.net'):
    c,n=parse_protel2(p)
    if 'R4006' in c:
        print(p,c['R4006']);print({k:v for k,v in n.items() if any(r=='R4006' for r,_ in v)})
