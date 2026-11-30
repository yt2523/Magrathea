
#include "four_layer_recipe.h"
#include <sstream>
#include <fstream>
#include <iomanip>
#include <fcntl.h>
#include <unistd.h>
#include <cstring>
#include <algorithm>
void need(bool b,const char*s){if(!b)throw std::runtime_error(s);}
void exclusive(const std::string&path,const std::string&s){int fd=open(path.c_str(),O_WRONLY|O_CREAT|O_EXCL,0644);need(fd>=0,"output exists or creation failed");size_t k=0;while(k<s.size()){ssize_t n=write(fd,s.data()+k,s.size()-k);need(n>0,"output write failed");k+=n;}need(close(fd)==0,"close failed");}
int main(int argc,char**argv){try{
 need(argc==10,"profile.csv out.csv normal|tight Mearth Fe W HHe qW qG");
 bool tight=std::string(argv[3])=="tight";need(tight||std::string(argv[3])=="normal","precision");
 double args[6];for(int i=0;i<6;++i){char*end=nullptr;args[i]=std::strtod(argv[i+4],&end);need(end&&*end==0&&std::isfinite(args[i]),"finite numeric input");}
 FourLayerBudget budget(args[0],args[1],args[2],args[3],args[4],args[5]);
 need(access(argv[2],F_OK)!=0&&access((std::string(argv[2])+".meta.csv").c_str(),F_OK)!=0,"refuse overwrite");
 gsl_set_error_handler_off();auto tp=TPProfile::load_csv(argv[1]);
 VolatileMixture mixture(*Gas_hhe,*H2O_AQUA,budget.mixed_Z());EOS mixtureEOS("TEST_FOUR_LAYER_AVL",four_density);
 hydro*h=run_four_recipe(budget,tight,tp,mixture,mixtureEOS);
 need(four_thermal_calls==0,"mixture gradient was not requested");
 need(ode_eps_rel0==(tight?1e-8:1e-7)&&fit_eps_rel==(tight?1e-7:1e-5),"recipe actually changes global tolerance");
 need(EOS::strict_table_audit(),"strict EOS audit enabled");need(h!=nullptr,"native fit null");need(h->getsize()>10&&h->getstatus()==0,"native model status or rows");auto d=h->tp_diagnostics();need(d.error.empty()&&!d.corrected_fit,"native TP diagnostics");
 auto masses=h->component_masses();need(masses.size()==4,"four slots");auto expected=budget.masses();
 for(int k=0;k<4;k++)need(std::abs(masses[k]-expected[k])<=1e-10*budget.mass_earth,"layer budget");
 double wm=masses[1]+budget.mixed_Z()*masses[2],gm=masses[3]+(1-budget.mixed_Z())*masses[2];
 need(std::abs(h->totalM()/ME-budget.mass_earth)<budget.mass_earth*1e-10,"total mass");
 need(std::abs(wm-budget.mass_earth*budget.water)<1e-10&&std::abs(gm-budget.mass_earth*budget.hhe)<1e-12,"species budgets");
 std::ostringstream out,meta;out<<std::setprecision(17);meta<<std::setprecision(17);out<<"i,R_earth,P_GPa,M_earth,rho_gcm3,T_K,material,phase_id,rho_recomputed,T_prescribed\n";
 double rerr=0,terr=0,interfacesT=0;int volatileRows=0,coreRows=0,boundaries=0;double coreInterfaceP=0,gasInterfaceP=0;
 for(int i=0;i<h->getsize();i++){
 auto e=const_cast<EOS*>(h->getphase(i));double P=h->getP(i),T=h->getT(i),rho=h->getrho(i);std::string material=e==&mixtureEOS?"mixture":e==Gas_hhe?"hhe":e==H2O_AQUA?"water":"core";
 need(std::isfinite(P)&&std::isfinite(T)&&std::isfinite(rho)&&P>0&&T>0&&rho>0,"positive finite state");double check=e->density(P,T,rho);need(std::isfinite(check)&&check>0,"density query valid");rerr=std::max(rerr,std::abs(check/rho-1));double prescribed=T;
 if(material!="core"){prescribed=tp.at_cgs(P).temperature_K;terr=std::max(terr,std::abs(T/prescribed-1));volatileRows++;coreInterfaceP=std::max(coreInterfaceP,P);}else coreRows++;
 if(material=="hhe")gasInterfaceP=std::max(gasInterfaceP,P);
 if(i&&e!=h->getphase(i-1)&&std::abs(h->getM(i)-h->getM(i-1))<1e-10*ME){boundaries++;interfacesT=std::max(interfacesT,std::abs(T/h->getT(i-1)-1));}
 need(h->getM(i)>=0&&h->getR(i)>=0&&(i==0||h->getR(i)>0),"nonnegative centre and positive outer radius");
 out<<i<<','<<h->getR(i)/RE<<','<<P/1e10<<','<<h->getM(i)/ME<<','<<rho<<','<<T<<','<<material<<','<<e->audit_id()<<','<<check<<','<<prescribed<<'\n';
 }
 need(rerr<=1e-7&&terr<=5e-5,"stored density/TP agreement");need(volatileRows&&coreRows,"both regions exercised");need(interfacesT<=5e-5,"material interface temperature continuity");
 auto val=[&](const char*k,double v){meta<<k<<','<<v<<'\n';};
 val("TEST_CONDITIONAL",1);val("water_to_mix",budget.water_to_mix);val("hhe_to_mix",budget.hhe_to_mix);val("pure_water_mass",masses[1]);val("mixed_mass",masses[2]);val("pure_hhe_mass",masses[3]);val("mixture_thermal_calls",four_thermal_calls);val("tight",tight);val("R_Earth",h->totalR()/RE);val("totalM_Earth",h->totalM()/ME);val("Fe_mass",masses[0]);val("H2O_mass",wm);val("HHe_mass",gm);val("Z",budget.mixed_Z());val("status",h->getstatus());val("rows",h->getsize());val("density_max_rel",rerr);val("tp_max_rel",terr);val("interface_T_max_rel",interfacesT);val("material_boundaries",boundaries);val("volatile_base_bar",coreInterfaceP/1e6);val("gas_base_bar",gasInterfaceP/1e6);val("fit_Ri",d.fit_Ri);val("fit_Ro",d.fit_Ro);val("fit_Pi",d.fit_Pi);val("fit_Po",d.fit_Po);val("fit_Ti",d.fit_Ti);val("fit_To",d.fit_To);val("fit_mass",d.fit_mass);val("table_rejected",EOS::rejected_table_queries());val("ode_eps_rel0",ode_eps_rel0);val("ode_eps_rel1",ode_eps_rel1);val("ode_eps_rel2",ode_eps_rel2);val("R_eps_rel",R_eps_rel);val("fit_eps_rel",fit_eps_rel);
 for(auto q:EOS::density_audit_counts())meta<<"density_calls_"<<q.first<<','<<q.second<<'\n';
 for(auto q:EOS::gradient_audit_counts())meta<<"gradient_calls_"<<q.first<<','<<q.second<<'\n';
 delete h;exclusive(argv[2],out.str());exclusive(std::string(argv[2])+".meta.csv",meta.str());std::cout<<"TEST_FOUR_LAYER_NUMERICAL_PASS fixed common TP; physical status separate\n";return 0;
}catch(const std::exception&e){std::cerr<<"FAIL "<<e.what()<<" callback="<<first_four_callback_error<<'\n';return 1;}}
