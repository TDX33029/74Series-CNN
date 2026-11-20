const TARGET = '1595c28f09776867';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT: wrong document ' + doc.uuid;
const plan = [
 ['U7049',381.3,-500],['U7052',381.3,-1500],['U7053',381.3,-2500],
 ['U7054',756.9,-550],['U7059',756.9,-1550],['U7060',756.9,-2550],
 ['U7051',1117.1,-400],['U7055',1117.1,-1200],['U7056',1117.1,-2000],['U7057',1117.1,-2800],
 ['U7058',1476.9,-400],['U7061',1476.9,-1200],['U7062',1476.9,-2000],['U7063',1476.9,-2800],
 ['U7077',1998.9,-750],['U7078',1998.9,-2150],
 ['U7079',2692.1,-800],['U7080',2692.1,-2200],
 ['U7064',3221.2,-450],['U7067',3221.2,-1250],['U7085',3221.2,-2050],['U7186',3221.2,-2800],
 ['U7086',3585.1,-500],['U7087',3585.1,-1300],['U7088',3585.1,-2100]
];
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {};
for (const c of comps) byDes[String(c.getState_Designator())]=c;
const missing=[];
for (const [des,x,y] of plan) {
  const c = byDes[des];
  if (!c) { missing.push(des); continue; }
  const a = c.toAsync();
  a.setState_X(x); a.setState_Y(y); a.setState_Rotation(90); a.setState_Layer(1);
  await a.done();
}
const rb=plan.map(([des])=>({d:des,x:+byDes[des].getState_X().toFixed(2),y:+byDes[des].getState_Y().toFixed(2),r:byDes[des].getState_Rotation(),l:byDes[des].getState_Layer()}));
return {placed:plan.length, missing, rb};
