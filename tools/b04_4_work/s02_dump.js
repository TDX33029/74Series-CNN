const TARGET='927fcbdb96452313';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const pls = await eda.pcb_PrimitivePolyline.getAll();
const polys = pls.map(p=>({id:p.getState_PrimitiveId?p.getState_PrimitiveId():null, net:p.getState_Net?p.getState_Net():null, layer:p.getState_Layer?p.getState_Layer():null, polygon:p.polygon||null}));
const comps = await eda.pcb_PrimitiveComponent.getAll();
const out=[];
for (const c of comps){
  const des=c.getState_Designator();
  const rec={des, name:(c.getState_Name?c.getState_Name():''), layer:(c.getState_Layer?c.getState_Layer():null),
    x:(c.getState_X?c.getState_X():null), y:(c.getState_Y?c.getState_Y():null), rot:(c.getState_Rotation?c.getState_Rotation():null),
    id:(c.getState_PrimitiveId?c.getState_PrimitiveId():null)};
  try{
    const pins = await c.toAsync().getAllPins();
    rec.pins = (pins||[]).map(p=>({n:p.padNumber, x:p.x, y:p.y, pad:p.pad, net:p.net, layer:p.layer}));
  }catch(e){ rec.pins=null; rec.pinErr=String(e); }
  out.push(rec);
}
return JSON.stringify({polys, n:out.length, comps:out});
