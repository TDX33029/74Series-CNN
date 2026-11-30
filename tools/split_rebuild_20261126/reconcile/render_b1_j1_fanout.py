from PIL import Image, ImageDraw, ImageFont
import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, '.work', 'auth')
DOCS = os.path.join(ROOT, 'docs')
plan = json.load(open(os.path.join(AUTH, 'b1_route_plan.json'), encoding='utf-8'))['nets']
j1pads = {}
for n in plan:
    if n['class'] == 'J1_SIGNAL':
        for p in n['pins']:
            if p['ref'] == 'J1':
                j1pads[int(p['pad'])] = (p['x'], p['y'], n['net'], n['planned_layer_name'], n['j1_pin'])
# crop region
X0, Y0, X1, Y1 = -40, 450, 420, 2050
S = 3.0
M = 55
img_w = int((X1-X0)*S) + 2*M
img_h = int((Y1-Y0)*S) + 2*M + 40
img = Image.new('RGB', (img_w, img_h), 'white')
draw = ImageDraw.Draw(img, 'RGBA')
font_path = r'C:\Windows\Fonts\msyh.ttc'
fs = ImageFont.truetype(font_path, 12)
fm = ImageFont.truetype(font_path, 16)
fb = ImageFont.truetype(font_path, 20)

def tx(x): return M + (x-X0)*S
def ty(y): return M + 35 + (Y1-y)*S

draw.text((M, 10), 'B04R_CONV1-1 J1 fanout detail (signal pins 11–40)', font=fb, fill=(20,20,20))
# board left edge
draw.line([(tx(0),ty(0)),(tx(0),ty(1964.2))], fill=(0,0,0), width=2)
# J1 body
draw.rectangle([tx(5),ty(3164.2),tx(210),ty(64.2)], outline=(120,0,140), width=2, fill=(240,220,245,80))
draw.text((tx(12), ty(380)), 'J1\n64P\npower pins\n1–10', font=fm, fill=(80,0,90))
# pad rows
for pin, (x,y,net,layer,j1pin) in sorted(j1pads.items()):
    if pin > 40: continue
    color = (0,120,0) if pin % 2 else (200,100,0)
    draw.ellipse([tx(x-32), ty(y+32), tx(x+32), ty(y-32)], outline=color, width=2, fill=(255,255,255,220))
    if pin % 5 == 0 or pin in (11,40):
        draw.text((tx(x+38), ty(y+8)), str(pin), font=fs, fill=(20,20,20))
# group lanes
groups = [('A 11–16 L15', 11,16, (40,80,200)), ('B 17–22 L16',17,22,(0,140,150)), ('C 23–28 L17',23,28,(160,80,0)), ('D 29–34 L18',29,34,(120,0,120)), ('E 35–39 L1',35,39,(200,0,0))]
for label,lo,hi,c in groups:
    ys = [j1pads[p][1] for p in range(lo,hi+1) if p in j1pads]
    if not ys: continue
    for i,xlane in enumerate([220,232,244,256,268,280][:len(ys)]):
        pass
    draw.line([(tx(220),ty(max(ys)+60)),(tx(220),ty(min(ys)-60))], fill=(c[0],c[1],c[2],90), width=1)
    draw.text((tx(300), ty(max(ys)+25)), label, font=fs, fill=c)
# example paths
# odd pin 11 y=564.2 direct
y = j1pads[11][1]
draw.line([(tx(155),ty(y)),(tx(220),ty(y))], fill=(0,150,0), width=3)
draw.text((tx(222),ty(y+12)), 'odd: direct', font=fs, fill=(0,120,0))
# even pin 12 y=564.2: y+50 to 614.2
y = j1pads[12][1]
draw.line([(tx(55),ty(y)),(tx(105),ty(y+50))], fill=(210,100,0), width=3)
draw.line([(tx(105),ty(y+50)),(tx(280),ty(y+50))], fill=(210,100,0), width=3)
draw.line([(tx(280),ty(y+50)),(tx(280),ty(y-100))], fill=(210,100,0), width=2)
draw.text((tx(108),ty(y+65)), 'even: y+50', font=fs, fill=(180,80,0))
# lane explanation
draw.text((M, img_h-30), '奇脚 x=155 直接出线；偶脚 x=55 先 45° 到 (105,y+50)，再水平到各自 x-lane；J1 与 IC 都是 TH，可直接下内层，0 via。', font=fs, fill=(50,50,50))
img.save(os.path.join(DOCS, 'B04R_B1_J1_FANOUT.png'))
print(os.path.join(DOCS, 'B04R_B1_J1_FANOUT.png'), img.size)
