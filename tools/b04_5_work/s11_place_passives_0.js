const TARGET='4f27caeb9456f979';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const plan = [['LEDP1', 3847.0, -3146.0, 0, 1], ['LED_BUSY', 3847.0, -3076.0, 0, 1], ['LED_MAC_EN', 3847.0, -2954.0, 0, 1], ['LED_MEM_STAT_ACK', 3847.0, -2832.0, 0, 1], ['LED_MEM_STAT_BUSY', 3847.0, -2710.0, 0, 1], ['LED_MEM_STAT_NCE', 3847.0, -2588.0, 0, 1], ['LED_MEM_STAT_NOE', 3847.0, -2466.0, 0, 1], ['LED_REQ_BUSY', 3847.0, -2344.0, 0, 1], ['LED_REQ_DONE', 3847.0, -2222.0, 0, 1], ['LED_REQ_START_N', 3847.0, -2100.0, 0, 1], ['LED_RQ_BUSY1', 3847.0, -1978.0, 0, 1], ['LED_ACC12', 3847.0, -1908.0, 0, 1], ['LED_ACC16', 3847.0, -1786.0, 0, 1], ['LED_DATA7', 3847.0, -1664.0, 0, 1], ['LED_KXKY_LAST', 3847.0, -1542.0, 0, 1], ['LED_KX_LAST', 3847.0, -1420.0, 0, 1], ['LED_LANE_LAST', 3847.0, -1298.0, 0, 1], ['LED_OC_LAST', 3847.0, -1176.0, 0, 1], ['LED_OC_LAST_LO_N', 3847.0, -1054.0, 0, 1], ['LED_PAD_LAST', 3847.0, -932.0, 0, 1], ['LED_POINT_LAST', 3847.0, -810.0, 0, 1], ['RP1', 3469.25, -3146.0, 90, 2]];
let done=0, missing=[];
for (const [des,x,y,rot,layer] of plan){
  const c=comps.find(k=>k.getState_Designator()===des);
  if(!c){missing.push(des);continue;}
  const a=c.toAsync(); a.setState_X(x); a.setState_Y(y); a.setState_Rotation(rot); a.setState_Layer(layer); await a.done(); done++;
}
return JSON.stringify({placed:done, missing});
