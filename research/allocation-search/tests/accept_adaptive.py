from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]));import suggest_next as s
def rec(z,e,R):return {'z':z,'eta':e,'R_Earth':R,'numerical_status':'NUMERICAL_PASS','mixed_statuses':['BINARY_NO_GAP'],'interface_diagnostics':[]}
a=[rec(.1,0,2),rec(.8,0,2),rec(.1,1,2.8),rec(.8,1,2.8)]
x=s.suggest(a,1);assert len(x)==1 and 'R_intersects_observation' in x[0]['reasons'];assert not any('failed_corners' in r for r in x[0]['reasons']);assert x[0]['R_Earth'] is None and x[0]['status']=='PLANNED_NOT_RUN'
a=[rec(.1,0,3),rec(.8,1,3)];assert s.suggest(a,1)[0]['priority']>=1
assert s.suggest([],4)==[]
try:s.suggest([rec(.1,0,float('nan'))],1)
except ValueError:pass
else:raise AssertionError('nonfinite radius accepted')
print('ADAPTIVE ACCEPTANCE PASS: bracket, status, unknown discovery, no fake R, empty, NaN')
