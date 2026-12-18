"""Codex independent integration acceptance. NO NEW REAL PLANET SOLVES.
Usage: python3 -B integration_replay.py MODULE REPO NATIVE BACKEND NEW_OUT
Run in Linux/WSL. The native path is hashed for exact archive identity only.
The only executable launched as a solver is the explicitly marked MOCK exit7.
"""
from pathlib import Path
import sys,subprocess,json,hashlib,shutil,copy,os
module,repo,binary,backend,out=map(lambda x:Path(x).resolve(),sys.argv[1:6])
assert not out.exists();out.mkdir();base=repo/'research/composition-gradient'
def dump(p,a):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(a,indent=2,allow_nan=False),encoding='utf-8')
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
old_identity=json.loads((base/'evidence/final-identity.json').read_text())['input_hashes']
assert digest(binary)==old_identity['binary'],'archive native identity mismatch: no real solver is launched'
common=[sys.executable,'-B',str(module/'prescreen_loop.py'),'--binary',str(binary),'--profile',str(base/'inputs/profile-gradient.csv'),'--backend',str(backend),'--checker',str(base/'gradient_check.py'),'--gupta',str(repo/'research/allocation-search/gupta_boundary.py'),'--base-controller',str(base/'feedback_loop.py'),'--prescreener',str(module/'phase_prescreen.py'),'--timeout','420']
def run(name,args,expected=0):
 p=subprocess.run(args,capture_output=True,text=True,timeout=55)
 dump(out/(name+'-dispatch.json'),{'scope':'ACCEPTANCE_NO_NEW_REAL_NATIVE','command':args,'exit_code':p.returncode,'stdout':p.stdout,'stderr':p.stderr})
 assert (p.returncode==0)==(expected==0),(name,p.stderr)
 return p
run('archive',common+['--pool',str(base/'inputs/pool.json'),'--out',str(out/'archive-loop'),'--steps','4','--replay-archive',str(base)])
s=json.loads((out/'archive-loop/summary.json').read_text());assert(s['native_launches'],s['prescreen_rejects'],s['archive_reuses'])==(0,3,1)
assert next(x for x in s['history'] if x['id']=='middle')['R_Earth']==2.3719312928052467
# Explicit MOCK solver, never a physical planet output.
fixtures=out/'MOCK-fixtures';fixtures.mkdir();mock=fixtures/'MOCK_exit7.py';mock.write_text('#!/usr/bin/env python3\n# MOCK ONLY: deliberate process failure, no physical output.\nimport sys\nsys.exit(7)\n',encoding='utf-8');mock.chmod(0o755)
pool=json.loads((base/'inputs/pool.json').read_text());weak=next(c for c in pool['candidates'] if c['id']=='weak');dump(fixtures/'weak-pool.json',{'candidates':[weak],'initial':['weak']})
cmd=common.copy();cmd[cmd.index('--binary')+1]=str(mock)
run('MOCK-exit7',cmd+['--pool',str(fixtures/'weak-pool.json'),'--out',str(out/'MOCK-exit7'),'--steps','1'])
s=json.loads((out/'MOCK-exit7/summary.json').read_text());assert s['native_launches']==1 and s['history'][0]['native_launches']==1 and s['history'][0]['outcome']=='NATIVE_FAILURE' and s['history'][0]['R_Earth'] is None
# Poisoned history matches candidate, but original CSV/meta does not: must reject.
bad=fixtures/'MOCK_bad_history';(bad/'evidence/cases/middle').mkdir(parents=True)
shutil.copyfile(base/'evidence/final-identity.json',bad/'evidence/final-identity.json')
h=json.loads((base/'evidence/loop-summary.json').read_text());middle=next(x for x in h['history'] if x['id']=='middle');middle['parameters']['zout']=.7
dump(bad/'evidence/loop-summary.json',h);candidate=dict(middle['parameters'],id='middle');dump(fixtures/'bad-pool.json',{'candidates':[candidate],'initial':['middle']})
for name in ['OUT.csv.gz','OUT.csv.meta.csv','check.json']:shutil.copyfile(base/'evidence/cases/middle'/name,bad/'evidence/cases/middle'/name)
p=run('MOCK-tamper',common+['--pool',str(fixtures/'bad-pool.json'),'--out',str(out/'MOCK-tamper-reject'),'--steps','1','--no-radius-cap','--replay-archive',str(bad)],expected=1)
assert 'archive metadata mismatch' in p.stderr
assert not list((out/'MOCK-tamper-reject').rglob('STARTED_attempt.json')) and not list((out/'MOCK-tamper-reject').rglob('archive-reuse.json'))
report={'status':'PASS','scope':'INTEGRATION_ARCHIVE_AND_EXPLICIT_MOCK_ONLY','real_native_calls':0,'prescreen_rejections':3,'archive_reuses':1,'MOCK_attempt_count':1,'MOCK_actual_metadata_rejected':True,'source_hashes':{n:digest(module/n) for n in ['phase_prescreen.py','prescreen_loop.py']}}
dump(out/'integration-acceptance.json',report);print(json.dumps(report,indent=2))
