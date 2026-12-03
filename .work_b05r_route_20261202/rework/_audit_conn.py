import os
base = r'D:\Document\tempPrj\74Series-CNN\.work_b05r_route_20261202\rework'
for pin in range(50, 59):
    f = os.path.join(base, 'B10A-2_J3%d_conn.txt' % pin)
    if not os.path.exists(f):
        print('J3.%d: MISSING' % pin)
        continue
    t = open(f, encoding='utf-8', errors='replace').read()
    low = t.lower()
    print('J3.%d len=%d ok=%s error=%s tail=%s' % (
        pin, len(t), '"ok": true' in t or '"ok":true' in t,
        'error' in low, t[-70:].replace('\n', ' ')))
