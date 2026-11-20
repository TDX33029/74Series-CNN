const TARGET = '1595c28f09776867';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT: wrong document ' + doc.uuid;
const des = ['U7058','U7062','U7064','U7067','U7077','U7078','U7079','U7080','U7085','U7086','U7087','U7088','U7061','U7186'];
const comps = await eda.pcb_PrimitiveComponent.getAll();
const out={};
for (const c of comps) {
  const d = String(c.getState_Designator());
  if (!des.includes(d)) continue;
  const pins = await c.toAsync().getAllPins();
  out[d] = {x:c.getState_X(), y:c.getState_Y(), r:c.getState_Rotation(), pins:pins.map(p=>({n:String(p.padNumber),x:+p.x.toFixed(2),y:+p.y.toFixed(2),pad:p.pad}))};
}
return out;
