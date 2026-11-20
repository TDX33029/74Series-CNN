const TARGET = '1065a48992fe514e';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const pls = await eda.pcb_PrimitivePolyline.getAll();
const out = { docUuid: doc.uuid, docName: doc.name, polylines: [] };
for (const p of pls) {
  let poly = null;
  try { poly = p.getState_Polygon ? p.getState_Polygon() : p.polygon; } catch (e) {}
  out.polylines.push({ id: p.getState_PrimitiveId(), layer: p.getState_Layer(), polygon: poly });
}
const pads = await eda.pcb_PrimitivePad.getAll();
let bx = { xmin: 1e9, xmax: -1e9, ymin: 1e9, ymax: -1e9 };
for (const p of pads) { bx.xmin = Math.min(bx.xmin, p.x); bx.xmax = Math.max(bx.xmax, p.x); bx.ymin = Math.min(bx.ymin, p.y); bx.ymax = Math.max(bx.ymax, p.y); }
out.padCount = pads.length; out.padBBox = bx;
const comps = await eda.pcb_PrimitiveComponent.getAll();
out.compCount = comps.length;
out.comps = comps.map(c => ({ d: c.getState_Designator(), l: c.getState_Layer(), x: +c.getState_X().toFixed(1), y: +c.getState_Y().toFixed(1), r: c.getState_Rotation(), fp: (c.footprint && c.footprint.name) || '' }));
return out;
