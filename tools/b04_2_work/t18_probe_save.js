const keys = Object.keys(eda).filter(k=>k.toLowerCase().includes('project')||k.toLowerCase().includes('editor')||k.toLowerCase().includes('dmt'));
const proj = eda.dmt_Project ? Object.getOwnPropertyNames(Object.getPrototypeOf(eda.dmt_Project)).filter(k=>k.startsWith('save')||k.startsWith('Save')||k.includes('save')) : [];
return {keys, proj};
