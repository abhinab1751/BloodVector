"""Run from the site root with Node and bloodvector==0.1.0 installed."""
import subprocess, json, tempfile, math
from bloodvector import BloodVector
cases=subprocess.check_output(['node','tests/cases.mjs'],text=True).splitlines()
assert len(cases)==120
with tempfile.TemporaryDirectory() as folder, BloodVector(folder) as db:
    for i,line in enumerate(cases):
        case=json.loads(line)
        rows=case['rows']
        c=f'docs{i}'
        db.create_collection(c,dimension=len(rows[0]))
        for j,v in enumerate(rows[:-1]):
            db.insert(c,f'{j:02d}',v)
        if case['ef']:
            db.build_hnsw(c,m=4,ef_construction=24,seed=42)
        results=db.search(c,rows[-1],top_k=case['k'],ef_search=case['ef'] or None)
        for actual,expected in zip(case['hits'],results,strict=True):
            assert actual['index']==int(expected.record_id) and math.isclose(actual['distance'],expected.distance,abs_tol=1e-10), (i,actual,expected)
print('120 native vs Wasm searches passed')
