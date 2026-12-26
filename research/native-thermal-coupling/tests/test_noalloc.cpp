#include <atomic>
#include <cstdlib>
#include <new>
static std::atomic<size_t> count_new(0);
void*operator new(std::size_t n){count_new++;void*p=std::malloc(n);if(!p)throw std::bad_alloc();return p;}
void operator delete(void*p) noexcept{std::free(p);}
#include "deep_curve.h"
#include <iostream>
#include <cassert>
int main(int argc,char**argv){assert(argc==2);DeepCurve c;c.load(argv[1]);double x0=std::log(c.minP()),dx=std::log(c.maxP())-x0,sum=0;for(int i=0;i<2;i++){double P=std::exp(x0+.5*dx);sum+=c.density(P,c.temperature(P),c.composition(P));}count_new=0;for(int i=0;i<100000;i++){double P=std::exp(x0+double((i%999)+1)/1000*dx);sum+=c.density(P,c.temperature(P),c.composition(P));}size_t used=count_new.load();std::cout<<"{\"queries\":100000,\"dynamic_allocations\":"<<used<<",\"checksum\":"<<sum<<"}\n";return used==0?0:1;}
