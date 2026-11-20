const TARGET='4f27caeb9456f979';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const pls = await eda.pcb_PrimitivePolyline.getAll();
const polys = pls.map(p=>({layer:p.getState_Layer?p.getState_Layer():null, polygon:p.polygon||null}));
const comps = await eda.pcb_PrimitiveComponent.getAll();
const j = comps.find(c=>c.getState_Designator().startsWith('J'));
const jpins = await j.toAsync().getAllPins();
const r = await eda.pcb_Drc.check(true,false,true);
const arr = Array.isArray(r)?r:[];
const drc = arr.map(c=>({name:c.name, n:(c.list||[]).reduce((s,sub)=>s+((sub.list&&sub.list.length)||0),0)}));
return JSON.stringify({polys, jx:j.getState_X(), jy:j.getState_Y(), jrot:j.getState_Rotation(),
  jrange:{xmin:Math.min(...jpins.map(p=>p.x)),xmax:Math.max(...jpins.map(p=>p.x)),
          ymin:Math.min(...jpins.map(p=>p.y)),ymax:Math.max(...jpins.map(p=>p.y)),n:jpins.length},
  ncomp:comps.length, drc});
