from PIL import Image, ImageDraw, ImageFont
import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, '.work', 'auth')
DOCS = os.path.join(ROOT, 'docs')
dump = json.load(open(os.path.join(AUTH, 'b1_dump_final.json'), encoding='utf-8'))
W, H = 3937.008, 3228.3465
SCALE = 0.26
MARGIN = 70
img_w = int(W * SCALE) + 2 * MARGIN
img_h = int(H * SCALE) + 2 * MARGIN + 50
img = Image.new('RGB', (img_w, img_h), 'white')
draw = ImageDraw.Draw(img, 'RGBA')
font_path = r'C:\Windows\Fonts\msyh.ttc'
font_small = ImageFont.truetype(font_path, 13)
font_mid = ImageFont.truetype(font_path, 17)
font_big = ImageFont.truetype(font_path, 22)

def tx(x):
    return MARGIN + x * SCALE

def ty(y):
    return MARGIN + 45 + (H - y) * SCALE

def rect(b, color, width=1, fill=None):
    draw.rectangle([tx(b['minX']), ty(b['maxY']), tx(b['maxX']), ty(b['minY'])], outline=color, width=width, fill=fill)

# title
draw.text((MARGIN, 12), 'B04R_CONV1-1  (Board1) Routing Plan — layer zones & placement', font=font_big, fill=(20, 20, 20))
# board
draw.rectangle([tx(0), ty(H), tx(W), ty(0)], outline=(0, 0, 0), width=2, fill=(248, 248, 248))

# zones
def zone(x0, y0, x1, y1, color, label, label_xy):
    draw.rectangle([tx(x0), ty(y1), tx(x1), ty(y0)], fill=color, outline=(120, 120, 120), width=1)
    draw.text(label_xy, label, font=font_small, fill=(60, 60, 60))

zone(210, 500, 320, 2050, (255, 245, 160, 90), 'J1 fanout\n5 layers', (tx(218), ty(1980)))
zone(3000, 120, 3895, 2600, (200, 245, 200, 80), 'LED local / L2', (tx(3060), ty(2500)))
zone(3350, 150, 3435, 2580, (255, 220, 160, 120), 'Rbase vias', (tx(3354), ty(2550)))
# horizontal trunk bands
for y0, y1, label in [(1000, 1120, 'H trunk A'), (1540, 1660, 'H trunk B'), (1980, 2100, 'H trunk C'), (2440, 2560, 'H trunk D')]:
    draw.rectangle([tx(330), ty(y1), tx(2960), ty(y0)], fill=(190, 225, 255, 55), outline=(150, 180, 220), width=1)
    draw.text((tx(2380), ty(y1 + 30)), label, font=font_small, fill=(40, 70, 120))

# components
for c in dump['components']:
    if c['designator'] == 'J1':
        color, fill = (100, 0, 120), (225, 190, 240, 160)
    elif c['designator'].startswith('LED'):
        color, fill = (0, 130, 60), (170, 235, 170, 150)
    elif c['layer'] == 2:
        color, fill = (190, 90, 0), (250, 220, 180, 120)
    else:
        color, fill = (30, 70, 160), (205, 220, 250, 110)
    rect(c['bbox'], color, 1, fill)
    if c['designator'].startswith('U') or c['designator'] == 'J1':
        cx = (tx(c['bbox']['minX']) + tx(c['bbox']['maxX'])) / 2
        cy = (ty(c['bbox']['minY']) + ty(c['bbox']['maxY'])) / 2
        label = c['designator']
        bbox = draw.textbbox((0, 0), label, font=font_small)
        draw.text((cx - (bbox[2]-bbox[0])/2, cy - 6), label, font=font_small, fill=(20, 20, 20))

# J1 label
draw.text((tx(15), ty(2000)), 'J1\n64P', font=font_mid, fill=(80, 0, 90))

# legend
lx, ly = MARGIN, img_h - 30
draw.text((lx, ly), '蓝=正面 IC/器件   橙=背面驱动   绿=LED   J1 左侧   黄=J1 扇出   蓝带=内层水平主干   浅绿=LED 本地 L2', font=font_small, fill=(60,60,60))

img.save(os.path.join(DOCS, 'B04R_B1_ROUTE_MAP.png'))
print(os.path.join(DOCS, 'B04R_B1_ROUTE_MAP.png'), img.size)
