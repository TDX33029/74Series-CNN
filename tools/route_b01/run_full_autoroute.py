#!/usr/bin/env python3
import sys, os, json, time
sys.path.insert(0, r'D:\Document\tempPrj\74Series-CNN\tools')
from bridge_run import run
js = open(r'D:\Document\tempPrj\74Series-CNN\tools\route_b01\full_autoroute.js', encoding='utf-8').read()
out = r'D:\Document\tempPrj\74Series-CNN\tools\route_b01\full_autoroute_result.json'
t0 = time.time()
res, err = run(js, timeout=960)
payload = {'wallSec': round(time.time()-t0,1), 'result': res, 'err': err}
json.dump(payload, open(out,'w',encoding='utf-8'), ensure_ascii=False)
print('DONE wallSec=%.1f err=%s' % (payload['wallSec'], err))
print('result=', res)
