import json, os
boards = [
 ("B05A-1_POOL1", r".work_b05r_route_20261202/B05/B05A-1_POOL1_PCB_65990a1f.json"),
 ("B07A-1_POOL2", r".work_b05r_route_20261202/B07/B07A-1_POOL2_PCB_90c8649c.json"),
 ("B08A-1_FC1", r".work_b05r_route_20261202/B08/B08A-1_FC1_PCB_17506e5b.json"),
 ("B09A-12_FC2", r".work_b05r_route_20261202/B09/B09A-12_FC2_PCB_b23c9915.json"),
 ("B10A-1_ARGMAX", r".work_b05r_route_20261202/B10/B10A-1_ARGMAX_PCB_1311d710.json"),
 ("B10A-2_ARGMAX", r".work_b05r_route_20261202/B10/B10A-2_ARGMAX_PCB_2857cc1a.json"),
 ("B10A-3_ARGMAX", r".work_b05r_route_20261202/B10/B10A-3_ARGMAX_PCB_b3e6eecc.json"),
]
root=r"D:\Document\tempPrj\74Series-CNN"
for name,rel in boards:
 p=os.path.join(root,rel)
 if not os.path.exists(p):
  print("MISSING",p); continue
 d=json.load(open(p,encoding='utf-8'))
 print("\n==",name,"components",len(d['components']))
 for c in d['components']:
  if c['designator'].startswith('J'):
   print(" ",c['designator'],"layer",c['layer'],"anchor",round(c['x'],3),round(c['y'],3),"bboxctr",round((c['bbox']['minX']+c['bbox']['maxX'])/2,3),round((c['bbox']['minY']+c['bbox']['maxY'])/2,3),"rot",c.get('rotation'),"pads",len(c.get('pads',[])))
   sig=[(pp['padNumber'],pp.get('net')) for pp in c.get('pads',[]) if pp.get('net') and not str(pp.get('net')).upper().startswith('SPARE')]
   print("    nets:",json.dumps(sig,ensure_ascii=False)[:2000])
