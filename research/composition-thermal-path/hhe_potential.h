#ifndef HHE_POTENTIAL_H
#define HHE_POTENTIAL_H

#include <vector>
#include <string>
#include <fstream>
#include <sstream>
#include <stdexcept>
#include <cmath>
#include <algorithm>
#include <limits>

struct ThermoState {
    double rho, P, s, u, cv, cp, alpha, nabla_ad;
};

class HHePotential {
public:
explicit HHePotential(const std::string& path) {
    std::ifstream file(path.c_str());
    if (!file.is_open()) {
        throw std::runtime_error("Cannot open file: " + path);
    }
    
    long long nt_ll, nr_ll;
    if (!(file >> nt_ll >> nr_ll)) {
        throw std::runtime_error("Failed to read dimensions");
    }
    
    if (nt_ll < 3 || nr_ll < 3 || nt_ll > 10000 || nr_ll > 10000) {
        throw std::runtime_error("Dimensions out of range");
    }
    
    size_t nt = static_cast<size_t>(nt_ll);
    size_t nr = static_cast<size_t>(nr_ll);
    
    if (nt > std::numeric_limits<size_t>::max() / nr) {
        throw std::runtime_error("Dimension multiplication overflow");
    }
    size_t total = nt * nr;
    
    if (total > std::numeric_limits<size_t>::max() / 9) {
        throw std::runtime_error("Data size overflow");
    }
    size_t data_size = total * 9;
    
    if (data_size > 10000000) {
        throw std::runtime_error("Data size exceeds limit");
    }
    
    std::vector<double> T_read(nt);
    for (size_t i = 0; i < nt; ++i) {
        if (!(file >> T_read[i])) {
            throw std::runtime_error("Failed to read T axis");
        }
        if (!std::isfinite(T_read[i]) || T_read[i] <= 0.0) {
            throw std::runtime_error("Invalid T value");
        }
        if (i > 0 && T_read[i] <= T_read[i-1]) {
            throw std::runtime_error("T axis not strictly increasing");
        }
    }
    
    std::vector<double> rho_read(nr);
    for (size_t i = 0; i < nr; ++i) {
        if (!(file >> rho_read[i])) {
            throw std::runtime_error("Failed to read rho axis");
        }
        if (!std::isfinite(rho_read[i]) || rho_read[i] <= 0.0) {
            throw std::runtime_error("Invalid rho value");
        }
        if (i > 0 && rho_read[i] <= rho_read[i-1]) {
            throw std::runtime_error("Rho axis not strictly increasing");
        }
    }
    
    std::vector<double> data_read;
    data_read.reserve(data_size);
    double val;
    size_t count = 0;
    while (file >> val) {
        if (!std::isfinite(val)) {
            throw std::runtime_error("Non-finite data value");
        }
        data_read.push_back(val);
        ++count;
        if (count > data_size) {
            throw std::runtime_error("Too many data values");
        }
    }
    
    if (count != data_size) {
        throw std::runtime_error("Incorrect number of data values");
    }
    
    if (file.bad()) {
        throw std::runtime_error("I/O error while reading data");
    }
    
    NT = static_cast<int>(nt);
    NR = static_cast<int>(nr);
    T = T_read;
    rho = rho_read;
    data = data_read;
}

    ThermoState at_density(double rhoSI, double TSI) const {
        if (!(rhoSI > 0.0) || !(TSI > 0.0)) throw std::runtime_error("HHePotential: rho and T must be positive");
        if (TSI < T.front() || TSI > T.back()) throw std::runtime_error("HHePotential: T outside table domain");
        if (rhoSI < rho.front() || rhoSI > rho.back()) throw std::runtime_error("HHePotential: rho outside table domain");

        double x = std::log(TSI);
        double y = std::log(rhoSI);

        int it = find_cell(T, TSI);
        int ir = find_cell(rho, rhoSI);

        double tx = (x - std::log(T[it])) / (std::log(T[it+1]) - std::log(T[it]));
        double ty = (y - std::log(rho[ir])) / (std::log(rho[ir+1]) - std::log(rho[ir]));

        long double q = 0.0L, qx = 0.0L, qy = 0.0L, qxx = 0.0L, qxy = 0.0L, qyy = 0.0L;

        // anchor: q at node (it, ir)
        long double anchor = (long double)get_nodal(it, ir, 0, 0);

        // subtract anchor from four q00 nodal entries
        long double q00_ll = (long double)get_nodal(it, ir, 0, 0) - anchor;
        long double q00_lr = (long double)get_nodal(it, ir+1, 0, 0) - anchor;
        long double q00_rl = (long double)get_nodal(it+1, ir, 0, 0) - anchor;
        long double q00_rr = (long double)get_nodal(it+1, ir+1, 0, 0) - anchor;

        // basis functions for x direction
        long double bxL[6], bxR[6];
        long double dbxL[6], dbxR[6];
        long double ddbxL[6], ddbxR[6];
        compute_basis(tx, bxL, bxR, dbxL, dbxR, ddbxL, ddbxR);

        // basis functions for y direction
        long double byL[6], byR[6];
        long double dbyL[6], dbyR[6];
        long double ddbyL[6], ddbyR[6];
        compute_basis(ty, byL, byR, dbyL, dbyR, ddbyL, ddbyR);

        long double hx = std::log(T[it+1]) - std::log(T[it]);
        long double hy = std::log(rho[ir+1]) - std::log(rho[ir]);

        // accumulate contributions from 2x2 nodes, 3x3 derivative orders
        for (int nx = 0; nx < 2; ++nx) {
            for (int ny = 0; ny < 2; ++ny) {
                int node_i = it + nx;
                int node_j = ir + ny;
                long double* bx = nx == 0 ? bxL : bxR;
                long double* by = ny == 0 ? byL : byR;
                long double* dbx = nx == 0 ? dbxL : dbxR;
                long double* dby = ny == 0 ? dbyL : dbyR;
                long double* ddbx = nx == 0 ? ddbxL : ddbxR;
                long double* ddby = ny == 0 ? ddbyL : ddbyR;

                for (int kx = 0; kx < 3; ++kx) {
                    for (int ky = 0; ky < 3; ++ky) {
                        long double val = (long double)get_nodal(node_i, node_j, kx, ky);
                        if (kx == 0 && ky == 0) {
                            // use adjusted q00
                            if (nx == 0 && ny == 0) val = q00_ll;
                            else if (nx == 0 && ny == 1) val = q00_lr;
                            else if (nx == 1 && ny == 0) val = q00_rl;
                            else val = q00_rr;
                        }
                        long double wx = bx[kx] * std::pow(hx, kx);
                        long double wy = by[ky] * std::pow(hy, ky);
                        q += val * wx * wy;

                        // qx: derivative wrt x (logT)
                        long double dwx = dbx[kx] * std::pow(hx, kx) * (1.0L / hx);
                        qx += val * dwx * wy;

                        // qy: derivative wrt y (logrho)
                        long double dwy = dby[ky] * std::pow(hy, ky) * (1.0L / hy);
                        qy += val * wx * dwy;

                        // qxx
                        long double ddwx = ddbx[kx] * std::pow(hx, kx) * (1.0L / (hx*hx));
                        qxx += val * ddwx * wy;

                        // qxy
                        qxy += val * dwx * dwy;

                        // qyy
                        long double ddwy = ddby[ky] * std::pow(hy, ky) * (1.0L / (hy*hy));
                        qyy += val * wx * ddwy;
                    }
                }
            }
        }

        q += anchor;

        double q_d = (double)q;
        double qx_d = (double)qx;
        double qy_d = (double)qy;
        double qxx_d = (double)qxx;
        double qxy_d = (double)qxy;
        double qyy_d = (double)qyy;

        double s = -q_d - qx_d;
        double u = -TSI * qx_d;
        double cv = -qx_d - qxx_d;
        double P = rhoSI * TSI * qy_d;
        double dPdT = rhoSI * (qy_d + qxy_d);
        double dPdrho = TSI * (qy_d + qyy_d);

        if (!(P > 0.0) || !(dPdrho > 0.0) || !(cv > 0.0)) {
            throw std::runtime_error("HHePotential: invalid thermodynamic state (P, dPdrho, cv must be positive)");
        }

        double cp = cv + TSI * dPdT * dPdT / (rhoSI * rhoSI * dPdrho);
        if (!(cp > 0.0)) throw std::runtime_error("HHePotential: invalid cp");
        double alpha = dPdT / (rhoSI * dPdrho);
        double nabla = P * alpha / (rhoSI * cp);

        if (!std::isfinite(s) || !std::isfinite(u) || !std::isfinite(cv) || !std::isfinite(cp) ||
            !std::isfinite(alpha) || !std::isfinite(nabla) || !std::isfinite(P) || !std::isfinite(dPdrho)) {
            throw std::runtime_error("HHePotential: non-finite thermodynamic quantity");
        }

        ThermoState st;
        st.rho = rhoSI;
        st.P = P;
        st.s = s;
        st.u = u;
        st.cv = cv;
        st.cp = cp;
        st.alpha = alpha;
        st.nabla_ad = nabla;
        return st;
    }

    ThermoState at_pressure(double PPa, double TSI, double rho_lo, double rho_hi) const {
        if (!(PPa > 0.0) || !(TSI > 0.0)) throw std::runtime_error("HHePotential: P and T must be positive");
        if (!(rho_lo > 0.0) || !(rho_hi > 0.0) || rho_lo >= rho_hi) throw std::runtime_error("HHePotential: invalid density bracket");
        if (rho_lo < rho.front() || rho_hi > rho.back()) throw std::runtime_error("HHePotential: density bracket outside table");
        if (TSI < T.front() || TSI > T.back()) throw std::runtime_error("HHePotential: T outside table domain");

        // sample 65 log density states
        double log_lo = std::log(rho_lo);
        double log_hi = std::log(rho_hi);
        std::vector<double> log_rhos(65);
        std::vector<double> pressures(65);
        for (int i = 0; i < 65; ++i) {
            double frac = i / 64.0;
            double lr = log_lo + frac * (log_hi - log_lo);
            double r = std::exp(lr);
            log_rhos[i] = lr;
            ThermoState st = at_density(r, TSI);
            pressures[i] = st.P;
            if (i > 0 && pressures[i] <= pressures[i-1]) {
                throw std::runtime_error("HHePotential: pressure not strictly increasing in bracket");
            }
        }
        if (PPa < pressures.front() || PPa > pressures.back()) {
            throw std::runtime_error("HHePotential: target pressure outside bracket endpoint pressures");
        }

        // bisection in log density
        double a = log_lo, b = log_hi;
        double Pa = pressures.front(), Pb = pressures.back();
        for (int iter = 0; iter < 100; ++iter) {
            double mid = 0.5 * (a + b);
            ThermoState st_mid = at_density(std::exp(mid), TSI);
            double Pmid = st_mid.P;
            if (std::abs(Pmid - PPa) / PPa <= 1e-10) {
                return st_mid;
            }
            if (Pmid < PPa) {
                a = mid;
                Pa = Pmid;
            } else {
                b = mid;
                Pb = Pmid;
            }
        }
        throw std::runtime_error("HHePotential: bisection failed to converge");
    }

private:
    int NT, NR;
    std::vector<double> T, rho;
    std::vector<double> data; // NT*NR*3*3

    double get_nodal(int it, int ir, int kx, int ky) const {
        size_t idx = ((size_t)it * NR + ir) * 9 + kx * 3 + ky;
        return data[idx];
    }

    static int find_cell(const std::vector<double>& grid, double val) {
        // grid strictly increasing, val within [front, back]
        auto it = std::lower_bound(grid.begin(), grid.end(), val);
        if (it == grid.begin()) return 0;
        if (it == grid.end()) return (int)grid.size() - 2;
        int idx = (int)(it - grid.begin());
        if (val == grid[idx]) return idx < (int)grid.size()-1 ? idx : idx-1;
        return idx - 1;
    }

static void compute_basis(long double t,long double* L,long double* R,long double* dL,long double* dR,long double* ddL,long double* ddR){
    static const long double coeffL[3][6] = {
        {1.0L,0.0L,0.0L,-10.0L,15.0L,-6.0L},
        {0.0L,1.0L,0.0L,-6.0L,8.0L,-3.0L},
        {0.0L,0.0L,0.5L,-1.5L,1.5L,-0.5L}
    };
    static const long double coeffR[3][6] = {
        {0.0L,0.0L,0.0L,10.0L,-15.0L,6.0L},
        {0.0L,0.0L,0.0L,-4.0L,7.0L,-3.0L},
        {0.0L,0.0L,0.0L,0.5L,-1.0L,0.5L}
    };
    long double t2 = t*t;
    long double t3 = t2*t;
    long double t4 = t3*t;
    long double t5 = t4*t;
    long double tp[6] = {1.0L,t,t2,t3,t4,t5};
    long double d1p[6] = {0.0L,1.0L,2.0L*t,3.0L*t2,4.0L*t3,5.0L*t4};
    long double d2p[6] = {0.0L,0.0L,2.0L,6.0L*t,12.0L*t2,20.0L*t3};
    for(int i=0;i<3;i++){
        long double v=0.0L,dv=0.0L,ddv=0.0L;
        for(int j=0;j<6;j++){
            v += coeffL[i][j]*tp[j];
            dv += coeffL[i][j]*d1p[j];
            ddv += coeffL[i][j]*d2p[j];
        }
        L[i]=v; dL[i]=dv; ddL[i]=ddv;
        v=0.0L; dv=0.0L; ddv=0.0L;
        for(int j=0;j<6;j++){
            v += coeffR[i][j]*tp[j];
            dv += coeffR[i][j]*d1p[j];
            ddv += coeffR[i][j]*d2p[j];
        }
        R[i]=v; dR[i]=dv; ddR[i]=ddv;
    }
}
};

#endif