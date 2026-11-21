#!/usr/bin/env python3
"""把仿真中的丝印外框渲染成 PNG 预览，直观对比布局。"""
import json,sys,re
from PIL import Image,ImageDraw,ImageFont

def body_dims(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp)
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4) if m else (None,None)
def pad_extent(c):
    xs=[];ys=[]
    for p in c['pins']:
        pa=p.get('pad') or [];r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        xs+=[p['x']-r,p['x']+r];ys+=[p['y']-r,p['y']+r]
    return (max(xs)-min(xs),max(ys)-min(ys)) if xs else (0,0)

def main():
    dump=json.load(open(sys.argv[1],encoding='utf-8'));layout=json.load(open(sys.argv[2],encoding='utf-8'))
    outf=sys.argv[3];mode=sys.argv[4] if len(sys.argv)>4 else 'silk'
    comps={c['des']:c for c in dump['comps']}
    sc=0.5;W=int(3937*sc)+60;H=int(3228*sc)+60
    img=Image.new('RGB',(W,H),(13,17,23));d=ImageDraw.Draw(img)
    try:font=ImageFont.truetype('arial.ttf',11)
    except:font=ImageFont.load_default()
    def tx(x):return int(30+x*sc)
    def ty(y):return int(30+(-y)*sc)
    d.rectangle([tx(0),ty(0),tx(3937),ty(-3228)],outline=(80,90,100),width=2)
    # J + LED
    for c in dump['comps']:
        if c['des'].startswith(('J','LED')):
            b=c['bbox']
            d.rectangle([tx(b['minX']),ty(b['maxY']),tx(b['maxX']),ty(b['minY'])],fill=(90,55,25),outline=(240,136,62))
    olap=0
    rects={}
    for des,v in layout.items():
        c=comps[des];b=c['bbox'];pw,ph=pad_extent(c);bl,bw=body_dims(c['fp'])
        if mode=='silk':w,h=(b['maxX']-b['minX'],b['maxY']-b['minY'])
        elif mode=='body':w,h=(bw,bl)
        else:w,h=(pw,max(ph,bl or 0))
        if v['rot']==0:w,h=h,w
        r=[tx(v['x']-w/2),ty(v['y']+h/2),tx(v['x']+w/2),ty(v['y']-h/2)]
        rects[des]=r
        # collision color
        red=False
        for od,orr in rects.items():
            if od==des:continue
            if r[0]<orr[2] and orr[0]<r[2] and r[1]<orr[3] and orr[1]<r[3]:red=True;break
        if red:olap+=1
        d.rectangle(r,fill=(120,30,30) if red else (31,58,95),outline=(88,166,255))
        d.text(((r[0]+r[2])//2,(r[1]+r[3])//2),des.replace('U','U'),fill=(255,255,255),font=font,anchor='mm')
    img.save(outf)
    print(f'{outf}: mode={mode} 重叠芯片数={olap}')
if __name__=='__main__':main()
