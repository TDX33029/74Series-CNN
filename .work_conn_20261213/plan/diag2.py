import json,math,sys
sys.path.insert(0,r".work_conn_20261213/plan")
import livecheck as LC
plan=json.load(open(r".work_conn_20261213/plan/plan_v5.json",encoding="utf-8"))
by={e["net"]:e for e in plan}
for net in ("RESULT_VALID","CLK"):
    e=by[net]; others=LC.index_others(plan,net)
    errs=LC.check_net(e,others)
    print(net,"errs:",len(errs),errs[:8])
    # locate first violating segment vs pad
    for ln in e["lines"]:
        x1,y1,x2,y2,lay=ln["X1"],ln["Y1"],ln["X2"],ln["Y2"],ln["Layer"]
        for rec in LC.PADS:
            if rec[1]==net: continue
            if lay not in LC.pad_layers(rec[0]): continue
            d=LC.seg_pt(x1,y1,x2,y2,rec[2],rec[3])-rec[4]-e["width"]/2
            if d<10:
                print(f"  seg L{lay} ({x1},{y1})->({x2},{y2}) vs {rec[0]} net={rec[1]} pad({rec[2]},{rec[3]}) d={d:.1f}")
                break
        else: continue
        break
