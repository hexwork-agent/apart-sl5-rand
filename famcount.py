import json, collections
c = json.load(open('/opt/data/workspace/scratch/s270_apart/data/controls.json'))
fam = collections.Counter(x['family'] for x in c)
print(len(c), dict(fam))
print([x['id'] for x in c if 'sr' in x['family'].lower() or x['id'].lower().startswith('sr')])
