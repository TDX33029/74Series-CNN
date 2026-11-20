const TARGET = '1595c28f09776867';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT: wrong document ' + doc.uuid;
const plan = [
 ['U7049',381.3,-500],['U7052',381.3,-1500],['U7053',381.3,-2500],
 ['U7054',756.9,-550],['U7059',756.9,-1550],['U7060',756.9,-2550],
 ['U7051',1115.1,-400],['U7055',1115.1,-1200],['U7056',1115.1,-2000],['U7057',1115.1,-2800],
 ['U7058',1475.9,-400],['U7061',1475.9,-1200],['U7062',1475.9,-2000],['U7063',1475.9,-2800],
 ['U7077',1998.9,-750],['U7078',1998.9,-2150],
 ['U7079',2690.1,-800],['U7080',2690.1,-2200],
 ['U7064',3220.2,-450],['U7067',3220.2,-1250],['U7085',3220.2,-2050],['U7186',3220.2,-2800],
 ['U7086',3586.6,-500],['U7087',3586.6,-1300],['U7088',3586.6,-2100]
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
