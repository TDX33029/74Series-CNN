import sys, os
sys.path.insert(0, os.path.dirname(__file__))
import br, json

pcb = sys.argv[1]
sch = sys.argv[2]
name = sys.argv[3]
code = """
var pr = await eda.dmt_Pcb.modifyPcbName("%s", "%s-PCB");
var sr = await eda.dmt_Schematic.modifySchematicName("%s", "%s-SCH");
var pi = await eda.dmt_Pcb.getPcbInfo("%s");
var si = await eda.dmt_Schematic.getSchematicInfo("%s");
return {pcb:pr,sch:sr,pcbName:pi&&pi.name,schName:si&&si.name};
""" % (pcb, name, sch, name, pcb, sch)
print(br.ex(code, attempts=2, timeout=180))
