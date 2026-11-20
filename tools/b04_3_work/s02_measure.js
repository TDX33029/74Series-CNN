const TARGET = '63e51bbf27830514';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT: wrong document ' + doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const out = { chips: [], header: null, passives: [] };
let hx0=1e9,hx1=-1e9,hy0=1e9,hy1=-1e9,hn=0;
for (const c of comps) {
  const des = String(c.getState_Designator());
  if (des.startsWith('J')) {
    const pins = await c.toAsync().getAllPins();
    hn += pins.length;
    for (const p of pins) { hx0=Math.min(hx0,p.x); hx1=Math.max(hx1,p.x); hy0=Math.min(hy0,p.y); hy1=Math.max(hy1,p.y); }
    out.header = {d:des, x:c.getState_X(), y:c.getState_Y(), r:c.getState_Rotation(), n:pins.length,
      pads: pins.map(p=>({n:String(p.padNumber),x:p.x,y:p.y,pad:p.pad,net:p.net}))};
    out.headerBBox = {x0:hx0,x1:hx1,y0:hy0,y1:hy1,n:hn};
    continue;
  }
  if (!des.startsWith('U')) continue;
  const pins = await c.toAsync().getAllPins();
  let x0=1e9,x1=-1e9,y0=1e9,y1=-1e9;
  const shapes = {};
  for (const p of pins) {
    x0=Math.min(x0,p.x); x1=Math.max(x1,p.x); y0=Math.min(y0,p.y); y1=Math.max(y1,p.y);
    const k = JSON.stringify(p.pad); shapes[k]=(shapes[k]||0)+1;
  }
  out.chips.push({d:des, x:c.getState_X(), y:c.getState_Y(), r:c.getState_Rotation(), l:c.getState_Layer(),
    n:pins.length, padX0:x0,padX1:x1,padY0:y0,padY1:y1, shapes,
    sample: pins.slice(0,4).map(p=>({num:p.padNumber,x:p.x,y:p.y,pad:p.pad,net:p.net}))});
}
return out;
