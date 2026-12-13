import sys,time,json
sys.path.insert(0,r".work_conn_20261213/plan")
import router7 as R, livecheck as LC
# probe nets one by one on EMPTY board, then check true clearance of each against pads only
for net in ("RESULT_VALID","CLK","/B04_S07_CONV1/C1_A2_D1","ADDR13"):
    R.occ=[set() for _ in range(R.NL)]
    t0=time.time()
    segs,vias=R.route_net(net,R.NETS[net])
    if segs is None: print(net,"FAIL"); continue
    entry={"net":net,"width":6,"lines":[{"Layer":l,"X1":a,"Y1":b,"X2":c,"Y2":e} for l,a,b,c,e in segs],"vias":[[x,y] for x,y in vias],"failed":False}
    errs=LC.check_net(entry,{})
    print(net,"segs",len(segs),"pad-errs(empty board):",len(errs),errs[:3],"t",round(time.time()-t0,1))
