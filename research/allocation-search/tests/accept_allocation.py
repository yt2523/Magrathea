import importlib.util,sys,random,math,json
from pathlib import Path
spec=importlib.util.spec_from_file_location('scan',sys.argv[1]);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
r=random.Random(732);n=0
for i in range(2000):
 f=r.uniform(.21,.95);w=r.uniform(.001,1-f-.00001);g=1-f-w;z=r.uniform(.00001,.99999);e=r.random()
 a=m.allocation(f,w,g,z,e);d=a['layer_fractions'];mix=d['mixed'];pw=d['pure_water'];pg=d['pure_gas']
 assert min(pw,pg,mix)>=-1e-14
 assert abs(sum(d.values())-1)<1e-12
 assert abs(pw+z*mix-w)<1e-12 and abs(pg+(1-z)*mix-g)<1e-12
 assert abs(a['qWater']*w-z*mix)<1e-12 and abs(a['qGas']*g-(1-z)*mix)<1e-12
 n+=1
for z in [.01,.5,.9,.9957197888429162]:
 a=m.allocation(.2991,.6979,.003,z,0);assert a['qWater']==a['qGas']==0;n+=1
z=.6979/.7009;a=m.allocation(.2991,.6979,.003,z,1);assert abs(a['qWater']-1)<1e-12 and abs(a['qGas']-1)<1e-12;n+=1
for idx,val in [(0,float('nan')),(1,-.1),(2,0),(3,0),(3,1),(4,-.1),(4,1.1)]:
 a=[.2991,.6979,.003,.8,.5];a[idx]=val
 try:m.allocation(*a)
 except ValueError:n+=1
 else:raise AssertionError(('invalid accepted',idx,val))
print(json.dumps({'arithmetic_assertion_groups':n,'status':'PASS','scope':'INDEPENDENT MASS BOOKKEEPING ONLY; no planet runs'}))
