import json
p = r'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\auth\B06A_CONV2_model.json'
d = json.load(open(p, encoding='utf-8'))
print('boards_list', d['boards_list'])
print('boards keys', list(d['boards'])[:10] if isinstance(d['boards'], dict) else type(d['boards']))
for dev in d['devices']:
    if dev.get('board') == 'B06-5_CONV2':
        print(json.dumps(dev, ensure_ascii=False)[:600]); break
# print B06-5 device count by kind
import collections
c = collections.Counter((dev['board'], dev.get('kind')) for dev in d['devices'])
print(c['B06-5_CONV2','IC'], c['B06-5_CONV2','LED'], c['B06-5_CONV2','Q'], c['B06-5_CONV2','R'])
print('dev keys', d['devices'][0].keys())
