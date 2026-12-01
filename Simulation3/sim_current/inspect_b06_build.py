import json
p = r'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\auth\B06A_CONV2_build.json'
d = json.load(open(p, encoding='utf-8'))
print(type(d), d.keys() if isinstance(d, dict) else len(d))
if isinstance(d, dict):
    for k, v in d.items():
        if isinstance(v, list):
            print(k, len(v))
        else:
            print(k, str(v)[:120])
