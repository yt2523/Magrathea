"""Codex independent contract tests; all subprocesses synthetic, no science."""
import unittest,importlib.util,tempfile,csv,json,subprocess,hashlib
from pathlib import Path
from unittest.mock import patch
P=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('builder_runner',P/'study_runner.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class Contract(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(prefix='SYNTHETIC-',dir=P);self.root=Path(self.tmp.name);self.old=m.ROOT;m.ROOT=self.root
  self.cfg={'id':'synthetic','Zout':.99,'Zin':.99,'join_GPa':1.0,'precision':'tight'}
  self.calls=[]
 def tearDown(self):m.ROOT=self.old;self.tmp.cleanup()
 def fake(self,argv,**kw):
  self.calls.append(argv)
  if str(m.THERMAL_EXE_WSL) in argv:
   i=argv.index(str(m.THERMAL_EXE_WSL));out=self.root/'prepared/synthetic/thermal.csv'
   assert argv[i+12]==m.to_wsl_path(out),(argv,i)
   with out.open('w',newline='') as f:
    w=csv.writer(f);w.writerow(['P_bar','T_K','Z','rho_kg_m3','cp_J_kg_K','alpha_per_K','nabla_ad'])
    for v in [1e4,1e5,1e6,7e6]:w.writerow([v,1258.359116298232,.99,1000,2000,.001,.1])
   Path(str(out)+'.thermo.csv').write_text('P_bar,T_K,Z,dZ_dlnP,chiZ,delta,B,nabla_ad,nabla_T,Ledoux_margin,eta\n'+''.join(str(v)+',1258.359116298232,.99,0,0,1.258,0,.1,.1,0,.01\n' for v in [1e4,1e5,1e6,7e6]),encoding='utf-8')
  else:
   assert 'tight' in argv
   (self.root/'results/synthetic/OUT.csv').write_text('SYNTHETIC MOCK ONLY\n')
   (self.root/'results/synthetic/OUT.csv.meta.csv').write_text('SYNTHETIC MOCK ONLY\n')
  return subprocess.CompletedProcess(argv,0,b'SYNTHETIC',b'\xff\xfeMOCK')
 def prep(self):
  with patch.object(m.subprocess,'run',side_effect=self.fake):return m.prepare(self.root,self.cfg)
 def test_log_interpolation_and_exact_endpoints(self):
  self.assertAlmostEqual(m.interpolate_tp([(1,100),(100,300)],10),200);self.assertEqual(m.interpolate_tp([(1,100),(100,300)],100),300)
 def test_bad_query_and_rows(self):
  for v in [0,-1,float('nan'),float('inf'),.1,1000]:
   with self.assertRaises(ValueError):m.interpolate_tp([(1,100),(100,300)],v)
  with self.assertRaises(ValueError):m.interpolate_tp([(2,100),(1,200)],1.5)
 def test_profile_preserves_nodes_and_inserts_required(self):
  a=m.build_profile([(1,100),(10,200),(100,900)],[(100,300),(1000,400)],[10,300]);self.assertIn((10,200),a);self.assertIn((100,300),a);self.assertNotIn((100,900),a);self.assertTrue(any(v[0]==300 for v in a))
 def test_prepare_argv_units_and_real_thermo_not_copied(self):
  r=self.prep();self.assertEqual(r['status'],'PREPARED');a=self.calls[0];i=a.index(m.THERMAL_EXE_WSL);self.assertEqual(float(a[i+2]),1e9);self.assertEqual(float(a[i+6]),.99);self.assertEqual(float(a[i+8]),1e10)
  f=self.root/'prepared/synthetic/thermal.csv';self.assertNotEqual(f.read_bytes(),Path(str(f)+'.thermo.csv').read_bytes());self.assertIn('nabla_T',Path(str(f)+'.thermo.csv').read_text())
 def test_real_metadata_filename_and_no_overwrite(self):
  self.prep()
  with patch.object(m.subprocess,'run',side_effect=self.fake):r=m.run_native(self.root,'synthetic')
  self.assertEqual(r['status'],'NEEDS_INDEPENDENT_CHECK');self.assertTrue((self.root/'results/synthetic/STARTED.json').exists())
  with self.assertRaises(FileExistsError):m.run_native(self.root,'synthetic')
  with self.assertRaises(FileExistsError):m.prepare(self.root,self.cfg)
 def test_tamper_fails_before_result_directory(self):
  self.prep();f=self.root/'prepared/synthetic/case.json';d=json.loads(f.read_text());d['Zout']=.98;f.write_text(json.dumps(d))
  with self.assertRaises(ValueError):m.run_native(self.root,'synthetic')
  self.assertFalse((self.root/'results/synthetic').exists())
 def test_input_tamper_fails_before_launch(self):
  self.prep();f=self.root/'prepared/synthetic/profile.csv';f.write_text(f.read_text()+'\n')
  with self.assertRaises(ValueError):m.run_native(self.root,'synthetic')
  self.assertFalse((self.root/'results/synthetic').exists())
 def test_native_identity_pin(self):
  self.prep();f=self.root/'prepared/synthetic/receipt.json';d=json.loads(f.read_text());d['hashes']['native_exe']='0'*64;f.write_text(json.dumps(d))
  with self.assertRaises(ValueError):m.run_native(self.root,'synthetic')
  self.assertFalse((self.root/'results/synthetic').exists())
 def test_provider_failure_not_result(self):
  with patch.object(m.subprocess,'run',return_value=subprocess.CompletedProcess([],1,b'',b'OUTSIDE DOMAIN')):r=m.prepare(self.root,self.cfg)
  self.assertEqual(r['status'],'PROVIDER_OR_THERMAL_FAILURE_UNKNOWN')
  with self.assertRaises(ValueError):m.run_native(self.root,'synthetic')
 def test_bad_configs_and_foreign_root_no_launch(self):
  for change in [{'id':'../escape'},{'precision':'high'},{'eta':.1},{'join_GPa':800},{'Pend_GPa':50},{'Zin':.9}]:
   c=dict(self.cfg,**change)
   with self.assertRaises(ValueError):m.prepare(self.root,c)
  with self.assertRaises(ValueError):m.prepare(self.root/'nested',self.cfg)
 def test_native_cubic_composition_quarterpoints(self):
  self.assertAlmostEqual(m.analytic_Z(10**.25,'smooth',0,1,1,10),5/32)
  self.assertAlmostEqual(m.analytic_Z(10**.75,'smooth',0,1,1,10),27/32)
 def test_thermo_tamper_fails_before_launch(self):
  self.prep();f=self.root/'prepared/synthetic/thermal.csv.thermo.csv';f.write_text(f.read_text()+'\n')
  with self.assertRaises(ValueError):m.run_native(self.root,'synthetic')
  self.assertFalse((self.root/'results/synthetic').exists())
 def test_outside_resolved_input_rejected_before_open(self):
  self.prep()
  with patch.object(m,'ensure_within_root',return_value=False),patch('builtins.open',side_effect=AssertionError('read before path rejection')):
   with self.assertRaises(ValueError):m.run_native(self.root,'synthetic')
if __name__=='__main__':unittest.main(verbosity=2)
