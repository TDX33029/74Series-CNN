import json,math,collections,sys
sys.path.insert(0,r".work_conn_20261213/plan")
import router24 as R
net='/B04_S07_CONV1/C1_A0_1'
ends=R.NETS[net]
print("ends:",ends)
ownpads=[(e["x"],e["y"]) for e in ends]
# test via_pad_clear at bad via location under exempt variants
vx,vy=3562.5,-3262.5
for ea,eb in zip(ends,ends[1:]):
    ex={(ea["x"],ea["y"]),(eb["x"],eb["y"])}
    print("edge",ea["conn"],eb["conn"],"clear=",R.via_pad_clear(vx,vy,net,ex,ownpads))
    for (px,py) in ownpads:
        d=math.hypot(vx-px,vy-py)
        if d<80: print("   ownpad dist",round(d,2),(px,py),"exempt?",(px,py) in ex)
# what does pad_clear give (track rule)?
print("pad_clear at via:",R.pad_clear(vx,vy,net,set()))
# grid cell of via
print("cell:",R.gx(vx),R.gy(vy),"center:",R.cx(R.gx(vx)),R.cy(R.gy(vy)))
# nearest pad overall
best=None
for rec in R.PADPTR:
    d=math.hypot(vx-rec[0],vy-rec[1])
    if best is None or d<best[0]: best=(d,rec)
print("nearest pad:",best)
