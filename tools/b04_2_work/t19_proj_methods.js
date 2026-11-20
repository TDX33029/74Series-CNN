const p = eda.dmt_Project;
const proto = Object.getOwnPropertyNames(Object.getPrototypeOf(p));
let own=[]; try{own=Object.keys(p);}catch(e){}
return {proto, own};
