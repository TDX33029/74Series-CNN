import glob, json, os, re
out = {}
for f in glob.glob(r'D:\Document\tempPrj\74Series-CNN\netlist_compare_v2\jlc_netlists\B06-*.net'):
    base = os.path.basename(f)
    board = base.split('__')[0]
    for line in open(f, encoding='utf-8', errors='ignore'):
        m = re.match(r'^(U[A-Za-z0-9]+)-(\d+)\s+(\S+)\s+', line.strip())
        if not m:
            continue
        ref, partpin = m.group(1), m.group(3)
        part = partpin.rsplit('-', 1)[0]
        if part and part not in ('GND', '+5V'):
            out[board + '|' + ref] = part
print('entries', len(out))
for k in ('B06-5_CONV2|U8001', 'B06-5_CONV2|U8002', 'B06-1_CONV2|U8101'):
    print(k, out.get(k))
open(r'D:\Document\tempPrj\74Series-CNN\Simulation3\b06_parttypes.json', 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, indent=1))
