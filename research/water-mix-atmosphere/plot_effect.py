from pathlib import Path
import os,json,numpy as np
p=Path(__file__).parent;os.environ['MPLCONFIGDIR']=str(p/'mpl-cache');import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
j=json.loads((p/'evidence/independent-model-checks.json').read_text());phys=json.loads((p/'evidence/physical-screen-tight.json').read_text());a=np.genfromtxt(p/'cases/tight/model.csv',delimiter=',',names=True,dtype=None,encoding='utf8');import sys;sys.path.insert(0,str(p));import gupta_boundary as g
colors={'core':'#6b6b6b','water':'#2576b7','mixture':'#8f65ac','hhe':'#d69c28'};names={'core':'Fe core','water':'Pure H2O (AQUA phase 5)','mixture':'H2O/HHe mixture','hhe':'HHe atmosphere'}
fig,axes=plt.subplots(2,2,figsize=(12,9));ax=axes[0,0];left=0
for k,f in zip(['core','water','mixture','hhe'],[.2991,.34895,.35045,.0015]):
 ax.barh([0],100*f,left=100*left,color=colors[k],label=names[k]);left+=f
ax.set(xlim=(0,100),yticks=[],xlabel='Fraction of total mass (%)',title='A  Same species budget; prescribed redistribution')
ax.legend(loc='upper center',bbox_to_anchor=(.5,-.2),ncol=2,fontsize=8);ax.text(.02,.78,'Fe/H2O/HHe = 29.91 / 69.79 / 0.30 %\nHalf of H2O and half of HHe enter the mixed layer.\nZmix = 0.99572 (water mass fraction)',transform=ax.transAxes,va='top',fontsize=9);ax.set_ylim(-.9,1.5)
ax=axes[0,1];old=[2.5249875895770626,2.283826352038826];vals=old+[j['tight']['radius_Earth']];ax.axvspan(2.28,2.49,color='#dddddd',alpha=.7,label='Adopted radius comparison interval');ax.axvline(2.39,color='#555555',ls=':');ax.scatter(vals,[2,1,0],color=['#2576b7','#8f65ac','#c65149'],zorder=3)
for v,y in zip(vals,[2,1,0]):ax.annotate(f'{v:.6f}',(v,y),xytext=(0,10),textcoords='offset points',ha='center',fontsize=9)
ax.set(yticks=[0,1,2],yticklabels=['New: H2O + mix + HHe','Previous: all mixed','Previous: all layered'],xlabel='Computed radius (Earth radii)',ylim=(-.6,2.6),xlim=(2.24,2.57),title='B  One budget, three assumed distributions');ax.text(.02,.025,'M = 8.04 Earth masses; fixed engineering TP.\nPrior two radii are reused, not recomputed. No posterior or grid.',transform=ax.transAxes,fontsize=8)
ax=axes[1,0]
for k in ['water','mixture','hhe']:
 q=a['material']==k;ax.plot(a['T_K'][q][::30],a['P_GPa'][q][::30],color=colors[k],lw=2,label=names[k])
for b in j['tight']['interfaces'][1:]:ax.scatter(b['T_K'],b['P_GPa'],color='black',s=20,zorder=3)
ax.set(yscale='log',ylim=(1000,1e-5),xlabel='Prescribed temperature (K)',ylabel='Pressure (GPa)',title='C  Thermal path and imposed layer boundaries');ax.grid(alpha=.2);ax.text(.03,.09,'Pure-water layer: AQUA phase 5 throughout\n(supercritical OR superionic), not certified liquid.',transform=ax.transAxes,fontsize=8,bbox=dict(fc='white',ec='none',alpha=.9))
ax=axes[1,1];q=a['material']=='mixture';P=np.geomspace(a['P_GPa'][q].min(),a['P_GPa'][q].max(),400);tp=np.loadtxt(p/'inputs/common-tp-fine.csv',delimiter=',',skiprows=1);T=np.interp(np.log(P*1e4),np.log(tp[:,0]),tp[:,1]);branches=[g.binodal(float(pr),float(t)) for pr,t in zip(P,T)];lo=np.array([v[0] if v else np.nan for v in branches]);hi=np.array([v[1] if v else np.nan for v in branches]);ax.fill_betweenx(P,lo,hi,color='#d2b4b4',alpha=.7,label='Binary coexistence gap along this TP');ax.plot(lo,P,color='#9f5959');ax.plot(hi,P,color='#9f5959');x=phys['x_H2_binary_proxy'];ax.plot(np.full_like(P,x),P,color=colors['mixture'],lw=2,label='Mixed-layer H2 mole-fraction proxy')
for b in phys['volatile_boundaries']:
 xx=b['adjoining_x_H2_proxy'];ax.scatter(xx,[b['P_GPa']]*2,marker='x',c='black',zorder=4)
ax.set(xlabel='Binary H2 component mole fraction (He removed)',ylabel='Pressure (GPa)',yscale='log',ylim=(200,.3),xlim=(-.04,1.04),title='D  Both boundary compositions must be checked');ax.legend(loc='upper center',bbox_to_anchor=(.6,.82),fontsize=7);ax.grid(alpha=.2);ax.text(.04,.07,'Crosses = imposed adjoining compositions.\nThey are not an equilibrium coexistence pair.\nHelium equilibrium: UNKNOWN.',transform=ax.transAxes,fontsize=8,bbox=dict(fc='white',ec='none',alpha=.9))
fig.suptitle('TOI-732 c: four-layer numerical test, not a physical equilibrium model',fontsize=14,y=.985);fig.text(.5,.008,'TEST INPUT / CONDITIONAL RESULTS | Gupta et al. (2025), doi:10.3847/2041-8213/adb631 | Native ODE refinement only; entropy closure unresolved.',ha='center',fontsize=8);fig.tight_layout(rect=(0,.03,1,.96),h_pad=3,w_pad=2);fig.savefig(p/'four-layer-test.png',dpi=170);fig.savefig(p/'four-layer-test.pdf');print('saved figure')
