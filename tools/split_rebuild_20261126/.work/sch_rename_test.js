const r=await eda.dmt_Schematic.modifySchematicPageName('4984fd3aa8200a53','B06A-1_CONV2');
const s=await eda.dmt_Schematic.modifySchematicName('20d5fa5837c6d561','B06A-1_CONV2_SCH');
return JSON.stringify({page:r,schematic:s});
