import json, time, urllib.request, os
BRIDGE='http://127.0.0.1:49620/execute'
ROOT=r'D:\Document\tempPrj\74Series-CNN'
OUT=os.path.join(ROOT,'work/SYSTEM_VERIFY_20261204/connector_pads_B11_B13.json')

BOARDS=[
 ('B11R_BUSFAB','1280b578b1764ed987a11a369caad9d0',[
   ('B11A-1_BUSFAB','35a06818607f44ee'),
   ('B11A-2_BUSFAB','6558f626a05775d9')]),
 ('B12R_HOSTIO','c8fb07f236fb4247a91d681f1a78a82b',[
   ('B12A-1_HOSTIO','d7df1c9a1036dc20'),
   ('B12A-2_HOSTIO','ed85f4178674b00e'),
   ('B12A-3_HOSTIO','95c756b4fa4a5e13')]),
 ('B13R_LUT','1f41cbba8b964c2b97d2969fc425e874',[
   ('B13A-1_LUT','0d686aed8482ff8e')]),
]

def exec_js(code, timeout=90):
    body=json.dumps({'code':code}).encode('utf-8')
    req=urllib.request.Request(BRIDGE,data=body,headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=timeout) as r:
        return json.loads(r.read().decode('utf-8'))

result={'generated':time.strftime('%Y-%m-%d %H:%M:%S'),'projects':{}}
for pname,puuid,pages in BOARDS:
    print('PROJECT',pname,flush=True)
    code=f"""
    const pid={json.dumps(puuid)};
    const opened=await eda.dmt_Project.openProject(pid);
    await eda.dmt_Project.waitForReady(pid,45000);
    const cur=await eda.dmt_Project.getCurrentProjectInfo();
    return {{opened,current:cur&&cur.friendlyName}};
    """
    print(exec_js(code).get('result'),flush=True)
    proj={'uuid':puuid,'boards':{}}
    for bname,pcbuuid in pages:
        print(' PCB',bname,pcbuuid,flush=True)
        code=f"""
        const du={json.dumps(pcbuuid)};
        const tab=await eda.dmt_EditorControl.openDocument(du);
        await new Promise(r=>setTimeout(r,2000));
        const comps=await eda.pcb_PrimitiveComponent.getAll();
        const js=comps.filter(c=>/^J\\d+/.test(c.getState_Designator()||''));
        const out=[];
        for(const c of js){{
          const pads=await c.getAllPins();
          out.push({{designator:c.getState_Designator(),name:c.getState_Name(),component:c.getState_Component(),
            footprint:c.getState_Footprint(),layer:c.getState_Layer(),x:c.getState_X(),y:c.getState_Y(),
            pads:pads.map(p=>({{n:p.getState_PadNumber(),net:p.getState_Net(),x:p.getState_X(),y:p.getState_Y(),layer:p.getState_Layer()}}))}});
        }}
        return {{tab,compCount:comps.length,connectors:out}};
        """
        try:
            resp=exec_js(code,timeout=120)
            if not resp.get('success'):
                proj['boards'][bname]={'error':resp}
                print('  ERROR',resp.get('error'),flush=True)
                continue
            res=resp['result']
            proj['boards'][bname]=res
            print('  comps',res.get('compCount'),'connectors',[(c['designator'],len(c['pads'])) for c in res.get('connectors',[])],flush=True)
        except Exception as e:
            proj['boards'][bname]={'error':str(e)}
            print('  EXC',e,flush=True)
    result['projects'][pname]=proj

json.dump(result,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('WROTE',OUT,flush=True)
