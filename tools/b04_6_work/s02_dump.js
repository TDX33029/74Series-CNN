const TARGET='8895b32d49c2124b';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const pls = await eda.pcb_PrimitivePolyline.getAll();
const polys = pls.map(p=>({id:p.getState_PrimitiveId?p.getState_PrimitiveId():null, net:p.getState_Net?p.getState_Net():null, layer:p.getState_Layer?p.getState_Layer():null, polygon:p.polygon||null}));
const comps = await eda.pcb_PrimitiveComponent.getAll();
const out=[];
for (const c of comps){
  const rec={des:c.getState_Designator(), name:(c.getState_Name?c.getState_Name():''),
    layer:(c.getState_Layer?c.getState_Layer():null),
    x:c.getState_X(), y:c.getState_Y(), rot:c.getState_Rotation(),
    id:(c.getState_PrimitiveId?c.getState_PrimitiveId():null)};
  try{
    const pins = await c.toAsync().getAllPins();
    rec.pins = (pins||[]).map(p=>({n:p.padNumber, x:p.x, y:p.y, pad:p.pad, net:p.net, layer:p.layer,
      prot:p.rotation, ptype:p.padType, hole:p.hole, metal:p.metallization}));
  }catch(e){ rec.pins=null; rec.err=String(e); }
  out.push(rec);
}
return JSON.stringify({polys, n:out.length, comps:out});
