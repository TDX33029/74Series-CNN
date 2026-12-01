import json
model = json.load(open(r'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\auth\B06A_CONV2_model.json', encoding='utf-8'))
pm = json.load(open(r'D:\Document\tempPrj\74Series-CNN\Simulation3\b06_parttypes.json', encoding='utf-8'))
missing = []
for d in model['devices']:
    if d.get('kind') == 'IC':
        key = d['board'] + '|' + d['ref']
        if key not in pm:
            missing.append((key, d.get('name'), d.get('dev')))
print('IC', sum(1 for d in model['devices'] if d.get('kind')=='IC'), 'missing', len(missing))
print(missing[:20])
