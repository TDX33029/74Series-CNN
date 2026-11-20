const TARGET = '36b476940e3fda9d';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const pls = await eda.pcb_PrimitivePolyline.getAll();
const comps = await eda.pcb_PrimitiveComponent.getAll();
const j = comps.find(c => c.getState_Designator() === 'J20402');
const texts = await eda.pcb_PrimitiveString.getAll();
const vias = await eda.pcb_PrimitiveVia.getAll();
return {
  outlineCount: pls.length,
  outline: pls.map(p => ({ id: p.getState_PrimitiveId(), layer: p.getState_Layer(), poly: (p.getState_Polygon ? p.getState_Polygon() : p.polygon) })),
  header: j ? { x: j.getState_X(), y: j.getState_Y(), rot: j.getState_Rotation(), layer: j.getState_Layer() } : null,
  comps: comps.length, texts: texts.length, vias: vias.length,
  layers: comps.reduce((m, c) => { const l = c.getState_Layer(); m[l] = (m[l] || 0) + 1; return m; }, {})
};
