const TARGET = 'dac4249e06312b35';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };

const out = { docUuid: doc.uuid, docType: doc.documentType };

// board outline
const pls = await eda.pcb_PrimitivePolyline.getAll();
out.polylines = pls.map(p => ({ id: p.getState_PrimitiveId(), layer: p.getState_Layer(), polygon: p.getState_Polygon ? p.getState_Polygon() : p.polygon }));

// pads (global) for bbox
const pads = await eda.pcb_PrimitivePad.getAll();
let bx = { xmin: 1e9, xmax: -1e9, ymin: 1e9, ymax: -1e9 };
for (const p of pads) {
  bx.xmin = Math.min(bx.xmin, p.x); bx.xmax = Math.max(bx.xmax, p.x);
  bx.ymin = Math.min(bx.ymin, p.y); bx.ymax = Math.max(bx.ymax, p.y);
}
out.padCount = pads.length;
out.padBBox = bx;

// components
const comps = await eda.pcb_PrimitiveComponent.getAll();
out.compCount = comps.length;
out.comps = comps.map(c => {
  let bbox = null;
  try { bbox = eda.pcb_Primitive.getPrimitivesBBox([c]); } catch (e) { bbox = 'ERR:' + e.message; }
  return {
    des: c.getState_Designator(),
    name: c.getState_Name(),
    layer: c.getState_Layer(),
    x: c.getState_X(), y: c.getState_Y(), rot: c.getState_Rotation(),
    dev: (() => { try { return c.getState_DeviceName ? c.getState_DeviceName() : null; } catch (e) { return null; } })(),
    fp: (() => { try { return c.getState_FootprintName ? c.getState_FootprintName() : null; } catch (e) { return null; } })(),
    bbox: bbox
  };
});
return out;
