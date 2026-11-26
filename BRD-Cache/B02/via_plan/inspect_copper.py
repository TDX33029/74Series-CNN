import json
d = json.load(open('board_before.json', encoding='utf-8'))
cop = d['copper']

print('=== lines sample (3) ===')
for ln in cop['lines'][:3]:
    print(json.dumps(ln, ensure_ascii=False)[:400])

print('\n=== pours (6) ===')
for po in cop['pours']:
    print(json.dumps(po, ensure_ascii=False)[:500])

print('\n=== poured (6) ===')
for po in cop['poured']:
    print(json.dumps(po, ensure_ascii=False)[:600])

print('\n=== outline ===')
print(json.dumps(d['outline'], ensure_ascii=False)[:600])
