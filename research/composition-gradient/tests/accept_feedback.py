from pathlib import Path
import importlib.util,json,copy,sys
r=Path(__file__).parent
sp=importlib.util.spec_from_file_location('loop',sys.argv[1]);m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m)
p=json.loads((r.parent/'inputs/pool.json').read_text());m.validate_pool(p)
def h(id,status):return {'id':id,'check':{'numerical_status':'PASS','binary_status':status}}
s=m.select_next([],p);assert s['id']=='strong'
s=m.select_next([h('strong','CONFLICT')],p);assert s['id']=='mild','mustfinishinitialcoverage'
a=[h('strong','CONFLICT'),h('mild','CONFLICT')]
s=m.select_next(a,p);assert s['id']=='middle' and s['selection_reason']=='PHYSICS_FEEDBACK_REDUCE_GRADIENT'
b=[h('strong','UNRESOLVED'),h('mild','UNRESOLVED')]
s2=m.select_next(b,p);assert s2['id']=='linear_branch' and s2['selection_reason']=='GLOBAL_EXPLORATION'
s=m.select_next(a+[h('middle','CONFLICT')],p);assert s['id']=='linear_branch' and s['selection_reason']=='GLOBAL_EXPLORATION'
assert m.select_next([h(c['id'],'UNRESOLVED') for c in p['candidates']],p) is None
assert 'selection_reason' not in p['candidates'][0]
q=copy.deepcopy(p);q['candidates'][0]['zout']=float('nan')
try:m.validate_pool(q)
except ValueError:pass
else:raise AssertionError('NaN accepted')
print('PASS: physicalstatuschangesrealchoice; initialcoverage; explorationquota; unknown; finite; purefunction')
