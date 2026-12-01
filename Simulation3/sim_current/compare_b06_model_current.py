import json, collections
model = json.load(open(r'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\auth\B06A_CONV2_model.json', encoding='utf-8'))
cur = json.load(open(r'D:\Document\tempPrj\74Series-CNN\Simulation3\merged_joint_current.json', encoding='utf-8'))
model_refs = {(d['board'], d['ref']) for d in model['devices']}
b06_cur = {k.split('|')[1]: v for k, v in cur['comps'].items() if k.startswith('B06A')}
print('model boards', collections.Counter(d['board'] for d in model['devices']))
print('current B06 comps', len(b06_cur))
b65 = sorted([d['ref'] for d in model['devices'] if d['board']=='B06-5_CONV2'])
print('B06-5 refs', len(b65), b65)
print('B06-5 refs already in current', sorted(set(b65)&set(b06_cur)))
for b in ['B06-1_CONV2','B06-2_CONV2','B06-3_CONV2','B06-4_CONV2','B06-6_CONV2','B06-7_CONV2']:
    refs = {d['ref'] for d in model['devices'] if d['board']==b}
    print(b, len(refs), 'not in current', len(refs-set(b06_cur)), sorted(refs-set(b06_cur))[:10])
