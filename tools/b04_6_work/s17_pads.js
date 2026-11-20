const TARGET='8895b32d49c2124b';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const out=[];
for (const c of comps){
  const des=c.getState_Designator();
  const pins=await c.toAsync().getAllPins();
  out.push({des,layer:c.getState_Layer(),x:c.getState_X(),y:c.getState_Y(),rot:c.getState_Rotation(),
    pins:(pins||[]).map(p=>({n:p.padNumber,x:p.x,y:p.y,pad:p.pad,lay:p.layer}))});
}
return JSON.stringify(out);
