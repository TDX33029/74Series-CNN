const TARGET='1065a48992fe514e';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const r = await eda.pcb_Drc.check(true,false,true);
const arr=Array.isArray(r)?r:[];
const clr=arr.find(k=>(k.name||'').indexOf('Clearance')>=0);
const out=[];
for (const g of (clr&&clr.list)||[]) for (const e of (g.list||[])) {
  out.push({t:e.errorObjType, o1:e.obj1, o2:e.obj2, d:e.errData&&e.errData.minDistance, pos:e.errData&&e.errData.position, rule:e.ruleName});
}
return out;
