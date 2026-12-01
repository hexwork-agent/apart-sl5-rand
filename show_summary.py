import json
s = json.load(open('/opt/data/workspace/scratch/s270_apart/out/SMOKE1/metrics/summary.json'))
print(json.dumps({k: s[k] for k in ('models', 'n_cells', 'consensus_threshold',
                                    'cross_model_mean_jaccard', 'span_faithfulness_passB')}, indent=1))
for m, d in s['per_model'].items():
    print(m, {k: d[k] for k in d if k != 'per_vector'})
