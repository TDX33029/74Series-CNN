const TARGET='4f27caeb9456f979';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const c = comps.find(k=>k.getState_Designator()==='U14012');
let res={};
for (const rot of [0,90]){
  const cc=(await eda.pcb_PrimitiveComponent.getAll()).find(k=>k.getState_Designator()==='U14012');
  const a=cc.toAsync(); a.setState_Rotation(rot); await a.done();
  const c2=(await eda.pcb_PrimitiveComponent.getAll()).find(k=>k.getState_Designator()==='U14012');
  const pins=await c2.toAsync().getAllPins();
  const p=pins[1]; // pad 2 oval
  let bb=null, err=null;
  try{ bb = await eda.pcb_Primitive.getPrimitivesBBox([p]); }catch(e){ err=String(e); }
  res['rot'+rot]={pad:{n:p.padNumber,rot:p.rotation,pad:p.pad,x:p.x,y:p.y}, bb, err};
}
const cx=(await eda.pcb_PrimitiveComponent.getAll()).find(k=>k.getState_Designator()==='U14012');
const a2=cx.toAsync(); a2.setState_Rotation(0); await a2.done();
return JSON.stringify(res);
