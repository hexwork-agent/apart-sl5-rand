import json
vectors = json.load(open("/opt/data/workspace/scratch/s270_apart/data/vectors.json"))
v8 = next(v for v in vectors if v["id"] == "V08")
d = v8["description"]
i = d.lower().find("mimikatz")
print("CONTEXT AROUND 'mimikatz' in V08:")
print(repr(d[max(0, i-300):i+400]))
