#include "hhe_potential.h"
#include <sstream>
#include <iostream>
#include <iomanip>
#include <cassert>
int main(){HHePotential h("expanded-fit/expanded-hhe-potential.txt");std::ifstream f("expanded-fit/native-reference.csv");std::string l;std::getline(f,l);double maxerr=0;int n=0;while(std::getline(f,l)){std::replace(l.begin(),l.end(),',',' ');std::istringstream s(l);double T,rho,P,ent,u,cv,cp,alpha,ng;s>>T>>rho>>P>>ent>>u>>cv>>cp>>alpha>>ng;assert(!s.fail());ThermoState v=h.at_density(rho,T);double a[]={v.P,v.s,v.u,v.cv,v.cp,v.alpha,v.nabla_ad},b[]={P,ent,u,cv,cp,alpha,ng};for(int i=0;i<7;i++){assert(std::isfinite(a[i]));maxerr=std::max(maxerr,std::abs(a[i]/b[i]-1));}n++;}assert(n==200);std::cout<<std::setprecision(17)<<"{\"states\":"<<n<<",\"max_relative_serialization_error\":"<<maxerr<<"}"<<std::endl;return maxerr<1e-8?0:1;}
