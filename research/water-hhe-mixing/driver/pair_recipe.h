#ifndef PAIR_RECIPE_H
#define PAIR_RECIPE_H

#include "hydro.h"
#include "phase.h"
#include "EOSlist.h"
#include "tp_profile.h"
#include "volatile_mixture.h"
#include <limits>
#include <iostream>
#include <string>

extern EOS* Gas_hhe;
extern EOS* H2O_AQUA;
extern PhaseDgm core, mant, water1, atm_hhe_prescribed;

void configure_prescribed_hhe_audit();

static VolatileMixture* active_pair_mixture = nullptr;
static EOS* active_pair_eos = nullptr;
static std::string first_pair_callback_error;

double pair_density(double Pcgs, double T, double guess) {
    try {
        return active_pair_mixture->density(Pcgs, T);
    } catch (const std::exception& e) {
        if (first_pair_callback_error.empty()) first_pair_callback_error = e.what();
        return std::numeric_limits<double>::quiet_NaN();
    }
}

double pair_gradient(double Pcgs, double T, double& rho) {
    try {
        rho = active_pair_mixture->density(Pcgs, T);
        return active_pair_mixture->gradient(Pcgs, T) / 1e10;
    } catch (const std::exception& e) {
        if (first_pair_callback_error.empty()) first_pair_callback_error = e.what();
        return std::numeric_limits<double>::quiet_NaN();
    }
}

EOS* pair_selector(double, double) {
    return active_pair_eos;
}

hydro* run_pair_recipe(bool mixed, bool tight, TPProfile& tp,
                       VolatileMixture& mixture, EOS& mixture_eos) {
    active_pair_mixture = &mixture;
    active_pair_eos = &mixture_eos;
    first_pair_callback_error.clear();

    tp.set_include_water(true);
    verbose = false;

    ode_eps_rel0 = tight ? 1e-8 : 1e-7;
    ode_eps_rel1 = tight ? 1e-11 : 1e-10;
    ode_eps_rel2 = tight ? 1e-11 : 1e-10;
    R_eps_rel = tight ? 2e-6 : 2e-5;
    fit_eps_rel = tight ? 1e-7 : 1e-5;

    double P_surface = 1e5;
    double T_surface = tp.at_cgs(P_surface).temperature_K;

    double M_total = 8.04;
    double Fe_frac = 0.2991;
    double H2O_frac = 0.6979;
    double HHe_frac = 0.003;

    std::vector<PhaseDgm> components_A = {core, mant, water1, atm_hhe_prescribed};
    std::vector<double> masses_A = {M_total * Fe_frac, 0.0, M_total * H2O_frac, M_total * HHe_frac};

    PhaseDgm mixed_phase("mixed", pair_selector);
    std::vector<PhaseDgm> components_B = {core, mant, water1, mixed_phase};
    std::vector<double> masses_B = {M_total * Fe_frac, 0.0, 0.0, M_total * (H2O_frac + HHe_frac)};

    std::vector<double> gaps = {0.0, 0.0, 0.0, T_surface};
    std::vector<double> average_rhos = {10.0, 5.0, 2.0, 0.2};

    mixture_eos.modify_dTdP(pair_gradient);
    mixture_eos.set_audit_id("Mix_AVL");

    configure_prescribed_hhe_audit();

    if (mixed) {
        return fitting_method(components_B, masses_B, gaps, average_rhos, P_surface, false, &tp);
    } else {
        return fitting_method(components_A, masses_A, gaps, average_rhos, P_surface, false, &tp);
    }
}

// TEST_FIXED_COMMON_TP: conditional forced homogeneity, not entropy consistency or miscibility proof.

#endif
