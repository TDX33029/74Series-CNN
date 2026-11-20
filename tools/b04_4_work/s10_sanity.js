const TARGET='927fcbdb96452313';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const c=comps.find(k=>k.getState_Designator()==='U7004');
const a=c.toAsync(); a.setState_X(390); a.setState_Y(-410); await a.done();
// also test Q pitch 112
const q=comps.find(k=>k.getState_Designator()==='Q4005');
const a2=q.toAsync(); a2.setState_X(3548); a2.setState_Y(-3058); a2.setState_Rotation(90); a2.setState_Layer(2); await a2.done();
return 'moved';
