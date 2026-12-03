import json

paths = {
 'B10A-1': r'D:\Document\tempPrj\74Series-CNN\.work_b05r_route_20261202\B10\B10A-1_ARGMAX_PCB_1311d710.json',
 'B10A-2': r'D:\Document\tempPrj\74Series-CNN\.work_b05r_route_20261202\B10\B10A-2_ARGMAX_PCB_2857cc1a.json',
 'B10A-3': r'D:\Document\tempPrj\74Series-CNN\.work_b05r_route_20261202\B10\B10A-3_ARGMAX_PCB_b3e6eecc.json',
}
for b, p in paths.items():
    d = json.JSONDecoder().raw_decode(open(p, encoding='utf-8', errors='replace').read().lstrip())[0]
    print('==', b)
    for c in d.get('components', []):
        des = c.get('designator')
        if des not in ('J1','J2','J3','J4'): continue
        print(' ', des, 'layer', c.get('layer'), 'x', c.get('x'), 'y', c.get('y'))
        for pad in c.get('pads', []):
            n = str(pad.get('padNumber'))
            if n in ('11','50','51','52','53','54','55','56','57','58'):
                print('   pin', n, 'net', pad.get('net'))
