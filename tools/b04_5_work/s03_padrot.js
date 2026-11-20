const TARGET='4f27caeb9456f979';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
function snap(c){ const pins=c.pins||[]; return pins.slice(0,4).map(p=>({n:p.padNumber,layer:p.layer,rot:p.rotation,pad:p.pad,x:p.x,y:p.y})); }
const comps = await eda.pcb_PrimitiveComponent.getAll();
const c = comps.find(k=>k.getState_Designator()==='U14012');
const before = snap(c);
const a=c.toAsync(); a.setState_Rotation(90); await a.done();
const comps2 = await eda.pcb_PrimitiveComponent.getAll();
const c2 = comps2.find(k=>k.getState_Designator()==='U14012');
const after = snap(c2);
// bbox of the chip's pads via getAllPins
const pins = await c2.toAsync().getAllPins();
let x0=1e9,x1=-1e9,y0=1e9,y1=-1e9;
for(const p of pins){ x0=Math.min(x0,p.x);x1=Math.max(x1,p.x);y0=Math.min(y0,p.y);y1=Math.max(y1,p.y); }
// restore
const c3 = (await eda.pcb_PrimitiveComponent.getAll()).find(k=>k.getState_Designator()==='U14012');
const a2=c3.toAsync(); a2.setState_Rotation(0); await a2.done();
return JSON.stringify({before, after, padCenterSpan:[[x0,x1],[y0,y1]], cx:c2.getState_X(), cy:c2.getState_Y()});
