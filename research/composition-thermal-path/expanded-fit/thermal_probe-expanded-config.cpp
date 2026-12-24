#include <iostream>
#include <fstream>
#include <iomanip>
#include <cmath>
#include <string>
#include <cstdlib>
#include <cstring>
#include <stdexcept>
#include <limits>
#include <vector>
#include <algorithm>

#include "hhe_potential.h"

extern "C" void h2ofit_(double*, double*, double*, double*, double*, double*, double*, double*, double*, double*);

namespace {

struct WaterState {
    double rho;
    double P;
    double T;
    double s;
    double u;
    double cv;
    double cp;
    double alpha;
    double nabla_ad;
};

WaterState water_at_rho_T(double rhoSI, double T) {
    if (!(rhoSI > 0.0) || !(T > 0.0)) {
        throw std::runtime_error("Water query requires positive rho and T");
    }
    double RHO = rhoSI / 1000.0;
    double PnkT = 0.0, FNkT = 0.0, UNkT = 0.0, CV = 0.0, CHIT = 0.0, CHIR = 0.0, PMbar = 0.0, USPEC = 0.0;
    double Tloc = T;
    h2ofit_(&RHO, &Tloc, &PnkT, &FNkT, &UNkT, &CV, &CHIT, &CHIR, &PMbar, &USPEC);
    
    double P = PMbar * 1.0e11;
    double u = USPEC * 1.0e-4;
    double s = (UNkT - FNkT) * 1385.745;
    double cv = CV * 1385.745;
    
    if (!(P > 0.0) || !(cv > 0.0) || !(CHIR > 0.0) || !(rhoSI > 0.0) || !(T > 0.0)) {
        throw std::runtime_error("Water EOS returned non-positive P, cv, CHIR, rho, or T");
    }
    
    double cp = cv + P / (rhoSI * T) * (CHIT * CHIT) / CHIR;
    double alpha = CHIT / (CHIR * T);
    double nabla_ad = P * alpha / (rhoSI * cp);
    
    if (!(cp > 0.0) || !(alpha > 0.0) || !(nabla_ad > 0.0)) {
        throw std::runtime_error("Water derived cp, alpha, or nabla_ad non-positive");
    }
    
    WaterState ws;
    ws.rho = rhoSI;
    ws.P = P;
    ws.T = T;
    ws.s = s;
    ws.u = u;
    ws.cv = cv;
    ws.cp = cp;
    ws.alpha = alpha;
    ws.nabla_ad = nabla_ad;
    return ws;
}

WaterState water_at_P_T(double P, double T) {
    if (!(P > 0.0) || !(T > 0.0)) {
        throw std::runtime_error("Water PT query requires positive P and T");
    }
    
    const double rho_lo = 700.0;
    const double rho_hi = 6000.0;
    const int N = 65;
    std::vector<double> rhos(N);
    std::vector<double> pressures(N);
    
    for (int i = 0; i < N; ++i) {
        double frac = static_cast<double>(i) / static_cast<double>(N - 1);
        rhos[i] = rho_lo + frac * (rho_hi - rho_lo);
        pressures[i] = water_at_rho_T(rhos[i], T).P;
    }
    
    // Check monotonicity
    for (int i = 1; i < N; ++i) {
        if (!(pressures[i] > pressures[i-1])) {
            throw std::runtime_error("Water pressure not monotonic in rho at given T");
        }
    }
    
    if (P < pressures.front() || P > pressures.back()) {
        throw std::runtime_error("Water pressure outside bracketed rho range at given T");
    }
    
    // Bisection on rho
    double lo = rho_lo;
    double hi = rho_hi;
    double P_lo = pressures.front();
    double P_hi = pressures.back();
    
    for (int iter = 0; iter < 100; ++iter) {
        double mid = 0.5 * (lo + hi);
        double P_mid = water_at_rho_T(mid, T).P;
        if (std::abs(P_mid - P) / P < 1.0e-10) {
            return water_at_rho_T(mid, T);
        }
        if (P_mid < P) {
            lo = mid;
            P_lo = P_mid;
        } else {
            hi = mid;
            P_hi = P_mid;
        }
    }
    
    double rho_final = 0.5 * (lo + hi);
    WaterState ws = water_at_rho_T(rho_final, T);
    if (std::abs(ws.P - P) / P > 1.0e-8) {
        throw std::runtime_error("Water bisection failed to converge");
    }
    return ws;
}

struct HHeState {
    double rho;
    double P;
    double T;
    double s;
    double u;
    double cv;
    double cp;
    double alpha;
    double nabla_ad;
};

HHeState hhe_at_P_T(double P, double T, HHePotential& hhe) {
    if (!(P > 0.0) || !(T > 0.0)) {
        throw std::runtime_error("HHe query requires positive P and T");
    }
    
    const double rho_lo = 79.43282347242823;
    const double rho_hi = 3981.0717055349774;
    
    // Use HHePotential's at_pressure with table limits
    ThermoState ts = hhe.at_pressure(P, T, rho_lo, rho_hi);
    
    if (!(ts.rho > 0.0) || !(ts.P > 0.0) || !(ts.cv > 0.0) || !(ts.cp > 0.0) || !(ts.alpha > 0.0) || !(ts.nabla_ad > 0.0)) {
        throw std::runtime_error("HHe EOS returned non-positive values");
    }
    
    HHeState hs;
    hs.rho = ts.rho;
    hs.P = ts.P;
    hs.T = T;
    hs.s = ts.s;
    hs.u = ts.u;
    hs.cv = ts.cv;
    hs.cp = ts.cp;
    hs.alpha = ts.alpha;
    hs.nabla_ad = ts.nabla_ad;
    return hs;
}

struct MixedState {
    double rho;
    double cp;
    double alpha;
    double nabla_ad;
};

MixedState mix_states(const HHeState& g, const WaterState& w, double Z, double P) {
    if (Z < 0.0 || Z > 1.0) {
        throw std::runtime_error("Z must be in [0,1]");
    }
    if (Z == 0.0) {
        MixedState ms;
        ms.rho = g.rho;
        ms.cp = g.cp;
        ms.alpha = g.alpha;
        ms.nabla_ad = g.nabla_ad;
        return ms;
    }
    if (Z == 1.0) {
        MixedState ms;
        ms.rho = w.rho;
        ms.cp = w.cp;
        ms.alpha = w.alpha;
        ms.nabla_ad = w.nabla_ad;
        return ms;
    }
    
    double v = (1.0 - Z) / g.rho + Z / w.rho;
    double rho = 1.0 / v;
    double cp = (1.0 - Z) * g.cp + Z * w.cp;
    double alpha = ((1.0 - Z) * g.alpha / g.rho + Z * w.alpha / w.rho) / v;
    double nabla_ad = alpha * P / (rho * cp);
    
    MixedState ms;
    ms.rho = rho;
    ms.cp = cp;
    ms.alpha = alpha;
    ms.nabla_ad = nabla_ad;
    return ms;
}

MixedState evaluate_mixture(double P, double T, double Z, HHePotential& hhe) {
    try {
        if (Z == 0.0) {
            HHeState g = hhe_at_P_T(P, T, hhe);
            return mix_states(g, WaterState(), Z, P);
        } else if (Z == 1.0) {
            WaterState w = water_at_P_T(P, T);
            return mix_states(HHeState(), w, Z, P);
        } else {
            HHeState g = hhe_at_P_T(P, T, hhe);
            WaterState w = water_at_P_T(P, T);
            return mix_states(g, w, Z, P);
        }
    } catch (const std::exception& e) {
        throw std::runtime_error("Query failed at P=" + std::to_string(P) + " Pa, T=" + 
                                std::to_string(T) + " K, Z=" + std::to_string(Z) + 
                                ": " + e.what());
    }
}

double compute_nabla(double P, double T, double Z, HHePotential& hhe) {
    MixedState ms = evaluate_mixture(P, T, Z, hhe);
    return ms.nabla_ad;
}

struct RK4Step {
    double P;
    double T;
    double Z;
    double rho;
    double cp;
    double alpha;
    double nabla_ad;
};

std::vector<RK4Step> integrate_path(double P_start, double T_start, double P_end, double Z, double dlnP, HHePotential& hhe) {
    std::vector<RK4Step> steps;
    
    double lnP_start = std::log(P_start);
    double lnP_end = std::log(P_end);
    double x = lnP_start;
    double y = std::log(T_start);
    
    // Initial state
    MixedState ms0 = evaluate_mixture(P_start, T_start, Z, hhe);
    RK4Step init;
    init.P = P_start;
    init.T = T_start;
    init.Z = Z;
    init.rho = ms0.rho;
    init.cp = ms0.cp;
    init.alpha = ms0.alpha;
    init.nabla_ad = ms0.nabla_ad;
    steps.push_back(init);
    
    int max_steps = 100000;
    int step_count = 0;
    
    while (x < lnP_end - 1e-15) {
        double h = dlnP;
        if (x + h > lnP_end) {
            h = lnP_end - x;
        }
        
        // RK4 for y' = nabla(P, T, Z)
        auto f = [&](double lnP, double lnT) -> double {
            double P = std::exp(lnP);
            double T = std::exp(lnT);
            return compute_nabla(P, T, Z, hhe);
        };
        
        double k1 = f(x, y);
        double k2 = f(x + 0.5 * h, y + 0.5 * h * k1);
        double k3 = f(x + 0.5 * h, y + 0.5 * h * k2);
        double k4 = f(x + h, y + h * k3);
        
        double y_new = y + (h / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4);
        double x_new = x + h;
        
        double P_new = std::exp(x_new);
        double T_new = std::exp(y_new);
        
        MixedState ms = evaluate_mixture(P_new, T_new, Z, hhe);
        
        RK4Step step;
        step.P = P_new;
        step.T = T_new;
        step.Z = Z;
        step.rho = ms.rho;
        step.cp = ms.cp;
        step.alpha = ms.alpha;
        step.nabla_ad = ms.nabla_ad;
        steps.push_back(step);
        
        x = x_new;
        y = y_new;
        step_count++;
        if (step_count > max_steps) {
            throw std::runtime_error("Too many integration steps");
        }
    }
    
    return steps;
}

bool file_exists(const std::string& filename) {
    std::ifstream f(filename.c_str());
    return f.good();
}

} // namespace

int main(int argc, char* argv[]) {
    if (argc != 9) {
        std::cerr << "Usage: " << argv[0] << " hhetable PstartPa TstartK PendPa Z dlnP outputcsv label" << std::endl;
        return 1;
    }
    
    try {
        std::string hhetable = argv[1];
        double P_start = std::stod(argv[2]);
        double T_start = std::stod(argv[3]);
        double P_end = std::stod(argv[4]);
        double Z = std::stod(argv[5]);
        double dlnP = std::stod(argv[6]);
        std::string outputcsv = argv[7];
        std::string label = argv[8];
        
        // Validate inputs
        if (!std::isfinite(P_start) || !std::isfinite(T_start) || !std::isfinite(P_end) || 
            !std::isfinite(Z) || !std::isfinite(dlnP)) {
            throw std::runtime_error("All numeric inputs must be finite");
        }
        if (!(P_start > 0.0) || !(T_start > 0.0) || !(P_end > 0.0) || !(dlnP > 0.0)) {
            throw std::runtime_error("Pstart, Tstart, Pend, dlnP must be positive");
        }
        if (!(Z >= 0.0 && Z <= 1.0)) {
            throw std::runtime_error("Z must be in [0,1]");
        }
        if (!(P_end > P_start)) {
            throw std::runtime_error("Pend must be greater than Pstart");
        }
        if (!(dlnP <= 0.05)) {
            throw std::runtime_error("dlnP must be <= 0.05");
        }
        if (file_exists(outputcsv)) {
            throw std::runtime_error("Output file already exists: " + outputcsv);
        }
        
        HHePotential hhe(hhetable);
        
        std::vector<RK4Step> steps = integrate_path(P_start, T_start, P_end, Z, dlnP, hhe);
        
        // Write to temporary file first, then rename
        std::string tempfile = outputcsv + ".tmp";
        std::ofstream out(tempfile.c_str());
        if (!out.is_open()) {
            throw std::runtime_error("Cannot open temporary output file: " + tempfile);
        }
        
        out << "P_bar,T_K,Z,rho_kg_m3,cp_J_kg_K,alpha_per_K,nabla_ad\n";
        out << std::setprecision(17);
        
        for (const auto& step : steps) {
            out << step.P / 1.0e5 << ","
                << step.T << ","
                << step.Z << ","
                << step.rho << ","
                << step.cp << ","
                << step.alpha << ","
                << step.nabla_ad << "\n";
        }
        
        out.close();
        if (!out.good()) {
            throw std::runtime_error("Error writing temporary output file");
        }
        
        // Atomic rename
        if (std::rename(tempfile.c_str(), outputcsv.c_str()) != 0) {
            std::remove(tempfile.c_str());
            throw std::runtime_error("Cannot rename temporary file to final output");
        }
        
        std::cout << "THERMAL_PATH_COMPUTED_NOT_PLANET_OR_PHASE_CERTIFIED" << std::endl;
        std::cout << label << std::endl;
        std::cout << steps.size() << std::endl;
        
        return 0;
    }
    catch (const std::exception& e) {
        std::cerr << "Error: " << e.what() << std::endl;
        return 1;
    }
}
