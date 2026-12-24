#include <cmath>
#include <limits>
#include <stdexcept>
#include <string>
#include <cstdlib>
#include <cerrno>
#include <cassert>
#include <iostream>
struct Law {double z;double Z(double){return z;}} law;
Law* active_gradient_law=&law;
std::string first_gradient_callback_error;
struct E {double r;bool bad=false;double density(double,double,double){if(bad)throw std::runtime_error("MOCK_UNUSED_OR_THROW");return r;}} gas,water;
E* Gas_hhe=&gas;E* H2O_AQUA=&water;
static double diagnostic_scale=1.0;
double read_diagnostic_scale(){
    const char* env = std::getenv("TOI_DIAGNOSTIC_GAS_SCALE");
    if(!env) return 1.0;
    char* endp = nullptr;
    errno = 0;
    double val = std::strtod(env, &endp);
    if(errno == ERANGE || endp == env || *endp != '\0') throw std::runtime_error("Invalid TOI_DIAGNOSTIC_GAS_SCALE");
    if(!std::isfinite(val) || val <= 0.0) throw std::runtime_error("Invalid TOI_DIAGNOSTIC_GAS_SCALE");
    const double allowed[] = {0.95,0.97,0.99,1.0,1.01,1.03,1.05};
    bool ok = false;
    for(double a : allowed) if(std::fabs(val-a) < 1e-12){ ok = true; break; }
    if(!ok) throw std::runtime_error("Invalid TOI_DIAGNOSTIC_GAS_SCALE");
    return val;
}
double gradient_density(double P, double T, double guess) {
    try {
        if (!(P > 0.0 && T > 0.0 && std::isfinite(P) && std::isfinite(T))) return std::numeric_limits<double>::quiet_NaN();
        if (!active_gradient_law) return std::numeric_limits<double>::quiet_NaN();
        double Z = active_gradient_law->Z(P);
        if (!std::isfinite(Z) || Z < 0.0 || Z > 1.0) return std::numeric_limits<double>::quiet_NaN();
        if (Z == 0.0) {
            double rhog = Gas_hhe->density(P,T,0.0);
            if (!(rhog > 0.0 && std::isfinite(rhog))) return std::numeric_limits<double>::quiet_NaN();
            return rhog * diagnostic_scale;
        }
        if (Z == 1.0) {
            double rhow = H2O_AQUA->density(P,T,0.0);
            if (!(rhow > 0.0 && std::isfinite(rhow))) return std::numeric_limits<double>::quiet_NaN();
            return rhow;
        }
        double rhog = Gas_hhe->density(P,T,0.0);
        double rhow = H2O_AQUA->density(P,T,0.0);
        if (!(rhog > 0.0 && std::isfinite(rhog) && rhow > 0.0 && std::isfinite(rhow))) return std::numeric_limits<double>::quiet_NaN();
        double scaled_rhog = rhog * diagnostic_scale;
        if (!(scaled_rhog > 0.0 && std::isfinite(scaled_rhog))) return std::numeric_limits<double>::quiet_NaN();
        double mixture = 1.0 / ((1.0 - Z) / scaled_rhog + Z / rhow);
        if (!(mixture > 0.0 && std::isfinite(mixture))) return std::numeric_limits<double>::quiet_NaN();
        return mixture;
    } catch (const std::exception& e) {
        if (first_gradient_callback_error.empty()) first_gradient_callback_error = e.what();
        return std::numeric_limits<double>::quiet_NaN();
    } catch (...) {
        if (first_gradient_callback_error.empty()) first_gradient_callback_error = "unknown error";
        return std::numeric_limits<double>::quiet_NaN();
    }
}
int main(){gas.r=.2;water.r=2.;for(double scale:{.95,.97,.99,1.,1.01,1.03,1.05}){diagnostic_scale=scale;for(double z:{0.,.5,1.}){law.z=z;double x=gradient_density(1e8,350.,12.);double expected=1./((1-z)/(.2*scale)+z/2.);assert(std::abs(x/expected-1)<1e-12);}}law.z=0.;water.bad=true;assert(std::isfinite(gradient_density(1e8,350.,12.)));water.bad=false;law.z=1.;gas.bad=true;assert(std::isfinite(gradient_density(1e8,350.,12.)));gas.bad=false;law.z=.5;gas.bad=true;assert(std::isnan(gradient_density(1e8,350.,12.)));assert(!first_gradient_callback_error.empty());gas.bad=false;assert(std::isnan(gradient_density(-1,350,12)));for(const char*v:{"0","nan","abc","1.5","1.03oops"}){setenv("TOI_DIAGNOSTIC_GAS_SCALE",v,1);bool bad=false;try{read_diagnostic_scale();}catch(...){bad=true;}assert(bad);}unsetenv("TOI_DIAGNOSTIC_GAS_SCALE");assert(read_diagnostic_scale()==1.);std::cout<<"PASS SYNTHETIC callback AVL/endpoints/guess-not-Z/exceptions/invalid-scale\n";}
