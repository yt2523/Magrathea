from pathlib import Path
import importlib.util,json,sys,copy,math
r=Path(sys.argv[1]).resolve();b=Path(sys.argv[2]).resolve()
def load(n,p):
 s=importlib.util.spec_from_file_location(n,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
w=load('wrapper',r/'prescreen_loop.py');ck=load('checker',b/'gradient_check.py');pre=load('pre',r/'phase_prescreen.py')
h=json.loads((b/'evidence/loop-summary.json').read_text())['history'];real=next(x for x in h if x['id']=='middle');c=real['parameters'];assert real['check_status']=='CHECK_OK' and 'check_status' not in real['check']
assert w.classify_native_record(real)['outcome']=='POSTCHECK_UNRESOLVED'
assert w.classify_native_record(real)['R_Earth']==real['check']['R_Earth']
passed=['real-middle-native-success-schema']
for radius in [2.1,2.6]:
 q=copy.deepcopy(real);q['check'].update(R_Earth=radius,radius_inside_interval=False);assert w.classify_native_record(q)['outcome']=='RADIUS_INCOMPATIBLE'
passed.append('both-radius-bounds')
q=copy.deepcopy(real);q['check']['binary_status']='CONFLICT';assert w.classify_native_record(q)['outcome']=='POST_PHASE_CONFLICT';passed.append('actual-phase-conflict')
for status in ['CHECK_FAILED',None]:
 q=copy.deepcopy(real);q['check_status']=status;assert w.classify_native_record(q)['outcome']=='CHECK_FAILURE'
passed.append('outer-checker-failure')
for radius in [True,0.,-1.,float('inf'),float('nan'),'2.3']:
 q=copy.deepcopy(real);q['check']['R_Earth']=radius
 try:w.classify_native_record(q)
 except ValueError:pass
 else:raise AssertionError('invalid radius accepted')
passed.append('invalid-nonfinite-radius')
meta=ck._read_meta(b/'evidence/cases/middle/OUT.csv.meta.csv');assert w.verify_archive_parameters(meta,c)
for key in ['M','Fe','shape','zout','zin','plo_bar','phi_bar','precision']:
 q=dict(c);q[key]=('linear' if key=='shape' else 'tight' if key=='precision' else q[key]*1.01)
 try:w.verify_archive_parameters(meta,q)
 except ValueError:pass
 else:raise AssertionError(key)
passed.append('eight-archive-metadata-fields')
for v in [True,'2.49',float('nan'),float('inf'),0,-1]:
 try:pre.validate_radius_cap(v)
 except ValueError:pass
 else:raise AssertionError('bad cap')
passed.append('radius-cap-validation')
print(json.dumps({'status':'PASS','scope':'NO_NATIVE_REAL_ARCHIVE_AND_UNIT_REPLAY','tests':passed,'real_success_R_Earth':real['check']['R_Earth']},indent=2))
