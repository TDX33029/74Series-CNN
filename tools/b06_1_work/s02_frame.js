const TARGET = '1065a48992fe514e';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const pls = await eda.pcb_PrimitivePolyline.getAll();
const out = { frames: [] };
for (const p of pls) {
  const rec = { id: p.getState_PrimitiveId(), layer: p.getState_Layer() };
  try { rec.x = p.getState_X(); rec.y = p.getState_Y(); } catch (e) { rec.xyErr = String(e); }
  try { rec.polygon = p.getState_Polygon(); } catch (e) { rec.polyErr = String(e); }
  try { const bb = await eda.pcb_Primitive.getPrimitivesBBox([p]); rec.bbox = bb; } catch (e) { rec.bboxErr = String(e); }
  out.frames.push(rec);
}
// header pads
const comps = await eda.pcb_PrimitiveComponent.getAll();
const j = comps.find(c => c.getState_Designator() === 'J20501');
const jp = await j.toAsync().getAllPins();
out.headerPads = (jp || []).map(p => ({ n: p.padNumber, x: +p.x.toFixed(2), y: +p.y.toFixed(2), pad: p.pad, net: p.net }));
out.headerX = j.getState_X(); out.headerY = j.getState_Y(); out.headerRot = j.getState_Rotation();
return out;
