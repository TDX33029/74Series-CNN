#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B08b5 定点补布离线探针：以现plan_final为种子, 只补5失败网(rip_max16, time 1800)。
输出到bridge/b08b5_repair_out/, 只读盘面, 不写EDA。"""
import json, os, subprocess, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
board='B08A_FC1_b5'
dump='.work_route_20261205/dumps_now/%s.json'%board
seed='.work_route_20261205/cloud_v2/out_v2/%s/plan_final.json'%board
od='.work_route_20261205/bridge/b08b5_repair_out'
os.makedirs(od,exist_ok=True)
# route_board 以 dump 全量重布 + seed 续布: 直接调底层 router_neg18? 先用 route_board 的rout模型:
# 这版 route_board 位置参数 dump outdir, 无seed参数 -> 用 repair 模式需查其CLI.
print('seed exists:',os.path.exists(seed))
print('dump exists:',os.path.exists(dump))
d=json.load(open(seed,encoding='utf-8'))
fl=[v.get('net') for v in d if isinstance(v,dict) and v.get('failed')]
print('seed failed:',fl)
# 以plan_final为基底, 用router_neg18 --seed --only 定点补布
import glob
routers=glob.glob('.work_b05r_route_20261202/router*.py')
print('routers:',routers)
