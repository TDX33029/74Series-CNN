#!/usr/bin/env python3
"""合成"布局 dump"：把阶段1的原始 dump(_board.json) 与规划产物(layout.json) 合并，
生成可直接喂给 check_all_overlap.py / simulate.py 的新布局 dump。

原理：每个器件的焊盘按 (新中心 − 旧中心) 纯平移(rot 不变时)；若 rot 改变则按
      R(Δ) 旋转焊盘偏移(y向下坐标系)。pad 自身 rot 也随之 +Δ。
      outline / allPads 中的焊盘按原始坐标匹配后同步平移。板框原样保留。

用法: python make_layout_dump.py <board.json> <layout.json> <out_dump.json>
  layout.json: {"<des>":{"x":..,"y":..,"rot":..,"layer":..}, ...}
输出退出码: 0=成功(含rot变化提示), 2=layout缺器件
"""
import json,sys,math

def rotate(dx,dy,deg):
    t=math.radians(deg)
    # y 向下坐标系的旋转矩阵
    return (dx*math.cos(t)+dy*math.sin(t), -dx*math.sin(t)+dy*math.cos(t))

def main():
    board=json.load(open(sys.argv[1],encoding='utf-8'))
    layout=json.load(open(sys.argv[2],encoding='utf-8'))
    outf=sys.argv[3]
    rot_changed=[]
    # 原始焊盘坐标 -> (新x, 新y, Δrot, 原pad rot)，用于同步顶层 allPads
    xf={}
    # 不在 layout.json 中的器件 = 固定对象(LED/Q/R/J/板框)保持原坐标，不算错误
    for c in board['comps']:
        des=c['des']
        if des not in layout:
            continue
        v=layout[des]
        nx,ny=float(v['x']),float(v['y'])
        nrot=float(v.get('rot',c.get('rot',0)))
        dx,dy=nx-c['x'],ny-c['y']
        delta=nrot-float(c.get('rot',0))
        for p in c.get('pins',[]):
            ox0,oy0=round(p['x'],2),round(p['y'],2)   # 变换前原始坐标
            ox,oy=p['x']-c['x'],p['y']-c['y']
            prot=float(p.get('rot',p.get('rotation',0)))  # 原 pad 自身 rot
            if abs(delta)>0.01:
                # 注意: rotate() 的方向与 EDA setState_Rotation 实际旋转方向相反,
                # 必须用 -delta 才能与 apply_xy.py 落地后的真实焊盘位置一致(2026-11-21 B06-3教训)
                rx,ry=rotate(ox,oy,-delta)
                p['x']=round(nx+rx,2);p['y']=round(ny+ry,2)
            else:
                p['x']=round(p['x']+dx,2);p['y']=round(p['y']+dy,2)
            p['rot']=round(prot+delta,2)
            p['rotation']=round(prot+delta,2)
            xf[(ox0,oy0)]=(p['x'],p['y'],delta,prot)
        if abs(delta)>0.01:rot_changed.append(des)
        c['x']=nx;c['y']=ny;c['rot']=nrot;c['layer']=v.get('layer',c.get('layer',1))
        if c.get('bbox'):
            b=c['bbox']
            c['bbox']={'minX':round(b['minX']+dx,2),'minY':round(b['minY']+dy,2),
                       'maxX':round(b['maxX']+dx,2),'maxY':round(b['maxY']+dy,2)}
    # 顶层 allPads 无 des 字段，按原始坐标匹配同步平移（固定对象的焊盘匹配不上，原样保留）
    for ap in board.get('allPads',[]):
        key=(round(ap['x'],2),round(ap['y'],2))
        if key in xf:
            nx,ny,delta,prot=xf[key]
            ap['x']=nx;ap['y']=ny
            ap['rot']=round(prot+delta,2)
    json.dump(board,open(outf,'w',encoding='utf-8'),ensure_ascii=False)
    print(f'wrote {outf}: comps={len(board["comps"])}, layout_entries={len(layout)} '
          f'(未列出的器件保持原坐标)')
    if rot_changed:print(f'注意: 以下器件 rot 变化(焊盘及其rot已按R(Δ)旋转): {rot_changed}')

if __name__=='__main__':main()
