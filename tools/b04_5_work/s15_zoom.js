const TARGET='4f27caeb9456f979';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
try { await eda.dmt_EditorControl.zoomToRegion(-100, 4050, 50, -3300); return 'zoomed'; }
catch(e){ try{ await eda.dmt_EditorControl.zoomToAllPrimitives(); return 'zoomAll'; }catch(e2){ return 'ERR '+e+' / '+e2; } }
