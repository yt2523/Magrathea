#define main original_thermal_main
#include "expanded-fit/thermal_probe-expanded-config.cpp"
#undef main
#include <sstream>
struct Stored { double P,T,Z,rho; };
int main(int argc,char**argv){if(argc!=3)return 2;std::ifstream f(argv[1]);std::string l;std::getline(f,l);std::vector<Stored>a;while(std::getline(f,l)){if(!l.empty()&&l.back()=='\r')l.pop_back();std::stringstream s(l);std::string v;std::vector<std::string>c;while(std::getline(s,v,','))c.push_back(v);if(c.size()!=13)return 3;if(c[12]=="DEEP_SAME_SOURCE_CURVE")a.push_back({std::stod(c[2])*1e9,std::stod(c[5]),std::stod(c[10]),std::stod(c[4])*1000});}if(a.size()<192)return 4;HHePotential h(argv[2]);double maxerr=0,maxP=0;for(int i=0;i<192;i++){size_t j=static_cast<size_t>((i+.371)*double(a.size()-1)/192.);const Stored&r=a[j];MixedState m=evaluate_mixture(r.P,r.T,r.Z,h);double e=std::abs(r.rho/m.rho-1);if(e>maxerr){maxerr=e;maxP=r.P/1e9;}}std::cout<<std::setprecision(17)<<"{\"actual_deep_rows\":"<<a.size()<<",\"independent_exact_EOS_samples\":192,\"max_relative_stored_density_error\":"<<maxerr<<",\"worst_pressure_GPa\":"<<maxP<<",\"acceptance\":0.0005}"<<std::endl;return maxerr<5e-4?0:1;}
