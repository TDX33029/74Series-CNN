const TARGET='1065a48992fe514e';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const comps = await eda.pcb_PrimitiveComponent.getAll();
const out={};
for (const des of ['U8084','U8091','U8066','U8072','U8095']) {
  const c=comps.find(k=>k.getState_Designator()===des);
  const pins=await c.toAsync().getAllPins();
  out[des]={x:c.getState_X(),y:c.getState_Y(),r:c.getState_Rotation(),
    pins:pins.map(p=>({n:p.padNumber,x:+p.x.toFixed(2),y:+p.y.toFixed(2),pad:p.pad}))};
}
return out;
