from pathlib import Path
import numpy as np,json,hashlib,sys,gzip
P=Path(__file__).parent;sys.path.insert(0,str(P));import gupta_boundary as gupta
REPO=P.parents[1]
def require(v,s):
 if not bool(v):raise AssertionError(s)
def table(path):
 a=np.loadtxt(path,skiprows=1);nt=int(np.where(a[:,0]!=a[0,0])[0][0]);require(len(a)%nt==0,'native table block length');blocks=a.reshape(-1,nt,4);ps=blocks[:,0,0];ts=blocks[0,:,1];require(np.all(blocks[:,:,0]==ps[:,None]),'pressure-block identity');pp=ps.astype(np.float32).astype(float);pp[0]=ps[0];tt=ts.astype(np.float32).astype(float);rho=blocks[:,:,2]
 def value(p,t):
  require(np.all((p>=pp[0])&(p<=pp[-1])&(t>=tt[0])&(t<=tt[-1])),'independent EOS domain');i=np.clip(np.searchsorted(pp,p,side='right')-1,0,len(pp)-2);j=np.clip(np.searchsorted(tt,t,side='right')-1,0,len(tt)-2);require(np.all(blocks[i,j,1]==ts[j]) and np.all(blocks[i,j+1,1]==ts[j+1]) and np.all(blocks[i+1,j,1]==ts[j]) and np.all(blocks[i+1,j+1,1]==ts[j+1]),'every used EOS stencil has genuine common temperature coordinates');u=(p-pp[i])/(pp[i+1]-pp[i]);v=(t-tt[j])/(tt[j+1]-tt[j]);return(1-u)*((1-v)*rho[i,j]+v*rho[i,j+1])+u*((1-v)*rho[i+1,j]+v*rho[i+1,j+1])
 return value

rg=table(REPO/'tabulated/ChabrierHHe0275.txt');rw=table(REPO/'input/toi732c-test/aqua-commonaxis.txt.gz');Z=.34895/.35045;results={}
for d in sorted((P/'cases').iterdir()):
 if not (d/'model.csv.gz').exists():continue
 receipt=json.loads((d/'attempt.json').read_text());require(receipt['exit']==0,'native exit');require(receipt['binary_sha256']==json.loads((P/'manifest.json').read_text())['native_binary_sha256'],'actual final binary identity')
 require(receipt['profile_sha256']==hashlib.sha256((P/'inputs/common-tp-fine.csv').read_bytes()).hexdigest(),'recorded TP identity');require(receipt['aqua_sha256']==hashlib.sha256(gzip.decompress((REPO/'input/toi732c-test/aqua-commonaxis.txt.gz').read_bytes())).hexdigest(),'recorded AQUA identity');a=np.genfromtxt(d/'model.csv.gz',delimiter=',',names=True,dtype=None,encoding='utf8');meta={k:float(v) for k,v in np.loadtxt(d/'model.csv.meta.csv',delimiter=',',dtype=str)};tight=bool(meta['tight']);profile=P/'inputs/common-tp-fine.csv';tp=np.loadtxt(profile,delimiter=',',skiprows=1)
 numeric=[k for k in a.dtype.names if k not in ('material','phase_id')];require(all(np.isfinite(a[k]).all() for k in numeric),'finite numeric states');require(all(np.isfinite(v) for v in meta.values()),'finite metadata');require(meta['status']==0 and meta['table_rejected']==0,'status/domain rejections');require(a[0]['R_earth']==0 and a[0]['M_earth']==0,'exact center anchor');require(np.all(np.diff(a['M_earth'])>=0) and np.all(np.diff(a['R_earth'])>=0) and np.all(np.diff(a['P_GPa'])<=0),'radial ordering');require(np.all(a['P_GPa']>0)&np.all(a['rho_gcm3']>0)&np.all(a['T_K']>0),'positive states');require(abs(a[-1]['M_earth']/8.04-1)<1e-10 and abs(a[-1]['P_GPa']/1e-5-1)<1e-12 and a[-1]['T_K']==350,'surface boundary');require(abs(a[-1]['R_earth']/meta['R_Earth']-1)<1e-14,'radius anchor');
 for key,frac in [('Fe_mass',.2991),('H2O_mass',.6979),('HHe_mass',.003)]:require(abs(meta[key]/(8.04*frac)-1)<1e-10,'species budget '+key)
 residuals={}
 for c in 'RPT':
  x,y=meta['fit_'+c+'i'],meta['fit_'+c+'o'];require(x>0 and y>0,'positive raw fit');v=abs((x-y)/(x+y));require(v<=meta['fit_eps_rel'],'raw fit residual '+c);residuals[c]=v
 require(meta['fit_mass']/(8.04*5.9722e27)<.2991,'fit point stays inside Fe')
 allowed={'core':{'Fe_hcp','Fe_liquid','Fe_liquid2'},'water':{'H2O_AQUA'},'hhe':{'Gas_hhe'},'mixture':{'Mix_AVL'}};counts={};max_ind=0;max_tp=0
 for material in np.unique(a['material']):
  q=a['material']==material;counts[material]=int(q.sum());require(material in allowed and set(a['phase_id'][q])<=allowed[material],'actual material EOS identity');m=a['M_earth'][q]/8.04;slack=128*np.finfo(float).eps
  if material=='core':require(np.all(m<=.2991+slack),'Fe mass interval')
  elif material=='water':require(np.all((m>=.2991-slack)&(m<=.64805+slack)),'water interval')
  elif material=='hhe':require(np.all(m>=.9985-slack),'HHe interval')
  else:require(np.all((m>=.64805-slack)&(m<=.9985+slack)),'mixed interval')
  if material!='core':
   pressure=a['P_GPa'][q]*1e4;require(np.all((pressure>=tp[0,0])&(pressure<=tp[-1,0])),'TP coverage');tt=np.interp(np.log(pressure),np.log(tp[:,0]),tp[:,1]);max_tp=max(max_tp,float(np.max(abs(tt/a['T_K'][q]-1))));g=rg(a['P_GPa'][q],tt);w=rw(a['P_GPa'][q],tt);expected=g if material=='hhe' else w if material=='water' else 1/((1-Z)/g+Z/w);max_ind=max(max_ind,float(np.max(abs(expected/a['rho_gcm3'][q]-1))))
 require(set(counts)=={'core','water','mixture','hhe'},'all four regions exercised');require(max_ind<=1e-10 and max_tp<=1e-10,'independent native-table AVL and TP');require(meta.get('gradient_calls_Gas_hhe',0)==0 and meta.get('gradient_calls_H2O_AQUA',0)==0,'fixedTP must not call pure volatile adiabats')
 results[d.name]={'status':'PASS_CONDITIONAL_NUMERICAL','radius_Earth':meta['R_Earth'],'rows':len(a),'material_counts':counts,'max_independent_volatile_density_rel':max_ind,'max_TP_rel':max_tp,'raw_fit_residuals':residuals,'rejected_table_queries':meta['table_rejected'],'volatile_base_bar':meta['volatile_base_bar'],'pure_HHe_gas_base_bar':meta['gas_base_bar'],'radius_in_observed_box':2.28<=meta['R_Earth']<=2.49,'physical_equilibrium_certified':False}

 require(meta['mixture_thermal_calls']==0 and meta.get('gradient_calls_Mix_AVL',0)==0,'no mixture adiabat')
 # True interfaces consist of duplicate mass/radius anchors with two material states.
 edges=np.where(a['material'][1:]!=a['material'][:-1])[0]
 require(len(edges)==3,'three interfaces')
 boundaries=[]
 for i in edges:
  l,r=a[i],a[i+1];require(abs(l['M_earth']-r['M_earth'])<1e-10,'interface mass');require(abs(l['R_earth']-r['R_earth'])<1e-10,'interface radius');require(abs(l['P_GPa']/r['P_GPa']-1)<1e-10 and abs(l['T_K']/r['T_K']-1)<5e-5,'interface PT')
  boundaries.append({'inner':str(l['material']),'outer':str(r['material']),'P_GPa':float(r['P_GPa']),'T_K':float(r['T_K']),'R_earth':float(r['R_earth']),'M_earth':float(r['M_earth']),'rho_inner':float(l['rho_gcm3']),'rho_outer':float(r['rho_gcm3'])})
 results[d.name]['interfaces']=boundaries
 if d.name=='tight':require(abs(results['normal']['radius_Earth']/meta['R_Earth']-1)<1e-4,'same-TP ODE refinement');results[d.name]['radius_refinement_rel']=abs(results['normal']['radius_Earth']/meta['R_Earth']-1)
print(json.dumps(results,indent=2))
