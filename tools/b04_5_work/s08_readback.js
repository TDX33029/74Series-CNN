const TARGET='4f27caeb9456f979';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const out=comps.filter(c=>c.getState_Designator().startsWith('U')).map(c=>({des:c.getState_Designator(),x:Math.round(c.getState_X()*1000)/1000,y:Math.round(c.getState_Y()*1000)/1000,rot:c.getState_Rotation(),layer:c.getState_Layer()}));
return JSON.stringify(out);
