const TARGET = '63e51bbf27830514';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT: wrong document ' + doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {};
for (const c of comps) byDes[String(c.getState_Designator())] = c;
const out = {};
for (const des of ['U7068','U7081','U7065','U7112']) {
  const c = byDes[des];
  const a = c.toAsync();
  a.setState_X(1000); a.setState_Y(-2000); a.setState_Rotation(90); a.setState_Layer(1);
  await a.done();
  const pins = await c.toAsync().getAllPins();
  out[des] = {x:c.getState_X(), y:c.getState_Y(), r:c.getState_Rotation(),
    pins: pins.map(p=>({n:String(p.padNumber), x:p.x, y:p.y, pad:p.pad}))};
}
return out;
