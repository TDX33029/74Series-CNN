
let setResult=null, setErr=null;
try { setResult = await eda.pcb_Layer.setTheNumberOfCopperLayers(4); } catch(e){ setErr=String(e); }
const layers = await eda.pcb_Layer.getAllLayers();
const signal = (layers||[]).filter(l=>l.type==='SIGNAL').map(l=>({id:l.id,name:l.name,layerStatus:l.layerStatus}));
return JSON.stringify({setResult, setErr, signalCount:signal.length, signal});
