import sys,json,time
sys.path.insert(0,r".work_conn_20261213/plan")
import router4 as R
for net in ("CLK","RESULT_VALID","/B04_S07_CONV1/C1_A2_D1"):
    t0=time.time()
    ends=[{"conn":e["conn"],"x":e["x"],"y":e["y"]} for e in R.NETS[net]]
    segs,vias=R.route_net(net,ends,6)
    print(net,None if segs is None else len(segs),"vias",None if vias is None else len(vias),"t",round(time.time()-t0,1))
