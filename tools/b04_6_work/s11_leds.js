const TARGET='8895b32d49c2124b';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const plan=[
['LEDP1',3847,-3146.0,0,1],
['LED_ADD_SEL0',3847,-2954.0,0,1],
['LED_ADD_SEL1',3847,-2832.0,0,1],
['LED_BUSY_N',3847,-2710.0,0,1],
['LED_CNT_RESET_N',3847,-2588.0,0,1],
['LED_MEM_STAT_DONE',3847,-2466.0,0,1],
['LED_OUT_STB',3847,-2344.0,0,1],
['LED_RQ_NEG_N',3847,-2222.0,0,1],
['LED_SP_LAST_HI_N',3847,-2100.0,0,1],
['LED_SP_LAST_LO_N',3847,-1978.0,0,1],
['LED_SP_PE_N',3847,-1856.0,0,1],
['LED_ACC31',3847,-1664.0,0,1],
['LED_DATA6',3847,-1542.0,0,1],
['LED_OUTA_C0',3847,-1420.0,0,1],
['LED_OUTA_C1',3847,-1298.0,0,1],
['LED_OUT_ADDR0',3847,-1176.0,0,1],
['LED_OUT_ADDR1',3847,-1054.0,0,1],
['LED_OUT_ADDR10',3847,-932.0,0,1],
['LED_OUT_ADDR11',3847,-810.0,0,1],
['LED_OUT_ADDR12',3847,-688.0,0,1],
['LED1',3847,-496.0,0,1]
];
const comps = await eda.pcb_PrimitiveComponent.getAll();
let done=0, missing=[];
for (const [des,x,y,rot,lay] of plan){
  const c=comps.find(k=>k.getState_Designator()===des);
  if(!c){missing.push(des);continue;}
  const a=c.toAsync();
  a.setState_X(x); a.setState_Y(y); a.setState_Rotation(rot); a.setState_Layer(lay);
  await a.done(); done++;
}
return JSON.stringify({tag:'leds',done,missing});
