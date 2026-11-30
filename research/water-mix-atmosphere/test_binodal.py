from pathlib import Path
import sys,math,json
p=Path(__file__).parent;sys.path.insert(0,str(p));import gupta_boundary as g
n=0
def ck(x):
 global n;n+=1
 if not x:raise AssertionError(n)
def bad(f):
 try:f()
 except ValueError:return ck(True)
 ck(False)
ck(abs(g.critical_pressure(2000)-7.7370590339)<1e-9)
ck(abs(g.binary_x_from_Z(.34895/.35045)-.02709643757)<1e-11)
ck(g.binary_x_from_Z(0)==1);ck(g.binary_x_from_Z(1)==0)
for T in [750,1000,2000,4000,6000]:
 for P in [.25,1,10,100,1000,2000]:
  z=g.binodal(P,T);WV,L=g.parameters(T);W=g.WH-T*g.WS+P*WV
  if z is None:ck(W<=2*g.R*T);continue
  xl,xh=z;ck(0<=xl<xh<=1)
  # Independently check stationary free energy and complementary transformed branches.
  ys=[x/(x+L*(1-x)) for x in z];ck(abs(ys[0]+ys[1]-1)<1e-12)
  for y in ys:
   if 1e-12<y<1-1e-12:ck(abs((g.R*T*math.log(y/(1-y))+W*(1-2*y))/max(abs(W),g.R*T))<3e-5)
  ck(g.classify(P,T,(xl+xh)/2)['status']=='BINARY_TWO_PHASE_FAVORED')
  ck(g.classify(P,T,0)['status']=='BINARY_SINGLE_PHASE_PERMITTED')
for e in [1e-5,1e-8]:
 P=g.critical_pressure(2000)+e;lo,hi=g.binodal(P,2000);ck(hi>lo);ck(hi-lo<.01)
ck(g.binodal(g.critical_pressure(2000)-1e-7,2000) is None)
for P,T in [(.249,2000),(2001,2000),(1,749),(1,6001)]:ck(g.classify(P,T,.1)['status']=='UNKNOWN_OUTSIDE_PAPER_DOMAIN')
for f in [lambda:g.parameters(0),lambda:g.binodal(0,2000),lambda:g.classify(float('nan'),2000,.1),lambda:g.classify(1,2000,1.1),lambda:g.binary_x_from_Z(0,1)]:bad(f)
ck(g.classify(1,2000,.1)['ternary_status']=='UNKNOWN_HELIUM')
print('PASS',n)
