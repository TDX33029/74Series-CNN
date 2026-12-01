import re
p = r'D:\Document\tempPrj\74Series-CNN\netlist_compare_v2\jlc_netlists\B06-5_CONV2__S08_Conv2.net'
s = open(p, encoding='utf-8', errors='ignore').read()
print(sorted(set(re.findall(r'/B06_S08_CONV2/C2_OC\w*', s))))
