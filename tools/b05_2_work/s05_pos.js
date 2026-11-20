const TARGET = '36b476940e3fda9d';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const comps = await eda.pcb_PrimitiveComponent.getAll();
return comps.filter(c => c.getState_Designator().startsWith('U')).map(c => ({ d: c.getState_Designator(), x: +c.getState_X().toFixed(2), y: +c.getState_Y().toFixed(2), r: c.getState_Rotation(), l: c.getState_Layer() }));
