import re
p = r'D:\Document\tempPrj\74Series-CNN\netlist_compare_v2\jlc_netlists\B06-5_CONV2__S08_Conv2.net'
lines = open(p, encoding='utf-8', errors='ignore').read().splitlines()
for i, l in enumerate(lines):
    if l.strip().startswith('U8002-'):
        # find enclosing net name above (first line starting with /)
        j = i
        while j >= 0 and not lines[j].startswith('/'):
            j -= 1
        print(lines[j].strip(), '|', l.strip())
