const TARGET='4f27caeb9456f979';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const plan = [['U14012', 3148, -1090.037], ['U14013', 3148, -1775.044], ['U7001', 425, -405.041], ['U7002', 827, -545.003], ['U7017', 425, -1190.1], ['U7019', 2735, -1050.069], ['U7022', 2333, -2155.126], ['U7111', 3148, -405.018], ['U7132', 1381, -725.004], ['U7133', 1381, -2110.026], ['U7134', 827, -1530.046], ['U7135', 827, -2515.089], ['U7136', 1935, -565.034], ['U7137', 1935, -1450.091], ['U7138', 1935, -2235.162], ['U7139', 2735, -365.02], ['U7140', 425, -1975.119], ['U7141', 2735, -1735.129], ['U7142', 425, -2760.16], ['U7143', 2735, -2420.168], ['U7144', 3148, -2460.086], ['U7145', 2333, -1420.072], ['U7148', 2333, -535.027]];
let done=0, missing=[], placed=[];
for (const [des,x,y] of plan){
  const c = comps.find(k=>k.getState_Designator()===des);
  if(!c){ missing.push(des); continue; }
  const a=c.toAsync(); a.setState_X(x); a.setState_Y(y); a.setState_Rotation(90); await a.done(); done++;
  placed.push(des);
}
return JSON.stringify({placed:done, missing});
