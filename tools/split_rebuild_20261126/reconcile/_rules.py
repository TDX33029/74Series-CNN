#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json
p = r'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\auth\b1_drc_rules.json'
d = json.load(open(p, encoding='utf-8'))
sp = d['result']['rules']['config']['Spacing']
print(json.dumps(sp, ensure_ascii=False, indent=1)[:6000])
