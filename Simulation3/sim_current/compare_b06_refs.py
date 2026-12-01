import json, re
build = json.load(open(r'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\auth\B06A_CONV2_build.json', encoding='utf-8'))
build_refs = set()
for b in build['boards']:
    for c in b.get('front', []) + b.get('back', []):
        build_refs.add(c['ref'])
print('build refs', len(build_refs))
for src in ['B06-1_CONV2','B06-2_CONV2','B06-3_CONV2','B06-4_CONV2','B06-5_CONV2','B06-6_CONV2','B06-7_CONV2']:
    f = rf'D:\Document\tempPrj\74Series-CNN\netlist_compare_v2\jlc_netlists\{src}__S08_Conv2.net'
    if not __import__('os').path.exists(f):
        f = rf'D:\Document\tempPrj\74Series-CNN\netlist_compare_v2\jlc_netlists\{src}__B06-4_CONV2.net'
    txt = open(f, encoding='utf-8', errors='ignore').read()
    refs = set(re.findall(r'([A-Z]{1,3}\d+)[-]\d+\s', txt))
    # remove net names mistaken
    refs = {r for r in refs if not r.startswith('DATA')}
    missing = sorted(refs - build_refs)
    print(src, 'refs', len(refs), 'missing', len(missing), missing[:25])
