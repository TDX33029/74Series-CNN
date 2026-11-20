const TARGET='1065a48992fe514e';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const r = await eda.pcb_Drc.check(true,false,true);
const arr = Array.isArray(r)?r:[];
return arr.map(c=>({name:c.name, keys:Object.keys(c), listLen:(c.list||[]).length,
  groups:(c.list||[]).map(g=>({name:g.name, keys:Object.keys(g), n:(g.list||[]).length, sample:(g.list||[])[0]?{keys:Object.keys(g.list[0]), obj1:g.list[0].obj1, obj2:g.list[0].obj2, err:g.list[0].errData&&g.list[0].errData.minDistance} : null}))}));
