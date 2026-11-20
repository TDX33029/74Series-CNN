const TARGET='8895b32d49c2124b';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const pick = ['U7016','U7146','Q1','R1','LED1'];
const before={};
for (const des of pick){
  const c=comps.find(k=>k.getState_Designator()===des);
  const a=c.toAsync();
  before[des]={x:c.getState_X(),y:c.getState_Y(),rot:c.getState_Rotation(),layer:c.getState_Layer()};
  a.setState_Rotation(c.getState_Rotation()+90); await a.done();
}
const out={};
for (const des of pick){
  const c=comps.find(k=>k.getState_Designator()===des);
  const pins=await c.toAsync().getAllPins();
  out[des]={rot:c.getState_Rotation(),pins:(pins||[]).map(p=>({n:p.padNumber,x:p.x,y:p.y,pad:p.pad,prot:p.rotation,lay:p.layer}))};
}
// restore
for (const des of pick){
  const c=comps.find(k=>k.getState_Designator()===des);
  const a=c.toAsync(); a.setState_Rotation(before[des].rot); await a.done();
}
return JSON.stringify({before,out});
