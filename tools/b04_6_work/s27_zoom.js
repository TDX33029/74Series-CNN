const TARGET='8895b32d49c2124b';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const ok = await eda.pcb_Document.zoomToBoardOutline();
return JSON.stringify({ok});
