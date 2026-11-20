const out = {};
const dump = (obj, name) => { const ks = []; for (const k in obj) if (typeof obj[k] === 'function' && /zoom|fit|select|focus|view/i.test(k)) ks.push(k); out[name] = ks; };
for (const n of ['pcb_EditorControl', 'dmt_EditorControl', 'pcb_SelectControl', 'dmt_SelectControl', 'pcb_Document', 'dmt_ViewControl']) {
  try { if (eda[n]) dump(eda[n], n); else out[n] = 'missing'; } catch (e) { out[n] = 'ERR ' + e.message; }
}
out.allPcbKeys = Object.keys(eda).filter(k => /pcb_/.test(k)).slice(0, 200);
return out;
