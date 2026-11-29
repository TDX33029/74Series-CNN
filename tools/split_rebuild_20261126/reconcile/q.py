import sys, json
sys.path.insert(0, r"D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\reconcile")
import br

code = r"""
var ids=await eda.sch_PrimitiveComponent.getAllPrimitiveId();
var out=[];
for(var id of (ids||[])){
  var c=await eda.sch_PrimitiveComponent.get(id);
  out.push({id:id, t:c?c.getState_ComponentType():'NULL', d:c?c.getState_Designator():''});
}
return out;
"""
print(json.dumps(br.ex(code, attempts=1, timeout=30), ensure_ascii=False))
