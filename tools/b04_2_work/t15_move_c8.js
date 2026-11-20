const TARGET = '1595c28f09776867';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT: wrong document ' + doc.uuid;
const plan = [['U7086',3584.6,-500],['U7087',3584.6,-1300],['U7088',3584.6,-2100]];
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {};
for (const c of comps) byDes[String(c.getState_Designator())]=c;
for (const [des,x,y] of plan) {
  const c = byDes[des]; if(!c) continue;
  const a = c.toAsync(); a.setState_X(x); a.setState_Y(y); a.setState_Rotation(90); a.setState_Layer(1); await a.done();
}
return plan.map(([d])=>({d,x:byDes[d].getState_X(),y:byDes[d].getState_Y()}));
