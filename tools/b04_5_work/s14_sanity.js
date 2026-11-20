const TARGET='4f27caeb9456f979';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const out=[];
for (const c of comps){
  const des=c.getState_Designator();
  const rec={des, layer:c.getState_Layer(), x:c.getState_X(), y:c.getState_Y(), rot:c.getState_Rotation()};
  const pins=await c.toAsync().getAllPins();
  rec.pins=(pins||[]).map(p=>({n:p.padNumber,x:p.x,y:p.y,pad:p.pad,layer:p.layer,prot:p.rotation}));
  out.push(rec);
}
return JSON.stringify(out);
