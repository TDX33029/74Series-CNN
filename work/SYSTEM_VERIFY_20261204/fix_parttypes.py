import json, glob, collections, sys, os
ROOT = r'D:\Document\tempPrj\74Series-CNN'
FRESH = os.path.join(ROOT, 'work/SYSTEM_VERIFY_20261204/merged_system_fresh.json')
OUT = os.path.join(ROOT, 'work/SYSTEM_VERIFY_20261204/merged_system_fresh_corrected.json')
LOG = os.path.join(ROOT, 'work/SYSTEM_VERIFY_20261204/parttype_fix.json')

hist = {}
for p in glob.glob(os.path.join(ROOT, '.work_20261128/**/merged_system.json'), recursive=True) + \
         glob.glob(os.path.join(ROOT, '.work_20261128/**/eda_export/*.json'), recursive=True):
    try:
        m = json.load(open(p, encoding='utf-8'))
        if 'comps' not in m:
            continue
        for k, v in m['comps'].items():
            ref = v.get('orig_ref') or k.split('__')[-1]
            pt = v.get('parttype')
            if pt:
                hist.setdefault(ref, collections.Counter())[pt] += 1
    except Exception:
        pass

m = json.load(open(FRESH, encoding='utf-8'))
fixes = []
for k, v in list(m['comps'].items()):
    if not v.get('parttype', '').startswith('SN74HC04'):
        continue
    ref = v.get('orig_ref')
    h = hist.get(ref)
    if not h:
        continue
    if 'SN74HC04N' in h:
        continue
    # only accept unambiguous historical type, same 14-pin DIP family
    if len(h) != 1:
        print('AMBIG', ref, dict(h))
        continue
    new = next(iter(h))
    if new not in ('SN74HC08N', 'SN74HC02N'):
        print('SKIP', ref, new)
        continue
    fixes.append({'instance': k, 'ref': ref, 'board': v['board'],
                  'old': v['parttype'], 'new': new})
    v['parttype'] = new

m['parttype_fix'] = fixes
json.dump(m, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False)
json.dump({'count': len(fixes), 'fixes': fixes}, open(LOG, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('fixed', len(fixes))
print(collections.Counter(f['new'] for f in fixes))
print(collections.Counter(f['board'] for f in fixes))
