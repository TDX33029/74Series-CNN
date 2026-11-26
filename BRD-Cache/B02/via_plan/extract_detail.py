import json, collections

d = json.load(open('board_before.json', encoding='utf-8'))
PWR = {'+5V', '+VLED', 'GND'}

def padinfo(c, p):
    hole = p.get('hole', [None])[0] if p.get('hole') else None
    return dict(ref=c['designator'], pin=p.get('padNumber','?'), net=p.get('net',''),
                x=p['x'], y=p['y'], layer=p['layer'], hole=hole,
                special=p.get('specialPad',[]))

data = collections.defaultdict(list)
for c in d['components']:
    for p in c.get('pads', []):
        if p.get('net') in PWR:
            data[p['net']].append(padinfo(c, p))

for net in ['+VLED','+5V','GND']:
    print(f'\n===== {net} PADS ({len(data[net])}) =====')
    for q in sorted(data[net], key=lambda z:(z['x'], z['y']))[:60]:
        print(f"  {q['ref']:<10}.{q['pin']:<4} ({q['x']:8.2f},{q['y']:9.2f}) L{q['layer']:<2} hole={q['hole']} sp={q['special']}")

print('\n===== EXISTING POWER VIAS =====')
for v in d['copper']['vias']:
    if v.get('net') in PWR:
        print(f"  {v['net']:<7} ({v['x']:9.3f},{v['y']:9.3f}) d={v['diameter']} hole={v['holeDiameter']}")

# Specific targets from detection warnings (mm -> mil: /0.0254)
print('\n===== WARNING TARGETS (mm -> mil) =====')
for name, mm in [('R2001_1',(84.098,-74.190)),('R2025_1',(84.098,-27.708)),
                 ('R2029_1',(84.098,-21.510)),('R2017_1',(84.098,-40.103)),
                 ('R2031_1',(84.098,-18.411)),('U2002_20',(38.608,-24.130)),
                 ('Inner2 neck',(84.1,-38.8)),('RP1_2 via',(90.551,-80.387))]:
    print(f"  {name:<12} mm{mm} -> mil({mm[0]/0.0254:.1f},{mm[1]/0.0254:.1f})")
