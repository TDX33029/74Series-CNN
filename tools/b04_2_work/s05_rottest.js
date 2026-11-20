const TARGET = '1595c28f09776867';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT: wrong document ' + doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const c = comps.find(k => k.getState_Designator() === 'U7049');
const a = c.toAsync();
a.setState_X(381.3); a.setState_Y(-500); a.setState_Rotation(90);
await a.done();
const pins = await a.getAllPins();
let x0=1e9,x1=-1e9,y0=1e9,y1=-1e9;
for (const p of pins){x0=Math.min(x0,p.x);x1=Math.max(x1,p.x);y0=Math.min(y0,p.y);y1=Math.max(y1,p.y);}
return {x:c.getState_X(),y:c.getState_Y(),r:c.getState_Rotation(),bbox:{x0,x1,y0,y1},pins:pins.slice(0,4).map(p=>({n:p.padNumber,x:p.x,y:p.y,pad:p.pad}))};
