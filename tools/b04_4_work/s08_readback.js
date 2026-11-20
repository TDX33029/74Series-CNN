const TARGET='927fcbdb96452313';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const out=[];
for (const c of comps){
  out.push({des:c.getState_Designator(), x:Math.round(c.getState_X()*1000)/1000, y:Math.round(c.getState_Y()*1000)/1000,
            rot:c.getState_Rotation(), layer:c.getState_Layer()});
}
return JSON.stringify(out);
