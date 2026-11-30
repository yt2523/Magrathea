#include "volatile_mixture.h"
#include "tp_profile.h"
#include "four_layer_budget.h"
#include <iostream>
#include <functional>
int n=0; void ck(bool b){++n;if(!b)throw std::runtime_error("check "+std::to_string(n));}
void bad(std::function<void()> f){bool b=false;try{f();}catch(const std::exception&){b=true;}ck(b);}
int main(int argc,char**argv){try{
 gsl_set_error_handler_off(); auto tp=TPProfile::load_csv(argv[1]);
 ck(!tp.applies_to_component(0)&&!tp.applies_to_component(1)&&!tp.applies_to_component(2)&&tp.applies_to_component(3));
 tp.set_include_water(true);ck(!tp.applies_to_component(1)&&tp.applies_to_component(2));tp.set_include_inner_water(true);ck(tp.applies_to_component(1)&&!tp.applies_to_component(0));tp.set_include_inner_water(false);ck(!tp.applies_to_component(1));
 FourLayerBudget b(8.04,.2991,.6979,.003,.5,.5);auto m=b.masses();ck(std::abs(m[2]/8.04-.35045)<1e-14);ck(std::abs(b.mixed_Z()-.9957197888429162)<1e-15);
 for(double qw:{0.,.5,1.})for(double qg:{0.,.5,1.}){FourLayerBudget q(8.04,.2991,.6979,.003,qw,qg);auto v=q.masses();ck(std::abs(v[0]+v[1]+v[2]+v[3]-8.04)<1e-13);ck(std::abs(q.water_mass()-8.04*.6979)<1e-13);ck(std::abs(q.hhe_mass()-8.04*.003)<1e-13);}
 bad([]{FourLayerBudget q(0,.3,.697,.003,.5,.5);});bad([]{FourLayerBudget q(8,.3,.69,.003,.5,.5);});bad([]{FourLayerBudget q(8,.3,.697,.003,1.1,.5);});
 EOS g("g","./tabulated/ChabrierHHe0275.txt"),w("w","./tabulated/AQUA.txt");double p=.75e10,t=1500;VolatileMixture a(g,w,0),z(g,w,1),q(g,w,.25);
 ck(a.density(p,t)==g.density(p,t,0));ck(z.density(p,t)==w.density(p,t,0));ck(std::abs(q.density(p,t)*( .75/g.density(p,t,0)+.25/w.density(p,t,0))-1)<1e-14);bad([&]{q.gradient(p,t);});bad([&]{q.diagnostic(p,t);});bad([&]{VolatileMixture x(g,w,NAN);});bad([&]{VolatileMixture x(g,w,-.1);});bad([&]{q.density(0,t);});
 double r=g.density(p,t,0);ck(a.gradient(p,t)==g.dTdP_S(p/1e10,t,r));r=w.density(p,t,0);ck(z.gradient(p,t)==w.dTdP_S(p/1e10,t,r));
 std::cout<<"PASS interface/budget/density tests "<<n<<'\n';return 0;}catch(std::exception&e){std::cerr<<e.what()<<'\n';return 1;}}
