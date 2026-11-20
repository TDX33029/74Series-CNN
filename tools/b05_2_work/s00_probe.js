const TARGET = '36b476940e3fda9d';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
const out = { docUuid: doc.uuid, docName: doc.name, docType: doc.documentType, ok: doc.uuid === TARGET };
const pls = await eda.pcb_PrimitivePolyline.getAll();
out.polylines = pls.map(p => ({ id: p.getState_PrimitiveId(), layer: p.getState_Layer(), polygon: (p.getState_Polygon ? p.getState_Polygon() : p.polygon) }));
const pads = await eda.pcb_PrimitivePad.getAll();
let bx = { xmin: 1e9, xmax: -1e9, ymin: 1e9, ymax: -1e9 };
for (const p of pads) { bx.xmin = Math.min(bx.xmin, p.x); bx.xmax = Math.max(bx.xmax, p.x); bx.ymin = Math.min(bx.ymin, p.y); bx.ymax = Math.max(bx.ymax, p.y); }
out.padCount = pads.length; out.padBBox = bx;
const comps = await eda.pcb_PrimitiveComponent.getAll();
out.compCount = comps.length;
out.comps = comps.map(c => ({ d: c.getState_Designator(), l: c.getState_Layer(), x: +c.getState_X().toFixed(1), y: +c.getState_Y().toFixed(1), r: c.getState_Rotation(), fp: (() => { try { return c.getState_FootprintName ? c.getState_FootprintName() : (c.footprint && c.footprint.name) || ''; } catch (e) { return ''; } })() }));
return out;
