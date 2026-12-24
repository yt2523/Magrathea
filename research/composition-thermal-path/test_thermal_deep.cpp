#define main production_thermal_main
#include "expanded-fit/thermal_probe-expanded-config.cpp"
#undef main
#include <sstream>
#include <cassert>

// Independent finite-difference acceptance harness; not production physics.
double entropy_at(double P,double T,double Z,HHePotential& h) {
    double s=0;
    if(Z<1) s+=(1-Z)*hhe_at_P_T(P,T,h).s;
    if(Z>0) s+=Z*water_at_P_T(P,T).s;
    return s;
}
int main(int argc,char** argv) {
    assert(argc>=3);HHePotential h(argv[1]);double maxcp=0,maxalpha=0,maxnabla=0,maxs=0,maxres=0;
    for(int k=2;k<argc;k++) {
        std::ifstream in(argv[k]);assert(in.good());std::string line;std::getline(in,line);std::vector<RK4Step> a;
        while(std::getline(in,line)) {std::replace(line.begin(),line.end(),',',' ');std::istringstream f(line);RK4Step r;f>>r.P>>r.T>>r.Z>>r.rho>>r.cp>>r.alpha>>r.nabla_ad;assert(!f.fail());r.P*=1e5;a.push_back(r);}
        assert(a.size()>1);double s0=entropy_at(a[0].P,a[0].T,a[0].Z,h);
        for(size_t i=0;i<a.size();i++) {
            const RK4Step& r=a[i];const double d=2e-4;
            double sp=entropy_at(r.P,r.T*std::exp(d),r.Z,h),sm=entropy_at(r.P,r.T*std::exp(-d),r.Z,h);
            double sPp=entropy_at(r.P*std::exp(d),r.T,r.Z,h),sPm=entropy_at(r.P*std::exp(-d),r.T,r.Z,h);
            double cpfd=(sp-sm)/(2*d),ngfd=-(sPp-sPm)/(sp-sm);
            MixedState plus=evaluate_mixture(r.P,r.T*std::exp(d),r.Z,h),minus=evaluate_mixture(r.P,r.T*std::exp(-d),r.Z,h);
            double alphafd=std::log(minus.rho/plus.rho)/(2*d*r.T);
            maxcp=std::max(maxcp,std::abs(cpfd/r.cp-1));maxalpha=std::max(maxalpha,std::abs(alphafd/r.alpha-1));maxnabla=std::max(maxnabla,std::abs(ngfd/r.nabla_ad-1));
            maxs=std::max(maxs,std::abs(entropy_at(r.P,r.T,r.Z,h)-s0)/r.cp);
            if(i) {const RK4Step& o=a[i-1];double P=std::sqrt(o.P*r.P),T=std::sqrt(o.T*r.T);double slope=std::log(r.T/o.T)/std::log(r.P/o.P);double ng=evaluate_mixture(P,T,r.Z,h).nabla_ad;maxres=std::max(maxres,std::abs(slope/ng-1));}
        }
    }
    // Pure water above HHe T-domain must not query nonexistent gas.
    MixedState water=evaluate_mixture(2e9,700.,1.,h);assert(water.cp>0);
    std::cout<<std::setprecision(17)<<"{\"max_cp_fd_relative\":"<<maxcp<<",\"max_alpha_fd_relative\":"<<maxalpha<<",\"max_nabla_entropy_fd_relative\":"<<maxnabla<<",\"max_entropy_drift_over_cp\":"<<maxs<<",\"max_midpoint_relative_ode_residual\":"<<maxres<<",\"pure_water_outside_unused_gas_domain\":true}"<<std::endl;
    return !(maxcp<2e-4&&maxalpha<2e-4&&maxnabla<2e-4&&maxs<2e-5&&maxres<2e-3);
}
