from pathlib import Path
import sys,json,collections
import numpy as np
p=Path(__file__).parent;sys.path.insert(0,str(p));import gupta_boundary as g
case=sys.argv[1] if len(sys.argv)>1 else 'tight';a=np.genfromtxt(p/'cases'/case/'model.csv.gz',delimiter=',',names=True,dtype=None,encoding='utf8')
checks=json.loads((p/'evidence/independent-model-checks.json').read_text())[case]
Z=.34895/.35045;x=g.binary_x_from_Z(Z)
q=a['material']=='mixture';states=[g.classify(float(P),float(T),x) for P,T in zip(a['P_GPa'][q],a['T_K'][q])];counts=dict(collections.Counter(s['status'] for s in states))
# Whole-layer screen, not merely a representative boundary. Counts are saved sample counts, NOT probability or mass fraction.
items=[]
for b in checks['interfaces'][1:]:
 P,T=b['P_GPa'],b['T_K'];d=g.classify(P,T,x);xx=[0.,x] if b['inner']=='water' else [x,1.]
 d.update(b);d['adjoining_x_H2_proxy']=xx;d['boundary_equilibrium']='NOT_ENFORCED_PRESCRIBED_DISCONTINUITY';d['coexistence_signed_composition_residuals']=None
 if d['x_low'] is not None:d['coexistence_signed_composition_residuals']=[xx[0]-d['x_low'],xx[1]-d['x_high']]
 else:d['boundary_equilibrium']='UNKNOWN_DOMAIN' if d['status'].startswith('UNKNOWN') else 'NO_BINARY_GAP_AT_INTERFACE'
 items.append(d)
# Independent categorical water phase interpolation: no averaging integer phase IDs.
raw=Path(sys.argv[2]) if len(sys.argv)>2 else Path('aqua_eos_pt_v1_0.dat');t=np.loadtxt(raw,skiprows=19,usecols=(0,1,10));ps=np.unique(t[:,0]);ts=np.unique(t[:,1]);shape=t.reshape(len(ps),len(ts),3);assert np.all(shape[:,:,0]==ps[:,None]) and np.all(shape[:,:,1]==ts[None,:])
z=a[a['material']=='water'];pv=z['P_GPa']*1e9;tv=z['T_K'];i=np.clip(np.searchsorted(ps,pv,side='right')-1,0,len(ps)-2);j=np.clip(np.searchsorted(ts,tv,side='right')-1,0,len(ts)-2);inside=(pv>=ps[0])&(pv<=ps[-1])&(tv>=ts[0])&(tv<=ts[-1]);corners=np.stack([shape[i,j,2],shape[i+1,j,2],shape[i,j+1,2],shape[i+1,j+1,2]],axis=1);same=np.all(corners==corners[:,0,None],axis=1);phase=np.where(~inside,999,np.where(same,corners[:,0],998)).astype(int);phase_counts={str(k):int(v) for k,v in zip(*np.unique(phase,return_counts=True))}
r={'TEST_CONDITIONAL':True,'case':case,'Zmix':Z,'x_H2_binary_proxy':x,'helium_mass_fraction_inside_HHe':.275,'helium_phase_equilibrium':'UNKNOWN','Gupta_domain':{'P_GPa':[.25,2000],'T_K':[750,6000]},'whole_mixed_layer':{'sample_counts':counts,'row_count':len(states),'P_GPa':[float(a['P_GPa'][q].min()),float(a['P_GPa'][q].max())],'T_K':[float(a['T_K'][q].min()),float(a['T_K'][q].max())]},'volatile_boundaries':items,'pure_water_layer':{'sample_phase_id_counts':phase_counts,'phase_id_legend':{'4':'liquid','5':'supercritical OR superionic; not certified liquid','998':'different categorical corner phases; ambiguous','999':'outside AQUA domain'},'all_samples_liquid':bool(np.all(phase==4)),'P_GPa':[float(pv.min()/1e9),float(pv.max()/1e9)],'T_K':[float(tv.min()),float(tv.max())]},'physical_four_layer_equilibrium_certified':False,'thermal_entropy_consistency':'NOT_RESOLVED; fixed engineering TP','density_eos':'AVL approximation, not Gupta free-energy EOS','note':'Inside binodal favors equilibrium separation; does not establish spinodal instability. No boundary equilibrium enforced. Helium-removal projection is binary proxy only.'}
print(json.dumps(r,indent=2))
