"""Codex independent numerical/data acceptance only; no native execution."""
from pathlib import Path
import csv,json,sys,shutil,bisect,math,hashlib,io
P=Path(__file__).resolve().parent
REPO=Path('D:/Codex/downloads/subneptune-research-workflow')
sys.path.insert(0,str(REPO/'research/composition-gradient'))
import gradient_check

def check(label):
 folder=P/'results'/label;pre=P/'prepared'/label
 receipt=json.loads((folder/'receipt.json').read_text());cfg=json.loads((pre/'case.json').read_text());out=folder/'OUT.csv'
 assert receipt['exit_code']==0 and receipt['status']=='NEEDS_INDEPENDENT_CHECK'
 hf=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
 assert hf(out)==receipt['output_csv_sha256']
 assert hf(pre/'profile.csv')==receipt['input_hashes']['profile_csv']
 assert hf(pre/'thermal.csv')==receipt['input_hashes']['thermal_csv']
 with out.open(newline='') as f:r=csv.DictReader(f);fields=r.fieldnames;raw=list(r)
 assert len(fields)==13 and fields[-1]=='eos_region'
 text=io.StringIO(newline='');w=csv.DictWriter(text,fieldnames=fields[:-1]);w.writeheader();w.writerows({k:r[k] for k in fields[:-1]} for r in raw)
 view=folder/'acceptance-schema-view.csv';b=text.getvalue().encode()
 if view.exists():assert view.read_bytes()==b
 else:view.write_bytes(b)
 dest=Path(str(view)+'.meta.csv');source=Path(str(out)+'.meta.csv')
 if dest.exists():assert dest.read_bytes()==source.read_bytes()
 else:shutil.copy2(source,dest)
 common=gradient_check.check(str(view),str(pre/'profile.csv'),str(REPO/'research/allocation-search/gupta_boundary.py'))
 curve=list(csv.DictReader((pre/'thermal.csv').open()));xx=[math.log(float(v['P_bar'])) for v in curve];counts={};maxT=maxRho=maxZ=0;maxP=0
 for r in raw:
  region=r['eos_region'];counts[region]=counts.get(region,0)+1
  if region=='core':continue
  p=float(r['P_GPa'])*1e4;maxP=max(maxP,p*1e-4)
  if region=='DEEP_SAME_SOURCE_CURVE':
   x=math.log(p);assert xx[0]-1e-12<=x<=xx[-1]+1e-12;j=max(0,min(len(xx)-2,bisect.bisect_left(xx,x)-1));w=(x-xx[j])/(xx[j+1]-xx[j])
   t=(1-w)*float(curve[j]['T_K'])+w*float(curve[j+1]['T_K']);z=(1-w)*float(curve[j]['Z'])+w*float(curve[j+1]['Z']);rho=math.exp((1-w)*math.log(float(curve[j]['rho_kg_m3'])/1000)+w*math.log(float(curve[j+1]['rho_kg_m3'])/1000))
   maxT=max(maxT,abs(float(r['T_K'])/t-1));maxZ=max(maxZ,abs(float(r['Z'])-z));maxRho=max(maxRho,abs(float(r['rho_gcm3'])/rho-1))
  else:assert region=='OUTER_LEGACY' and p<=float(curve[0]['P_bar'])*(1+1e-12)
 assert maxT<=5e-5 and maxZ<=5e-5 and maxRho<=1e-7
 derived=common['derived'];gaserr=derived['global_gas_fraction']-cfg.get('target_gas_fraction',derived['global_gas_fraction'])
 rep={'id':label,'numerical_acceptance':'PASS_WITH_MODEL_LIMITATIONS','R_Earth':common['R_Earth'],'radius_inside_comparison':common['radius_inside_interval'],'derived':derived,'target_gas_fraction':cfg.get('target_gas_fraction'),'gas_budget_error':gaserr,'budget_within_1e-5':abs(gaserr)<=1e-5,'deep_T_error':maxT,'deep_rho_error':maxRho,'Z_projection_error':maxZ,'eos_region_counts':counts,'actual_volatile_base_GPa':maxP,'common_checker':common,'raw_csv_sha256':hf(out),'wall_seconds':receipt['wall_time_seconds'],'physical_equilibrium_certified':False,'thermal_note':'deep composition-coupled parameterized; legacy checker total-thermal UNKNOWN not a deep numerical failure; outer/EOSjoin/He/full transport unresolved'}
 (folder/'check.json').write_text(json.dumps(rep,indent=2),encoding='utf-8');return rep
if __name__=='__main__':
 labels=sys.argv[1:] or [f.parent.name for f in sorted((P/'results').glob('*/receipt.json')) if json.loads(f.read_text()).get('exit_code')==0]
 for label in labels:
  a=check(label);print(json.dumps({k:a[k] for k in ['id','R_Earth','gas_budget_error','budget_within_1e-5','actual_volatile_base_GPa','numerical_acceptance']}),flush=True)
