import re
p = r'D:\Document\tempPrj\74Series-CNN\netlist_compare_v2\jlc_netlists\B06-5_CONV2__S08_Conv2.net'
s = open(p, encoding='utf-8', errors='ignore').read()
blocks = re.findall(r'\(\n([^\n]+?)\s*\n(.*?)\n\)', s, re.S)
for name, body in blocks:
    if name.strip() in ('+5V', '/B06_S08_CONV2/C2_OC0', '/B06_S08_CONV2/C2_OC_EN', '/B06_S08_CONV2/C2_OC_PE_N', '/B06_S08_CONV2/C2_CNT_RESET_N'):
        print('NET', name.strip())
        print(body.strip()[:1000])
        print()
