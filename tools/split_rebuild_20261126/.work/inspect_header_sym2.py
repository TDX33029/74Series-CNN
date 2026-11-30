import json
p=r'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\backup_before_jclean_20261127\B06-1B_CONV2_composition.json'
d=json.load(open(p,encoding='utf-8'))
print(type(d['modules']), len(d['modules']))
m=d['modules'][0]
print(m.keys())
for k,v in m.items():
    if not isinstance(v,list): print(k,v)
    else: print(k,'list',len(v), v[:1])
