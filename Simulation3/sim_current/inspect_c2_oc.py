import json
for p in [r'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\auth\B06A_CONV2_build.json',
          r'D:\Document\tempPrj\74Series-CNN\Simulation3\merged_joint_current.json']:
    print('FILE', p)
    d = json.load(open(p, encoding='utf-8'))
    txt = json.dumps(d)
    key = 'C2_OC_LAST'
    print('occurrences', txt.count(key))
    # recursively find any dict/list containing key and print
    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if key in str(k) or key in str(v):
                    print(' ', str(k)[:80], '->', str(v)[:200])
                walk(v)
        elif isinstance(o, list):
            for x in o:
                walk(x)
    walk(d)
