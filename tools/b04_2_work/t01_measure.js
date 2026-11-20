const TARGET = '1595c28f09776867';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT: wrong document ' + doc.uuid;
const poly = await eda.pcb_PrimitivePolyline.getAll();
const polys = poly.map(p => ({id:p.getState_PrimitiveId(), layer:p.getState_Layer(), poly:p.getState_Polygon()}));
const comps = await eda.pcb_PrimitiveComponent.getAll();
const out = [];
for (const c of comps) {
  const des = c.getState_Designator();
  const rec = {d: des, x: c.getState_X(), y: c.getState_Y(), r: c.getState_Rotation(), l: c.getState_Layer()};
  out.push(rec);
}
// classify
const cls = {};
for (const o of out) {
  const pre = String(o.d).replace(/[0-9].*$/, '');
  cls[pre] = (cls[pre]||0)+1;
}
// pad bbox for each chip U*
const chips = [];
for (const c of comps) {
  const des = String(c.getState_Designator());
  if (!des.startsWith('U')) continue;
  const a = c.toAsync();
  const pins = await a.getAllPins();
  let x0=1e9,x1=-1e9,y0=1e9,y1=-1e9;
  const shapes = {};
  for (const p of pins) {
    x0=Math.min(x0,p.x); x1=Math.max(x1,p.x); y0=Math.min(y0,p.y); y1=Math.max(y1,p.y);
    const k = JSON.stringify(p.pad); shapes[k]=(shapes[k]||0)+1;
  }
  chips.push({d:des, x:c.getState_X(), y:c.getState_Y(), r:c.getState_Rotation(), l:c.getState_Layer(),
    n:pins.length, padX0:x0, padX1:x1, padY0:y0, padY1:y1, shapes});
}
// header bbox
let hx0=1e9,hx1=-1e9,hy0=1e9,hy1=-1e9, hn=0;
for (const c of comps) {
  if (!String(c.getState_Designator()).startsWith('J')) continue;
  const pins = await c.toAsync().getAllPins();
  hn += pins.length;
  for (const p of pins) { hx0=Math.min(hx0,p.x); hx1=Math.max(hx1,p.x); hy0=Math.min(hy0,p.y); hy1=Math.max(hy1,p.y); }
}
return {polys, total: out.length, cls, chips, header:{n:hn, x0:hx0,x1:hx1,y0:hy0,y1:hy1}};
