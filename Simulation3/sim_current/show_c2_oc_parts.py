import re
p = r'D:\Document\tempPrj\74Series-CNN\netlist_compare_v2\jlc_netlists\B06-5_CONV2__S08_Conv2.net'
lines = open(p, encoding='utf-8', errors='ignore').read().splitlines()
for target in ('U8001-', 'U8033-', 'U8045-'):
    print('###', target)
    for i, l in enumerate(lines):
        if l.strip().startswith(target):
            j = i
            while j >= 0 and not lines[j].startswith('/'):
                j -= 1
            print(lines[j].strip(), '|', l.strip())
