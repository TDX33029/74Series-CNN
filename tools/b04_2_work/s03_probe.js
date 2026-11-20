const TARGET = '1595c28f09776867';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT: wrong document ' + doc.uuid;
const out = {};
const pls = await eda.pcb_PrimitivePolyline.getAll();
const pl = pls[0];
out.plKeys = Object.getOwnPropertyNames(Object.getPrototypeOf(pl)).filter(k=>k.indexOf('get')>=0 || k.indexOf('State')>=0);
out.polygon = pl.polygon;
try { out.plBB = await eda.pcb_Primitive.getPrimitivesBBox([pl]); } catch(e) { out.plBBErr = String(e); }
// header pins
const comps = await eda.pcb_PrimitiveComponent.getAll();
const j = comps.find(c=>c.getState_Designator()==='J20302');
const ja = j.toAsync();
const jp = await ja.getAllPins();
let jx0=1e9,jx1=-1e9,jy0=1e9,jy1=-1e9;
for (const p of jp){ jx0=Math.min(jx0,p.x); jx1=Math.max(jx1,p.x); jy0=Math.min(jy0,p.y); jy1=Math.max(jy1,p.y); }
out.header = {n:jp.length, bbox:{x0:jx0,x1:jx1,y0:jy0,y1:jy1}, sample:jp.slice(0,6).map(p=>({n:p.padNumber,x:p.x,y:p.y,pad:p.pad,net:p.net}))};
// LED sample
const led = comps.find(c=>c.getState_Designator()==='LED_DATA0');
const la = led.toAsync(); const lp = await la.getAllPins();
out.led = {d:'LED_DATA0', x:led.getState_X(), y:led.getState_Y(), r:led.getState_Rotation(), l:led.getState_Layer(), pins: lp.map(p=>({n:p.padNumber,x:p.x,y:p.y,pad:p.pad,net:p.net}))};
// R sample and Q
const r1 = comps.find(c=>String(c.getState_Designator()).startsWith('R'));
const ra = r1.toAsync(); const rp = await ra.getAllPins();
out.r = {d:r1.getState_Designator(), x:r1.getState_X(), y:r1.getState_Y(), r:r1.getState_Rotation(), l:r1.getState_Layer(), pins: rp.map(p=>({n:p.padNumber,x:p.x,y:p.y,pad:p.pad,net:p.net}))};
const q1 = comps.find(c=>String(c.getState_Designator()).startsWith('Q'));
const qa = q1.toAsync(); const qp = await qa.getAllPins();
out.q = {d:q1.getState_Designator(), x:q1.getState_X(), y:q1.getState_Y(), r:q1.getState_Rotation(), l:q1.getState_Layer(), pins: qp.map(p=>({n:p.padNumber,x:p.x,y:p.y,pad:p.pad,net:p.net}))};
const rp1 = comps.find(c=>String(c.getState_Designator()).startsWith('RP'));
if (rp1){ const rpa=rp1.toAsync(); const rpp=await rpa.getAllPins(); out.rp={d:rp1.getState_Designator(),x:rp1.getState_X(),y:rp1.getState_Y(),r:rp1.getState_Rotation(),l:rp1.getState_Layer(),pins:rpp.map(p=>({n:p.padNumber,x:p.x,y:p.y,pad:p.pad,net:p.net}))}; }
return out;
