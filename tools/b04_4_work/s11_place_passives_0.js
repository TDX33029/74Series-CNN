const TARGET='927fcbdb96452313';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const plan = [["LEDP1", 3847.0, -3146.0, 0, 1], ["RP1", 3469.25, -3146.0, 90, 2], ["LED_C1_KX_LAST", 3847.0, -2954.0, 0, 1], ["Q4012", 3545.0, -2954.0, 90, 2], ["R4019", 3620.75, -2954.0, 90, 2], ["R4020", 3469.25, -2954.0, 90, 2], ["LED_C1_KX_LAST_LO_N", 3847.0, -2832.0, 0, 1], ["Q4005", 3545.0, -2832.0, 90, 2], ["R4009", 3620.75, -2832.0, 90, 2], ["R1", 3469.25, -2832.0, 90, 2], ["LED_C1_KX_PE_N", 3847.0, -2710.0, 0, 1], ["Q4017", 3545.0, -2710.0, 90, 2], ["R4029", 3620.75, -2710.0, 90, 2], ["R4030", 3469.25, -2710.0, 90, 2], ["LED_C1_KY_EN", 3847.0, -2588.0, 0, 1], ["Q4022", 3545.0, -2588.0, 90, 2], ["R4039", 3620.75, -2588.0, 90, 2], ["R4040", 3469.25, -2588.0, 90, 2], ["LED_C1_KY_LAST", 3847.0, -2466.0, 0, 1], ["Q4013", 3545.0, -2466.0, 90, 2], ["R4021", 3620.75, -2466.0, 90, 2], ["R4022", 3469.25, -2466.0, 90, 2], ["LED_C1_KY_LAST_LO_N", 3847.0, -2344.0, 0, 1], ["Q4006", 3545.0, -2344.0, 90, 2], ["R4010", 3620.75, -2344.0, 90, 2], ["R2", 3469.25, -2344.0, 90, 2], ["LED_C1_KY_PE_N", 3847.0, -2222.0, 0, 1], ["Q4018", 3545.0, -2222.0, 90, 2], ["R4031", 3620.75, -2222.0, 90, 2], ["R4032", 3469.25, -2222.0, 90, 2]];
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
