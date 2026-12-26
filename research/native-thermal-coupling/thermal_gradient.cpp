#include <iostream>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>
#include <cmath>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <algorithm>
#include <iomanip>

#define main uniform_probe_entry
#include "expanded-fit/thermal_probe-expanded-config.cpp"
#undef main

#include "gradient_law.h"

namespace {
    struct GradThermalState {
        double P_pa;
        double T_K;
        double Z;
        double rho;
        double cp;
        double alpha;
        double nabla_ad;
    };
    
    struct GradThermoState {
        double P_pa;
        double T_K;
        double Z;
        double dZ_dlnP;
        double chiZ;
        double delta;
        double B;
        double nabla_ad;
        double nabla_T;
        double Ledoux_margin;
        double eta;
    };
    
    bool grad_file_exists(const std::string& path) {
        std::ifstream f(path.c_str());
        return f.good();
    }
    
    std::string format_17(double val) {
        std::ostringstream oss;
        oss << std::setprecision(17) << val;
        return oss.str();
    }
    
    double str_to_double(const char* str, const std::string& name) {
        char* endptr = nullptr;
        double val = std::strtod(str, &endptr);
        if (endptr == str || *endptr != '\0' || !std::isfinite(val)) {
            std::cerr << "Invalid numeric value for " << name << ": " << str << std::endl;
            std::exit(1);
        }
        return val;
    }
    
    void validate_grad_state(const GradThermoState& state, const std::string& context) {
        if (!std::isfinite(state.chiZ) || !std::isfinite(state.B) || 
            !std::isfinite(state.nabla_T) || !std::isfinite(state.Ledoux_margin) ||
            !std::isfinite(state.delta) || state.delta <= 0.0) {
            throw std::runtime_error("Invalid gradient state at " + context);
        }
    }
}

int grad_run(int argc, char* argv[]) {
    if (argc != 14) {
        std::cerr << "Usage: " << argv[0] << " hhetable PstartPa TstartK PendPa shape Zout Zin PloPa PhiPa eta dlnP outputcsv label" << std::endl;
        return 1;
    }
    
    std::string hhetable = argv[1];
    double PstartPa = str_to_double(argv[2], "PstartPa");
    double TstartK = str_to_double(argv[3], "TstartK");
    double PendPa = str_to_double(argv[4], "PendPa");
    std::string shape = argv[5];
    double Zout = str_to_double(argv[6], "Zout");
    double Zin = str_to_double(argv[7], "Zin");
    double PloPa = str_to_double(argv[8], "PloPa");
    double PhiPa = str_to_double(argv[9], "PhiPa");
    double eta = str_to_double(argv[10], "eta");
    double dlnP = str_to_double(argv[11], "dlnP");
    std::string outputcsv = argv[12];
    std::string label = argv[13];
    
    if (Zout < 0.0 || Zout > 1.0 || Zin < 0.0 || Zin > 1.0 || Zout > Zin) {
        std::cerr << "Invalid Z bounds: 0 <= Zout <= Zin <= 1 required" << std::endl;
        return 1;
    }
    if (PstartPa <= 0.0 || PendPa <= 0.0 || PendPa <= PstartPa) {
        std::cerr << "Invalid pressure bounds: positive and Pend > Pstart required" << std::endl;
        return 1;
    }
    if (TstartK <= 0.0) {
        std::cerr << "Invalid temperature: Tstart > 0 required" << std::endl;
        return 1;
    }
    if (PloPa <= 0.0 || PhiPa <= 0.0) {
        std::cerr << "Invalid pressure bounds: Plo and Phi must be positive" << std::endl;
        return 1;
    }
    if (eta < 0.0 || eta >= 1.0) {
        std::cerr << "Invalid eta: 0 <= eta < 1 required" << std::endl;
        return 1;
    }
    if (dlnP <= 0.0 || dlnP > 0.05) {
        std::cerr << "Invalid dlnP: 0 < dlnP <= 0.05 required" << std::endl;
        return 1;
    }
    if (grad_file_exists(outputcsv) || grad_file_exists(outputcsv + ".thermo.csv")) {
        std::cerr << "Output files already exist" << std::endl;
        return 1;
    }
    
    HHePotential hhe(hhetable);
    GradientLaw law(shape, Zout, Zin, PloPa * 10.0, PhiPa * 10.0);
    
    double lnP_start = std::log(PstartPa);
    double lnP_end = std::log(PendPa);
    double lnT = std::log(TstartK);
    double lnP = lnP_start;
    
    std::vector<GradThermalState> thermal_states;
    std::vector<GradThermoState> thermo_states;
    
    auto compute_grad_state = [&](double lnP_val, double lnT_val) -> GradThermoState {
        double P_val = std::exp(lnP_val);
        double T_val = std::exp(lnT_val);
        double Z_val = law.Z(P_val * 10.0);
        double dZ_val = law.dZ_dlnP(P_val * 10.0);
        
        MixedState m = evaluate_mixture(P_val, T_val, Z_val, hhe);
        double delta_val = m.alpha * T_val;
        
        double chiZ_val = 0.0;
        double B_val = 0.0;
        
        if (dZ_val != 0.0) {
            WaterState w = water_at_P_T(P_val, T_val);
            HHeState g = hhe_at_P_T(P_val, T_val, hhe);
            chiZ_val = m.rho * (1.0 / g.rho - 1.0 / w.rho);
            B_val = chiZ_val * dZ_val / delta_val;
        }
        
        double nabla_T_val = m.nabla_ad + eta * B_val;
        double Ledoux_margin_val = m.nabla_ad + B_val - nabla_T_val;
        
        GradThermoState state = {P_val, T_val, Z_val, dZ_val, chiZ_val, delta_val, B_val, m.nabla_ad, nabla_T_val, Ledoux_margin_val, eta};
        validate_grad_state(state, "state computation");
        return state;
    };
    
    GradThermoState init_thermo = compute_grad_state(lnP, lnT);
    GradThermalState init_thermal = {init_thermo.P_pa, init_thermo.T_K, init_thermo.Z, 
                                     evaluate_mixture(init_thermo.P_pa, init_thermo.T_K, init_thermo.Z, hhe).rho,
                                     evaluate_mixture(init_thermo.P_pa, init_thermo.T_K, init_thermo.Z, hhe).cp,
                                     evaluate_mixture(init_thermo.P_pa, init_thermo.T_K, init_thermo.Z, hhe).alpha,
                                     init_thermo.nabla_ad};
    
    thermal_states.push_back(init_thermal);
    thermo_states.push_back(init_thermo);
    
    int max_steps = 100000;
    int step_count = 0;
    
    while (lnP < lnP_end - 1e-15 && step_count < max_steps) {
        double remaining = lnP_end - lnP;
        double step = std::min(dlnP, remaining);
        
        double lnPlo = std::log(PloPa);
        double lnPhi = std::log(PhiPa);
        
        if (lnPlo > lnP && lnPlo < lnP + step) {
            step = lnPlo - lnP;
        }
        if (lnPhi > lnP && lnPhi < lnP + step) {
            step = lnPhi - lnP;
        }
        
        if (step <= 0.0) {
            throw std::runtime_error("Non-positive integration step encountered");
        }
        
        auto compute_nabla = [&](double lnP_val, double lnT_val) {
            GradThermoState state = compute_grad_state(lnP_val, lnT_val);
            return state.nabla_T;
        };
        
        double k1 = compute_nabla(lnP, lnT);
        double k2 = compute_nabla(lnP + 0.5 * step, lnT + 0.5 * step * k1);
        double k3 = compute_nabla(lnP + 0.5 * step, lnT + 0.5 * step * k2);
        double k4 = compute_nabla(lnP + step, lnT + step * k3);
        
        lnT += (step / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4);
        lnP += step;
        
        GradThermoState thermo = compute_grad_state(lnP, lnT);
        MixedState mix = evaluate_mixture(thermo.P_pa, thermo.T_K, thermo.Z, hhe);
        GradThermalState thermal = {thermo.P_pa, thermo.T_K, thermo.Z, mix.rho, mix.cp, mix.alpha, thermo.nabla_ad};
        
        thermal_states.push_back(thermal);
        thermo_states.push_back(thermo);
        
        step_count++;
    }
    
    if (step_count >= max_steps) {
        std::cerr << "Maximum step count exceeded" << std::endl;
        return 1;
    }
    
    std::ofstream thermal_file(outputcsv);
    if (!thermal_file.is_open()) {
        std::cerr << "Failed to open output file: " << outputcsv << std::endl;
        return 1;
    }
    
    thermal_file << "P_bar,T_K,Z,rho_kg_m3,cp_J_kg_K,alpha_per_K,nabla_ad\n";
    for (const auto& state : thermal_states) {
        thermal_file << format_17(state.P_pa / 1e5) << ","
                     << format_17(state.T_K) << ","
                     << format_17(state.Z) << ","
                     << format_17(state.rho) << ","
                     << format_17(state.cp) << ","
                     << format_17(state.alpha) << ","
                     << format_17(state.nabla_ad) << "\n";
    }
    thermal_file.close();
    if (!thermal_file.good()) {
        throw std::runtime_error("Failed to write thermal output file");
    }
    
    std::ofstream thermo_file(outputcsv + ".thermo.csv");
    if (!thermo_file.is_open()) {
        std::cerr << "Failed to open thermo output file" << std::endl;
        return 1;
    }
    
    thermo_file << "P_bar,T_K,Z,dZ_dlnP,chiZ,delta,B,nabla_ad,nabla_T,Ledoux_margin,eta\n";
    for (const auto& state : thermo_states) {
        thermo_file << format_17(state.P_pa / 1e5) << ","
                    << format_17(state.T_K) << ","
                    << format_17(state.Z) << ","
                    << format_17(state.dZ_dlnP) << ","
                    << format_17(state.chiZ) << ","
                    << format_17(state.delta) << ","
                    << format_17(state.B) << ","
                    << format_17(state.nabla_ad) << ","
                    << format_17(state.nabla_T) << ","
                    << format_17(state.Ledoux_margin) << ","
                    << format_17(state.eta) << "\n";
    }
    thermo_file.close();
    if (!thermo_file.good()) {
        throw std::runtime_error("Failed to write thermo output file");
    }
    
    std::cout << "THERMAL_GRADIENT_PATH_COMPUTED_PARAMETERIZED_NOT_FULL_FLUX" << std::endl;
    
    return 0;
}

int main(int argc, char* argv[]) {
    try {
        return grad_run(argc, argv);
    } catch (const std::exception& e) {
        std::cerr << "Error: " << e.what() << std::endl;
        return 1;
    } catch (...) {
        std::cerr << "Unknown error occurred" << std::endl;
        return 1;
    }
}
