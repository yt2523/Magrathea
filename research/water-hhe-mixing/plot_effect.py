
from pathlib import Path
import os,json,numpy as np
os.environ.setdefault('MPLCONFIGDIR','D:/Codex/tmp/mpl-toi732c-mixture')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import sys
P=Path(__file__).parent;F=Path(sys.argv[1]);F.mkdir(parents=True,exist_ok=False);a=np.genfromtxt(P/'cases/layered-tight/model.csv.gz',delimiter=',',names=True,dtype=None,encoding='utf8');b=np.genfromtxt(P/'cases/mixed-tight/model.csv.gz',delimiter=',',names=True,dtype=None,encoding='utf8');checks=json.loads((P/'evidence/independent-model-checks.json').read_text());ra=checks['layered-tight']['radius_Earth'];rb=checks['mixed-tight']['radius_Earth'];tp=np.loadtxt(P/'inputs/common-tp-fine.csv',delimiter=',',skiprows=1);blue='#176ca4';purple='#9850a3';gray='#707070';orange='#e89b38'
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'savefig.bbox':'tight','pdf.fonttype':42})
fig,axs=plt.subplots(2,2,figsize=(11.4,8.1));fig.suptitle('Same materials, different layering: one TOI-732 c test case',fontsize=16,y=.99)
ax=axs[0,0];ax.barh(1,.2991,color=gray,height=.34);ax.barh(1,.6979,left=.2991,color=blue,height=.34);ax.barh(1,.003,left=.997,color=orange,height=.34);ax.barh(0,.2991,color=gray,height=.34);ax.barh(0,.7009,left=.2991,color=purple,height=.34);ax.text(.15,.5,'Fe 29.91%',ha='center',va='center');ax.text(.64,1,'separate water 69.79%',color='white',ha='center',va='center');ax.text(.65,0,'mixed envelope 70.09%',color='white',ha='center',va='center');ax.annotate('H/He 0.30%',xy=(.999,1),xytext=(.77,1.65),arrowprops={'arrowstyle':'->','color':orange},ha='center',color='#9a5900');ax.text(.65,-.43,'Water 69.79% + H/He 0.30%',ha='center',color=purple);ax.set(yticks=[0,1],yticklabels=['B: mixed','A: layered'],xlim=(0,1.08),ylim=(-.7,1.9),xlabel='Fraction of total planetary mass',title='(a) Conserved mass budget');ax.spines['left'].set_visible(False);fig.text(.5,.925,r'$M=8.04\,M_\oplus$; mixed-envelope water fraction $Z=0.99572$',ha='center',fontsize=11)
ax=axs[0,1];ax.axhspan(2.28,2.49,color='#ddd',label='Observed radius comparison interval');ax.axhline(2.39,color='gray',ls=':',lw=1.5,label='Observed central radius');ax.plot(0,ra,'o',ms=10,color=blue);ax.plot(1,rb,'o',ms=10,color=purple);ax.text(0,ra+.018,f'{ra:.5f}',ha='center',color=blue);ax.text(1,rb-.035,f'{rb:.5f}',ha='center',color=purple);ax.set(xlim=(-.55,1.55),ylim=(2.20,2.62),xticks=[0,1],xticklabels=['A: layered','B: mixed'],ylabel=r'Forward radius [$R_\oplus$]',title='(b) Radius changes without changing mass');ax.text(.5,2.57,f'B − A = {rb-ra:.3f} R⊕  ({100*(rb/ra-1):.2f}%)',ha='center');ax.legend(loc='lower left',fontsize=8,frameon=False)
ax=axs[1,0]
for dat,c,label in [(a,blue,'A: layered'),(b,purple,'B: mixed')]:ax.plot(dat['M_earth']/8.04,dat['R_earth'],color=c,lw=2,label=label)
ax.axvline(.2991,color=gray,ls=':',lw=1);ax.text(.31,.18,'same Fe mass',color=gray);ax.set(xlim=(0,1.02),ylim=(0,2.65),xlabel='Enclosed mass / total mass',ylabel=r'Radius [$R_\oplus$]',title='(c) Where the same mass is located');ax.legend(frameon=False)
ax=axs[1,1];q=tp[:,0]<=1e4;ax.semilogy(tp[q,1],tp[q,0],color='black',lw=2,label='Original prescribed TP');q=tp[:,0]>=1e4;ax.semilogy(tp[q,1],tp[q,0],color=purple,lw=2,ls='--',label='cp-weighted native-gradient extension');ax.axhline(1e4,color='gray',lw=1,ls=':');ax.text(5300,1.4e4,'10000 bar join',ha='right',color='gray',fontsize=9);ax.set(ylim=(1e7,.1),xlim=(0,5600),xlabel='Temperature [K]',ylabel='Pressure [bar]',title='(d) Identical imposed T(P) in both volatile regions');ax.legend(frameon=False,fontsize=8,loc='upper right')
fig.text(.5,.013,'TEST ONLY: same prescribed TP, P_ref = 0.1 bar; no mass-uncertainty scan. Forced homogeneity is not a miscibility result.',ha='center',fontsize=9)
fig.tight_layout(rect=(0,.035,1,.88))
for ext in ['png','pdf']:fig.savefig(F/('layering-effect.'+ext),dpi=180)
plt.close(fig)
d=np.genfromtxt(P/'inputs/common-tp-thermo.csv',delimiter=',',names=True);z=.6979/.7009;den=(1-z)*d['cp_g']+z*d['cp_w'];used=((1-z)*d['cp_g']*d['nabla_native_g']+z*d['cp_w']*d['nabla_native_w'])/den;entropy=((1-z)*d['cp_g']*d['nabla_entropy_g']+z*d['cp_w']*d['nabla_entropy_w'])/den
fig,axs=plt.subplots(1,2,figsize=(11.4,4.5));fig.suptitle('Thermodynamic identity check: a remaining model limitation',fontsize=15)
for ax,nt,ne,title in [(axs[0],d['nabla_native_g'],d['nabla_entropy_g'],'H/He constituent'),(axs[1],used,entropy,'Water/HHe mixture at fixed Z')]:
 ax.semilogx(d['P_bar'],nt,color=purple,lw=2,label='Native-gradient prescription used');ax.semilogx(d['P_bar'],ne,color='#555',lw=1.5,label='Entropy-derivative diagnostic (not used)');ax.axhline(0,color='gray',lw=.6);ax.set(xlabel='Pressure [bar]',ylabel=r'$d\ln T/d\ln P$',title=title);ax.legend(fontsize=8,frameon=False)
fig.text(.5,.02,'The curves disagree: the adopted extension is a declared approximation, not an entropy-consistent mixture adiabat.',ha='center',fontsize=10,color='#8c3030');fig.tight_layout(rect=(0,.06,1,.93))
for ext in ['png','pdf']:fig.savefig(F/('thermal-identity-check.'+ext),dpi=180)
print('figures saved')

fig,axs=plt.subplots(1,2,figsize=(11.4,4.6));fig.suptitle('Density distribution in the same fixed-TP paired case',fontsize=15)
for dat,c,label in [(a,blue,'A: layered'),(b,purple,'B: mixed')]:axs[0].semilogy(dat['R_earth'],dat['rho_gcm3'],c=c,lw=2,label=label)
axs[0].set(xlabel=r'Radius [$R_\oplus$]',ylabel=r'Density [g cm$^{-3}$]',title='Radial density profile');axs[0].legend(frameon=False)
for dat,material,c,label in [(a,'water','#249ab2','A: separate water'),(a,'hhe',blue,'A: pure H/He'),(b,'mixture',purple,'B: mixed envelope')]:
 q=dat['material']==material;axs[1].loglog(dat['P_GPa'][q]*1e4,dat['rho_gcm3'][q],c=c,lw=2,label=label)
axs[1].axvline(checks['layered-tight']['pure_HHe_gas_base_bar'],c='gray',ls=':',lw=1);axs[1].set(xlabel='Pressure [bar]',ylabel=r'Density [g cm$^{-3}$]',title='Same T(P), different local composition');axs[1].legend(frameon=False,fontsize=9)
fig.text(.5,.02,'Actual stored states; imposed uniform envelope composition. Density jumps and phases do not certify equilibrium miscibility.',ha='center',fontsize=9);fig.tight_layout(rect=(0,.06,1,.93))
for ext in ['png','pdf']:fig.savefig(F/('density-effect.'+ext),dpi=180)
