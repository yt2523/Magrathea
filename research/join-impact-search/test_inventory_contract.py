import unittest,copy
from inventory_correction import correct_inventory
class InventoryContract(unittest.TestCase):
 def setUp(self):self.c={'id':'synthetic','Fe':.3,'M':8.04,'Zout':.90,'Zin':.97,'target_gas_fraction':.04,'eta':.01,'gradient_amplitude':.07}
 def test_frozen_shell_inventory(self):
  z=[.90,.935,.97];m=[.2,.3,.2];actual=sum(mi*(1-zi) for mi,zi in zip(m,z));r=correct_inventory(self.c,actual);dz=r['Zout']-.90
  self.assertAlmostEqual(sum(mi*(1-zi-dz) for mi,zi in zip(m,z)),.04)
 def test_sign_and_shape(self):
  a=correct_inventory(self.c,.045);b=correct_inventory(self.c,.035);self.assertGreater(a['Zout'],.90);self.assertLess(b['Zout'],.90);self.assertAlmostEqual(a['Zin']-a['Zout'],.07)
 def test_no_mutation_or_clamping(self):
  old=copy.deepcopy(self.c);r=correct_inventory(self.c,.045);self.assertEqual(old,self.c)
  for k in ['Fe','M','eta','gradient_amplitude']:self.assertEqual(r[k],old[k])
  with self.assertRaises(ValueError):correct_inventory(self.c,.3)
 def test_invalid(self):
  for x in [float('nan'),float('inf'),-.01,.8]:
   with self.assertRaises(ValueError):correct_inventory(self.c,x)
  with self.assertRaises(ValueError):correct_inventory(self.c,.04,True)
 def test_zero_change(self):
  r=correct_inventory(self.c,.04);self.assertEqual(r['Zout'],.90);self.assertEqual(r['Zin'],.97)
if __name__=='__main__':unittest.main(verbosity=2)
