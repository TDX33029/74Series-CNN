# -*- coding: utf-8 -*-
import re,glob,os,csv,collections
D='.work_route_20261205/bridge/netlists_final_20261211'
OUT='BOM'
KEYS=('DESIGNATOR','FOOTPRINT','PARTTYPE','Value','Name','Manufacturer Part',
      'Supplier Part','LCSC Part Name','Description','Supplier Footprint','Manufacturer')
def parse(p):
    t=open(p,encoding='utf-8',errors='ignore').read(); out=[]
    for blk in re.split(r'\n\[\s*\n',t):
        d={}; lines=[l.strip() for l in blk.split('\n')]; i=0
        while i<len(lines)-1:
            if lines[i] in KEYS: d.setdefault(lines[i],lines[i+1])
            i+=1
        if d.get('DESIGNATOR'): out.append(d)
    return out
rows=[]
for p in sorted(glob.glob(os.path.join(D,'*.enet'))):
    b=os.path.basename(p)[:-5]
    for c in parse(p): c['board']=b; rows.append(c)
WGF={'0402WGF1000TCE':'100Ω','0402WGF1001TCE':'1kΩ','0402WGF1002TCE':'10kΩ',
     '0402WGF1003TCE':'100kΩ','0402WGF4701TCE':'4.7kΩ'}
def resval(r):
    v=(r.get('Value') or '').strip()
    if v: return '10kΩ' if v=='10K' else v
    pt=(r.get('PARTTYPE') or '').upper()
    if pt in WGF: return WGF[pt]
    m=re.search(r'WGF(\d{4})',pt)
    if m:
        s=m.group(1); base=int(s[:3]); mult=int(s[3])
        v=base*(10**mult)
        for u,sc in (('M',1e6),('k',1e3),('',1)):
            if v>=sc: return ('%g%sΩ'%(v/sc,u)).replace('ΩΩ','Ω')
    return '?(未标注)'
def category(r):
    pt=(r.get('PARTTYPE') or '').upper(); fp=(r.get('FOOTPRINT') or '').upper()
    if 'HLMP' in pt or fp.startswith('LED'): return 'LED'
    if pt.startswith('RES') or fp.startswith('R0402'): return '电阻'
    if 'S8050' in pt: return '三极管'
    if any(k in pt for k in ('27C512','28C256','6264','62256')): return '存储器'
    if any(k in pt for k in ('74HC','74HCT','74LS','CD74','SN74')): return '逻辑IC'
    if 'HDR' in fp: return '连接器'
    if 'OSC' in pt or 'OSC' in fp: return '晶振'
    return '其他'
for r in rows:
    r['cat']=category(r)
    if r['cat']=='电阻': r['_val']=resval(r)
    elif r['cat']=='LED': r['_val']='黄色5mm直插'
    elif r['cat']=='三极管': r['_val']='NPN 0.5A SOT-23'
    elif r['cat']=='连接器': r['_val']='64P 2x32' if '64P' in (r.get('FOOTPRINT') or '') else '60P 2x30'
    else:
        v=(r.get('Value') or '').strip()
        r['_val']=v or (r.get('PARTTYPE') or '').strip()
CAT={'逻辑IC':0,'存储器':1,'晶振':2,'连接器':3,'三极管':4,'LED':5,'电阻':6,'其他':7}
agg=collections.OrderedDict()
for r in sorted(rows,key=lambda x:(CAT[x['cat']],x['_val'])):
    mp=r.get('Manufacturer Part','') or r.get('PARTTYPE','')
    k=(r['cat'],r['_val'],r.get('FOOTPRINT',''),mp)
    a=agg.setdefault(k,{'qty':0,'boards':set(),'sp':'','desc':''})
    a['qty']+=1; a['boards'].add(r['board'])
    if not a['sp'] and r.get('Supplier Part'): a['sp']=r['Supplier Part']
    if not a['desc']: a['desc']=r.get('LCSC Part Name','')
with open(os.path.join(OUT,'BOM_SUMMARY_20261214.csv'),'w',newline='',encoding='utf-8-sig') as f:
    w=csv.writer(f); w.writerow(['类别','规格','封装','制造型号','供应商料号','数量','板数','说明'])
    for (c,val,fp,mp),a in agg.items():
        w.writerow([c,val,fp,mp,a['sp'],a['qty'],len(a['boards']),a['desc']])
with open(os.path.join(OUT,'BOM_DETAIL_20261214.csv'),'w',newline='',encoding='utf-8-sig') as f:
    w=csv.writer(f); w.writerow(['类别','位号','规格','封装','制造型号','供应商料号','板'])
    for r in sorted(rows,key=lambda x:(CAT[x['cat']],x['_val'],x['board'],x['DESIGNATOR'])):
        w.writerow([r['cat'],r['DESIGNATOR'],r['_val'],r.get('FOOTPRINT',''),
                    r.get('Manufacturer Part','') or r.get('PARTTYPE',''),r.get('Supplier Part',''),r['board']])
print('器件 %d, 汇总 %d 行'%(len(rows),len(agg)))
blank=[r for r in rows if not r['_val'] or r['_val'].startswith('?')]
print('规格未填 %d'%len(blank))
for r in blank[:5]: print('  ',r['board'],r['DESIGNATOR'],r.get('PARTTYPE'),r.get('Value'))
print()
print('=== 采购清单 ===')
tot=collections.Counter()
for (c,val,fp,mp),a in agg.items(): tot[(c,val)]+=a['qty']
for (c,val),n in sorted(tot.items(),key=lambda kv:(CAT[kv[0][0]],kv[0][1])):
    print('  %-8s %-22s %5d'%(c,val,n))
