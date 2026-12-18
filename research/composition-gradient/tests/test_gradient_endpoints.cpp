#define main gradient_native_cli_main
#include "tests/test_gradient.cpp"
#undef main
#include <cassert>
int main(){gsl_set_error_handler_off();configure_prescribed_hhe_audit();
 double points[3][2]={{1e5,350},{1e10,1000},{1e12,3000}};
 for(auto &q:points){double P=q[0],T=q[1];
  GradientLaw a("linear",0,0,1e8,1e13);active_gradient_law=&a;double g=Gas_hhe->density(P,T,-1);assert(std::abs(gradient_density(P,T,-1)/g-1)<1e-13);
  GradientLaw b("smooth",1,1,1e8,1e13);active_gradient_law=&b;double w=H2O_AQUA->density(P,T,-1);assert(std::abs(gradient_density(P,T,-1)/w-1)<1e-13);
 }
 std::cout<<"PASS actual gradient density callback Z=0/1 restores pure EOS at3states; no planet fit\n";
}
