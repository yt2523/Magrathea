from pathlib import Path
import importlib.util,sys,math,random
s=importlib.util.spec_from_file_location('pre',sys.argv[1]);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
c={'M':8.04,'Fe':.2991,'shape':'smooth','zout':.01,'zin':.999,'plo_bar':1000.,'phi_bar':1e6,'precision':'normal','id':'strong'}
b=m.guaranteed_envelope_pressure(c,2.49);assert b['proof_available'];assert 87.5<b['P_lower_GPa']<87.629981944
assert not m.guaranteed_envelope_pressure(c,None)['proof_available']
assert not m.guaranteed_envelope_pressure(dict(c,Fe=1-1e-8),2.49)['proof_available']
assert not m.guaranteed_envelope_pressure(c,2.49,reference_pressure_bar=1.)['proof_available']
r=random.Random(732)
for i in range(500):
 M=r.uniform(.1,100);f=r.uniform(.21,.99);cap=r.uniform(.5,20);R=cap*r.uniform(.1,1)
 a=m.guaranteed_envelope_pressure(dict(c,M=M,Fe=f),cap);real=1e-5+3*6.67384e-8*(M*5.9722e27)**2*(1-f**(2/3))/(8*math.pi*(R*6.3781e8)**4)/1e10
 assert a['P_lower_GPa']<=real
print('PASS conservativepressurebound, mass-specific, no-cap, thin-envelope, reference mismatch, 500 analytic spheres; no solver')
