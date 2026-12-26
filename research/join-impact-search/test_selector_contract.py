"""Independent Codex synthetic search-contract tests; no planet calls."""
import unittest,copy,json,sys
import feedback_select as f

def fresh():return {'nodes':[{'id':f'n{i}{j}','i':i,'j':j} for i in range(5) for j in range(5)],'observations':{},'radius_interval':[2.28,2.49],'radius_resolution':.001}
def coarse(state,R=2.4):
 for i in [0,2,4]:
  for j in [0,2,4]:state['observations'][f'n{i}{j}']={'status':'NUMERICAL_OK','R':R}
 return state

def centers(state,R=2.4):
 for i in [1,3]:
  for j in [1,3]:state['observations'][f'n{i}{j}']={'status':'NUMERICAL_OK','R':R}
 return state
class SelectorContract(unittest.TestCase):
 def test_initial_global_seeds(self):
  s=fresh();r=f.suggest(s);self.assertEqual(r['stage'],'COARSE_SEED');self.assertEqual(r['next'],[f'n{i}{j}' for i in [0,2,4] for j in [0,2,4]])
 def test_order_deterministic(self):
  s=fresh();a=f.suggest(s);s['nodes'].reverse();self.assertEqual(a,f.suggest(s))
 def test_global_centers_even_when_corners_same(self):
  r=f.suggest(coarse(fresh(),2.2));self.assertEqual(r['stage'],'CENTER');self.assertEqual(r['next'],['n11','n13','n31','n33'])
 def test_constant_model_done_prediction_not_actual(self):
  s=centers(coarse(fresh()));self.assertEqual(f.suggest(s)['stage'],'DONE');r=f.predict(s,'n10');self.assertEqual(r['status'],'PREDICTED_ONLY');self.assertAlmostEqual(r['R'],2.4);self.assertFalse(r['physical_equilibrium_certified'])
 def test_narrow_center_branch_not_silently_discarded(self):
  s=centers(coarse(fresh(),2.2),2.2);s['observations']['n11']={'status':'NUMERICAL_OK','R':2.4};r=f.suggest(s);self.assertEqual(r['stage'],'REFINE');self.assertIn('n10',r['next']);self.assertIn('n01',r['next'])
 def test_unknown_corner_forces_exploration(self):
  s=centers(coarse(fresh()));s['observations']['n00']={'status':'UNKNOWN','R':None};r=f.suggest(s);self.assertIn('n01',r['next']);self.assertEqual(r['observed_unknown_count'],1)
 def test_observed_unknown_never_filled_with_interpolation(self):
  s=centers(coarse(fresh()));s['observations']['n10']={'status':'UNKNOWN','R':None};r=f.predict(s,'n10');self.assertEqual(r['status'],'UNKNOWN');self.assertIsNone(r['R'])
 def test_missing_corners_predict_unknown(self):
  r=f.predict(fresh(),'n11');self.assertEqual(r['status'],'UNKNOWN');self.assertIsNone(r['R'])
 def test_prescreen_has_no_radius(self):
  s=fresh();s['observations']['n00']={'status':'PRESCREEN_REJECT','R':None};r=f.predict(s,'n00');self.assertIsNone(r['R']);self.assertEqual(r['status'],'PRESCREEN_REJECT')
 def test_completed_refinement_terminates(self):
  s=fresh();s['observations']={n['id']:{'status':'NUMERICAL_OK','R':2.2+n['i']*.04} for n in s['nodes']};self.assertEqual(f.suggest(s)['stage'],'DONE');self.assertEqual(f.suggest(s)['next'],[])
 def test_exact_boundary_refines(self):
  s=centers(coarse(fresh(),2.28),2.28);r=f.suggest(s);self.assertEqual(r['stage'],'REFINE');self.assertTrue(r['next'])
 def test_bad_states_rejected(self):
  for kind in range(7):
   s=fresh()
   if kind==0:s['nodes'][0]['i']=False
   if kind==1:s['observations']['extra']={'status':'UNKNOWN','R':None}
   if kind==2:s['observations']['n00']={'status':'NUMERICAL_OK','R':float('nan')}
   if kind==3:s['observations']['n00']={'status':'PRESCREEN_REJECT','R':2.4}
   if kind==4:s['nodes'][0]['id']='n01'
   if kind==5:s['radius_interval']=[2.49,2.28]
   if kind==6:s['observations']['n00']={'status':'SUCCESS_BUT_UNKNOWN','R':None}
   with self.assertRaises(ValueError):f.suggest(s)
 def test_no_physical_or_continuous_certification(self):
  for s in [fresh(),coarse(fresh()),centers(coarse(fresh()))]:
   r=f.suggest(s);self.assertFalse(r['continuous_region_certified']);self.assertFalse(r['physical_equilibrium_certified'])
if __name__=='__main__':unittest.main(verbosity=2)
