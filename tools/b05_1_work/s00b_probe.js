const TARGET = 'dac4249e06312b35';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const comps = await eda.pcb_PrimitiveComponent.getAll();
const c = comps.find(k => k.getState_Designator() === 'U5001') || comps[0];
const out = { des: c.getState_Designator() };
for (const k of ['name', 'footprint', 'device', 'component', 'manufacturer', 'supplier', 'otherProperty', 'pads', 'uniqueId']) {
  try {
    const v = c[k];
    out[k] = (v && typeof v === 'object') ? JSON.stringify(v).slice(0, 400) : v;
  } catch (e) { out[k] = 'ERR:' + e.message; }
}
// list des + footprint for all
out.all = comps.map(x => ({ d: x.getState_Designator(), f: String(x.footprint || ''), n: String(x.name || '') }));
return out;
