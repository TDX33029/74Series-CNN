const TARGET = 'dac4249e06312b35';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const pls = await eda.pcb_PrimitivePolyline.getAll();
const comps = await eda.pcb_PrimitiveComponent.getAll();
const hdr = comps.find(c => c.getState_Designator() === 'J20401');
const pads = await eda.pcb_PrimitivePad.getAll();
let xmin = 1e9, xmax = -1e9, ymin = 1e9, ymax = -1e9;
for (const p of pads) { xmin = Math.min(xmin, p.x); xmax = Math.max(xmax, p.x); ymin = Math.min(ymin, p.y); ymax = Math.max(ymax, p.y); }
return {
  polylines: pls.map(p => ({ layer: p.getState_Layer(), polygon: p.polygon || (p.getState_Polygon && p.getState_Polygon()) })),
  header: hdr ? { x: hdr.getState_X(), y: hdr.getState_Y(), rot: hdr.getState_Rotation(), layer: hdr.getState_Layer(), des: hdr.getState_Designator() } : null,
  compCount: comps.length,
  padCount: pads.length,
  padBBox: { xmin, xmax, ymin, ymax }
};
