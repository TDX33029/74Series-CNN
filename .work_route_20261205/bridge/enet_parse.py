#!/usr/bin/env python3
"""解析 Protel 网表 .enet: 返回 {designator: {pin_number: net}}"""
import re

def parse_enet(path):
    text = open(path, encoding='utf-8', errors='replace').read()
    # NETS 段: 每条以 ( 开头, 形如 (网络名\n器件.脚号\n...)
    parts = text.split('NETS')
    nets = {}
    pin2net = {}
    if len(parts) < 2:
        return pin2net, nets
    body = parts[1]
    # 按 '(' 切
    for chunk in body.split('('):
        lines = [l.strip() for l in chunk.strip().splitlines() if l.strip()]
        if not lines:
            continue
        net = lines[0].rstrip(')').strip()
        pins = []
        for l in lines[1:]:
            l = l.rstrip(')')
            if '.' in l:
                d, p = l.rsplit('.', 1)
                pins.append((d.strip(), p.strip()))
        if net:
            nets[net] = pins
            for d, p in pins:
                try:
                    pn = int(p)
                except Exception:
                    continue
                pin2net.setdefault(d, {})[pn] = net
    return pin2net, nets
