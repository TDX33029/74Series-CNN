import re, glob, os
for f in sorted(glob.glob(r'D:\Document\tempPrj\74Series-CNN\netlist_compare_v2\jlc_netlists\B06-*__*.net')):
    if 'B06_Conn' in f:
        continue
    txt = open(f, encoding='utf-8', errors='ignore').read()
    refs = set(re.findall(r'^([A-Z]+\d+)[- ]', txt, re.M))
    print(os.path.basename(f), len(refs), sorted(refs)[:10])
