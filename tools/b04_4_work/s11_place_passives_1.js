const TARGET='927fcbdb96452313';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const plan = [["LED_C1_MAC_EN", 3847.0, -2100.0, 0, 1], ["Q4007", 3545.0, -2100.0, 90, 2], ["R3", 3620.75, -2100.0, 90, 2], ["R4011", 3469.25, -2100.0, 90, 2], ["LED_C1_OX_LAST", 3847.0, -1978.0, 0, 1], ["Q4009", 3545.0, -1978.0, 90, 2], ["R4013", 3620.75, -1978.0, 90, 2], ["R4014", 3469.25, -1978.0, 90, 2], ["LED_C1_OX_LAST_LO_N", 3847.0, -1856.0, 0, 1], ["Q4008", 3545.0, -1856.0, 90, 2], ["R4012", 3620.75, -1856.0, 90, 2], ["R4", 3469.25, -1856.0, 90, 2], ["LED_C1_OX_PE_N", 3847.0, -1734.0, 0, 1], ["Q4019", 3545.0, -1734.0, 90, 2], ["R4033", 3620.75, -1734.0, 90, 2], ["R4034", 3469.25, -1734.0, 90, 2], ["LED_C1_OY_EN", 3847.0, -1612.0, 0, 1], ["Q4020", 3545.0, -1612.0, 90, 2], ["R4035", 3620.75, -1612.0, 90, 2], ["R4036", 3469.25, -1612.0, 90, 2], ["LED_C1_OY_LAST", 3847.0, -1490.0, 0, 1], ["Q4010", 3545.0, -1490.0, 90, 2], ["R4015", 3620.75, -1490.0, 90, 2], ["R4016", 3469.25, -1490.0, 90, 2], ["LED_C1_OY_LAST_LO_N", 3847.0, -1368.0, 0, 1], ["Q4011", 3545.0, -1368.0, 90, 2], ["R4017", 3620.75, -1368.0, 90, 2], ["R4018", 3469.25, -1368.0, 90, 2], ["LED_C1_OY_PE_N", 3847.0, -1246.0, 0, 1], ["Q4021", 3545.0, -1246.0, 90, 2]];
let done=0, missing=[];
for (const [des,x,y,rot,layer] of plan){
  const c=comps.find(k=>k.getState_Designator()===des);
  if(!c){missing.push(des);continue;}
  const a=c.toAsync(); a.setState_X(x); a.setState_Y(y); a.setState_Rotation(rot); a.setState_Layer(layer); await a.done(); done++;
}
// restore U7004 chip position (test move)
const u=comps.find(k=>k.getState_Designator()==='U7004');
if(u){const a=u.toAsync(); a.setState_X(385); a.setState_Y(-1185.58); a.setState_Rotation(90); await a.done();}
return JSON.stringify({placed:done, missing});
