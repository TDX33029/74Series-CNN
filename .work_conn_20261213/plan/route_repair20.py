import json,sys,time,math
sys.path.insert(0,r".work_conn_20261213/plan")
import router20 as R
plan=json.load(open(r".work_conn_20261213/plan/plan_final_v18.json",encoding="utf-8"))
by={e["net"]:e for e in plan}
BAD=['/B03_S04_MEMORIES/DEC_EN','/B03_S04_MEMORIES/DIR_SEL','/B03_S04_MEMORIES/MADDR0','/B03_S04_MEMORIES/MADDR14','/B03_S04_MEMORIES/MADDR4','/B03_S04_MEMORIES/MADDR6','/B03_S04_MEMORIES/MEM_D3','/B03_S04_MEMORIES/MSEL0','/B03_S04_MEMORIES/MSEL2','/B03_S04_MEMORIES/NOT_MSEL3','/B03_S04_MEMORIES/POOL1_READ_OE','/B03_S04_MEMORIES/READ_DIR','/B04_S07_CONV1/C1_A0_1','/B04_S07_CONV1/C1_A0_3','/B04_S07_CONV1/C1_A0_5','/B04_S07_CONV1/C1_A0_6','/B04_S07_CONV1/C1_A0_7','/B04_S07_CONV1/C1_A1_5','/B04_S07_CONV1/C1_A2_2','/B04_S07_CONV1/C1_BM14','/B04_S07_CONV1/C1_B_LAT_D1','/B04_S07_CONV1/C1_B_LAT_D3','/B04_S07_CONV1/C1_CNT_RESET_N','/B04_S07_CONV1/C1_KX1','/B04_S07_CONV1/C1_KY5_C0','/B04_S07_CONV1/C1_MX1_1','/B04_S07_CONV1/C1_MX1_3','/B04_S07_CONV1/C1_OUT_BUF_N','/B04_S07_CONV1/C1_OUT_STB','/B04_S07_CONV1/C1_OX0','/B04_S07_CONV1/C1_P3_10','/B04_S07_CONV1/C1_P4_10','/B04_S07_CONV1/C1_P4_14','/B04_S07_CONV1/C1_P4_8','/B04_S07_CONV1/C1_S12_13','/B04_S07_CONV1/C1_S12_15','/B04_S07_CONV1/C1_S12_8','/B04_S07_CONV1/C1_SP_LAST_LO_N','/B04_S13_REQUANT_C1/C1_RQ_NEG_N','/B11_S11_BUSFABRIC/FC_REG0','/B12_S10_TOP_IO/NOT_LOAD_EN','ARGMAX_BUSY_N','C1_ACC31','C1_MEM_WE','DONE','ERROR_CODE0','LEDPWR_A','LOAD_DATA1','MODEL_DONE_N','MODEL_READY','POOL2_BUSY_N']
badset=set(BAD)
# occupy all non-affected routed nets
def occupy_entry(e):
    for ln in e["lines"]:
        x1,y1,x2,y2,lay=ln["X1"],ln["Y1"],ln["X2"],ln["Y2"],ln["Layer"]
        n=int(max(abs(x2-x1),abs(y2-y1),1)//R.STEP)+1
        for i in range(n+1):
            R.occupy(R.gx(x1+(x2-x1)*i/max(n,1)),R.gy(y1+(y2-y1)*i/max(n,1)),lay,e["net"])
    for vx,vy in e["vias"]:
        R.via_cells[(R.gx(vx),R.gy(vy))]=e["net"]
for e in plan:
    if e["failed"] or e["net"] in badset: continue
    occupy_entry(e)
print("base occupied, rerouting",len(BAD),flush=True)
still=[]
for net in BAD:
    ends=R.NETS.get(net)
    if not ends: still.append(net); print("no ends",net,flush=True); continue
    segs,vias=R.route_net(net,ends)
    if segs is None:
        still.append(net); print("STILL FAIL",net,flush=True); continue
    w=10 if net in ("GND","+5V","+VLED") else 6
    by[net]={"net":net,"width":w,"lines":[{"Layer":l,"X1":a,"Y1":b,"X2":c,"Y2":d} for l,a,b,c,d in segs],"vias":[[x,y] for x,y in vias],"failed":False}
    print("repaired",net,"segs",len(segs),"vias",len(vias),flush=True)
# nets that failed reroute: leave failed=True (no copper) -> user F2 list
for net in still:
    by[net]={"net":net,"width":6,"lines":[],"vias":[],"failed":True}
json.dump(list(by.values()),open(r".work_conn_20261213/plan/plan_repair20_raw.json","w",encoding="utf-8"))
print("STILL:",len(still),still,flush=True)
print("routed:",sum(1 for e in by.values() if not e["failed"]),"failed:",sum(1 for e in by.values() if e["failed"]),flush=True)
