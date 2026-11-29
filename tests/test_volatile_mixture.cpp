
#include "volatile_mixture.h"
#include "tp_profile.h"
#include <fstream>
#include <iomanip>
#include <iostream>
#include <functional>
#include <cassert>
static int checks=0;
void req(bool x,const char*s){++checks;if(!x)throw std::runtime_error(s);}
void close(double x,double y,double eps,const char*s){req(std::isfinite(x)&&std::isfinite(y)&&std::abs(x-y)<=eps*std::max(1.,std::abs(y)),s);}
void throws(std::function<void()> f,const char*s){bool hit=false;try{f();}catch(const std::exception&){hit=true;}req(hit,s);}
void fixtures(std::string h,std::string w,bool phase=false,bool badcp=false){
 std::ofstream g(h),a(w);g<<std::setprecision(17);a<<std::setprecision(17);
 for(double p:{.5,2.})for(double t:{1000.,2000.}){
 double S=1e5,cp=badcp?-12000.:12000.;g<<std::log10(t)<<' '<<std::log10(p)<<" 0 0 "<<std::log10(S/1e6)<<" 0 0 "<<cp/S<<' '<<-.3*cp/S<<" .3\n";
 double sw=4000*std::log(t)-800*std::log(p*1e9)+50000;
 a<<p*1e9<<' '<<t<<" 1000 .2 "<<sw<<" 0 0 0 0 0 "<<((phase&&t==2000)?4:5)<<'\n';
 }
}
int main(int argc,char**argv){try{
 gsl_set_error_handler_off();EOS::set_strict_table_audit(true);
 std::string dir=argv[1],h=dir+"/h.dat",w=dir+"/w.dat";fixtures(h,w);
 EOS gas("g","./tabulated/ChabrierHHe0275.txt"),water("w","./tabulated/AQUA.txt");
 double p=.75e10,t=1500,rg=gas.density(p,t,0),rw=water.density(p,t,0),gg=gas.dTdP_S(p/1e10,t,rg),gw=water.dTdP_S(p/1e10,t,rw);
 VolatileMixture a(gas,water,0,"MISSING","MISSING"),b(gas,water,1,"MISSING","MISSING"),c(gas,water,.25,h,w);
 req(a.density(p,t)==gas.density(p,t,0),"Z0 exact density");req(b.density(p,t)==water.density(p,t,0),"Z1 exact density");
 req(a.gradient(p,t)==gg,"Z0 exact gradient");req(b.gradient(p,t)==gw,"Z1 exact gradient");
 close(c.density(p,t),1/(.75/rg+.25/rw),1e-14,"AVL");close(c.gradient(p,t),.9*gg+.1*gw,1e-12,"known analytic cp weighting and GPa units");
 auto d=c.diagnostic(p,t);close(d.cp_g,12000,1e-12,"HHe entropy cp units");close(d.cp_w,4000,1e-12,"AQUA analytic entropy cp");close(d.nabla_entropy_g,.3,1e-12,"HHe entropy ratio");close(d.nabla_entropy_w,.2,1e-12,"water entropy slope");
 close(c.diagnostic(.5e10,1000).cp_w,4000,1e-12,"inclusive grid minimum");close(c.diagnostic(2e10,2000).cp_w,4000,1e-12,"inclusive grid maximum");
 throws([&]{VolatileMixture q(gas,water,-.1,h,w);},"invalidZ");throws([&]{c.density(-1,t);},"invalidP");throws([&]{c.gradient(3e10,t);},"no thermo extrapolation");throws([&]{c.density(p,1);},"native domain");
 req(std::isfinite(a.density(100,350)),"absentwater cannot constrain Z0 domain");
 fixtures(h,w,true);VolatileMixture phase(gas,water,.25,h,w);throws([&]{phase.gradient(p,t);},"phase crossing rejected");req(std::isfinite(phase.density(p,t)),"fixedTP density does not pretend to require cp");
 fixtures(h,w,false,true);VolatileMixture cp(gas,water,.25,h,w);throws([&]{cp.gradient(p,t);},"negative cp rejected");
 fixtures(h,w);{std::ofstream f(h,std::ios::app);f<<"3 1 0\n";}throws([&]{VolatileMixture q(gas,water,.2,h,w);},"truncated numeric row rejected");
 fixtures(h,w);{std::ifstream f(h);std::string line;std::getline(f,line);f.close();std::ofstream o(h,std::ios::app);o<<line<<'\n';}throws([&]{VolatileMixture q(gas,water,.2,h,w);},"duplicate grid rejected");
 fixtures(h,w);{std::ofstream f(dir+"/scope.csv");f<<"P_bar,T_K\n0.1,350\n10000,1258\n";}auto profile=TPProfile::load_csv(dir+"/scope.csv");req(profile.applies_to_component(3),"default gas scope");req(!profile.applies_to_component(2),"water opt-in default off");req(!profile.applies_to_component(0),"default excludes core");profile.set_include_water(true);req(profile.applies_to_component(2)&&profile.applies_to_component(3),"volatile scope opt in");req(!profile.applies_to_component(0)&&!profile.applies_to_component(1),"volatile scope excludes solids");profile.set_include_water(false);req(!profile.applies_to_component(2),"scope can return to default");std::cout<<"MIX_ENDPOINT_AND_THERMO_PASS checks="<<checks<<'\n';return 0;
}catch(const std::exception&e){std::cerr<<"FAIL "<<e.what()<<'\n';return 1;}}
