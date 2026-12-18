#include "gradient_law.h"
#include <cassert>
#include <cmath>
#include <limits>
#include <iostream>
int main(){
 GradientLaw a("linear",.1,.9,1e9,1e12), b("smooth",.1,.9,1e9,1e12), c("smooth",.42,.42,1e9,1e12);
 assert(a.Z(1e8)==.1 && a.Z(1e13)==.9);assert(std::abs(a.Z(std::sqrt(1e21))-.5)<1e-14);assert(std::abs(b.Z(std::sqrt(1e21))-.5)<1e-14);
 assert(b.dZ_dlnP(1e9)==0 && b.dZ_dlnP(1e12)==0);assert(c.Z(3e10)==.42 && c.dZ_dlnP(3e10)==0);
 for(int i=0;i<1000;i++){double p=std::exp(std::log(1e8)+i*.015);assert(a.Z(p)>=.1 && a.Z(p)<=.9);assert(a.dZ_dlnP(p)>=0);double h=1e-5;double d=(b.Z(p*std::exp(h))-b.Z(p/std::exp(h)))/(2*h);assert(std::abs(d-b.dZ_dlnP(p))<2e-7);}
 int n=0;try{GradientLaw x("bad",0,1,1,2);}catch(...){n++;}try{GradientLaw x("linear",.9,.1,1,2);}catch(...){n++;}try{GradientLaw x("linear",0,1,2,2);}catch(...){n++;}try{GradientLaw x("linear",-1,1,1,2);}catch(...){n++;}try{GradientLaw x("linear",0,1,1,std::numeric_limits<double>::infinity());}catch(...){n++;}try{a.Z(0);}catch(...){n++;}assert(n==6);
 std::cout<<"PASS gradient bounds, derivative, constant, invalid; no planet\n";
}
