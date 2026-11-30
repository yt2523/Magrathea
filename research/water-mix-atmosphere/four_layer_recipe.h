#ifndef FOUR_LAYER_RECIPE_H
#define FOUR_LAYER_RECIPE_H

#include <string>
#include <vector>
#include <stdexcept>
#include <cmath>
#include <limits>

#include "hydro.h"
#include "phase.h"
#include "EOSlist.h"
#include "tp_profile.h"
#include "volatile_mixture.h"
#include "four_layer_budget.h"

extern EOS* Gas_hhe;
extern EOS* H2O_AQUA;
extern PhaseDgm core, water1, atm_hhe_prescribed;

extern void configure_prescribed_hhe_audit();

static VolatileMixture* active_four_mixture = nullptr;
static EOS* active_four_eos = nullptr;
static std::string first_four_callback_error;
static int four_thermal_calls = 0;

double four_density(double P, double T, double guess) {
    if (active_four_mixture == nullptr) {
        if (first_four_callback_error.empty()) {
            first_four_callback_error = "active_four_mixture is null";
        }
        return std::numeric_limits<double>::quiet_NaN();
    }
    try {
        return active_four_mixture->density(P, T);
    } catch (const std::exception& e) {
        if (first_four_callback_error.empty()) {
            first_four_callback_error = e.what();
        }
        return std::numeric_limits<double>::quiet_NaN();
    } catch (...) {
        if (first_four_callback_error.empty()) {
            first_four_callback_error = "unknown exception in four_density";
        }
        return std::numeric_limits<double>::quiet_NaN();
    }
}

double four_unavailable_gradient(double, double, double&) {
    ++four_thermal_calls;
    if (first_four_callback_error.empty()) {
        first_four_callback_error = "no mixture thermal gradient in prescribed TP model";
    }
    return std::numeric_limits<double>::quiet_NaN();
}

EOS* four_selector(double, double) {
    return active_four_eos;
}

hydro* run_four_recipe(const FourLayerBudget& b, bool tight, TPProfile& tp, VolatileMixture& mix, EOS& mixEOS) {
    if (b.fe <= 0.20001) {
        throw std::invalid_argument("restricted native implementation requires fitting mass inside core");
    }

    active_four_mixture = &mix;
    active_four_eos = &mixEOS;
    first_four_callback_error.clear();
    four_thermal_calls = 0;

    tp.set_include_water(true);
    tp.set_include_inner_water(true);

    verbose = false;

    if (tight) {
        ode_eps_rel0 = 1e-8;
        ode_eps_rel1 = 1e-11;
        ode_eps_rel2 = 1e-11;
        R_eps_rel = 2e-6;
        fit_eps_rel = 1e-7;
    } else {
        ode_eps_rel0 = 1e-7;
        ode_eps_rel1 = 1e-10;
        ode_eps_rel2 = 1e-10;
        R_eps_rel = 2e-5;
        fit_eps_rel = 1e-5;
    }

    const double Psurface = 1e5;
    double Tsurface = tp.at_cgs(Psurface).temperature_K;

    mixEOS.modify_dTdP(four_unavailable_gradient);
    mixEOS.set_audit_id("Mix_AVL");

    configure_prescribed_hhe_audit();

    std::vector<PhaseDgm> components = {core, water1, PhaseDgm("mixed", four_selector), atm_hhe_prescribed};
    std::vector<double> masses = b.masses();
    std::vector<double> gaps = {0.0, 0.0, 0.0, Tsurface};
    std::vector<double> average_rhos = {10.0, 2.0, 2.0, 0.2};

    return fitting_method(components, masses, gaps, average_rhos, Psurface, false, &tp);
}

#endif // FOUR_LAYER_RECIPE_H
