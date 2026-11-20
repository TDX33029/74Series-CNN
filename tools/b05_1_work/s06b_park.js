const TARGET = 'dac4249e06312b35';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const comps = await eda.pcb_PrimitiveComponent.getAll();
const park = [['Q20001', -6000, -4000], ['R5019', -6200, -4000], ['LED_ADC1', -6400, -4000]];
for (const [des, x, y] of park) {
  const c = comps.find(k => k.getState_Designator() === des);
  if (!c) continue;
  const a = c.toAsync(); a.setState_X(x); a.setState_Y(y); await a.done();
}
return 'parked';
