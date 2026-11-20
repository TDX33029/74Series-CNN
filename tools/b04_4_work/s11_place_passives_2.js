const TARGET='927fcbdb96452313';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const plan = [["R4037", 3620.75, -1246.0, 90, 2], ["R4038", 3469.25, -1246.0, 90, 2], ["LED_C1_SP_LAST", 3847.0, -1124.0, 0, 1], ["Q4014", 3545.0, -1124.0, 90, 2], ["R4023", 3620.75, -1124.0, 90, 2], ["R4024", 3469.25, -1124.0, 90, 2], ["LED_C1_SP_LAST_HI_N", 3847.0, -1002.0, 0, 1], ["Q4015", 3545.0, -1002.0, 90, 2], ["R4025", 3620.75, -1002.0, 90, 2], ["R4026", 3469.25, -1002.0, 90, 2], ["LED_C1_SP_LAST_LO_N", 3847.0, -880.0, 0, 1], ["Q4016", 3545.0, -880.0, 90, 2], ["R4027", 3620.75, -880.0, 90, 2], ["R4028", 3469.25, -880.0, 90, 2], ["LED_DATA2", 3847.0, -688.0, 0, 1], ["Q4003", 3545.0, -688.0, 90, 2], ["R4005", 3620.75, -688.0, 90, 2], ["R4006", 3469.25, -688.0, 90, 2], ["LED_DATA3", 3847.0, -566.0, 0, 1], ["Q4004", 3545.0, -566.0, 90, 2], ["R4007", 3620.75, -566.0, 90, 2], ["R4008", 3469.25, -566.0, 90, 2]];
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
