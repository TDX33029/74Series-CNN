import sys, os
sys.path.insert(0, os.path.dirname(__file__))
import br, json

s = sys.argv[1]
code = """
var si = await eda.dmt_Schematic.getSchematicInfo("%s");
return {info:si};
""" % s
print(json.dumps(br.ex(code, attempts=2, timeout=180), ensure_ascii=False)[:2000])
