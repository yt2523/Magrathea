#ifndef VOLATILE_MIXTURE_H
#define VOLATILE_MIXTURE_H

#include "EOS.h"
#include "thermo_grid.h"
#include <memory>
#include <cmath>
#include <stdexcept>
#include <string>

// cp-weighted native-gradient approximation, not guaranteed entropy consistent; density mixing does not prove miscibility.
class VolatileMixture {
public:
    struct Diagnostic {
        double cp_g, cp_w;
        double nabla_entropy_g, nabla_entropy_w;
        double nabla_native_g, nabla_native_w;
    };

        VolatileMixture(EOS& gas, EOS& water, double Z)
        : gas_eos_(gas), water_eos_(water), Z_(Z)
    {
        if (!(Z >= 0.0 && Z <= 1.0)) {
            throw std::invalid_argument("Z must be in [0,1]");
        }
    }

VolatileMixture(EOS& gas, EOS& water, double Z,
                    const std::string& rawHHe, const std::string& rawAQUA)
        : gas_eos_(gas), water_eos_(water), Z_(Z) {
        if (!std::isfinite(Z) || Z < 0.0 || Z > 1.0) {
            throw std::invalid_argument("Z must be finite and in [0,1]");
        }
        if (Z > 0.0 && Z < 1.0) {
            gas_thermo_.reset(new ThermoGrid(rawHHe, false));
            water_thermo_.reset(new ThermoGrid(rawAQUA, true));
        }
    }

    double density(double P_cgs, double T) const {
        validate_input(P_cgs, T);
        if (Z_ == 0.0) {
            validate_domain(gas_eos_, P_cgs, T);
            double value = gas_eos_.density(P_cgs, T, 0.0); validate_positive_finite(value,"gas density"); return value;
        }
        if (Z_ == 1.0) {
            validate_domain(water_eos_, P_cgs, T);
            double value = water_eos_.density(P_cgs, T, 0.0); validate_positive_finite(value,"water density"); return value;
        }
        validate_domain(gas_eos_, P_cgs, T);
        validate_domain(water_eos_, P_cgs, T);
        double rho_g = gas_eos_.density(P_cgs, T, 0.0);
        double rho_w = water_eos_.density(P_cgs, T, 0.0);
        validate_positive_finite(rho_g, "gas density");
        validate_positive_finite(rho_w, "water density");
        return 1.0 / ((1.0 - Z_) / rho_g + Z_ / rho_w);
    }

    double gradient(double P_cgs, double T) const {
        if (Z_ > 0.0 && Z_ < 1.0 && (!gas_thermo_ || !water_thermo_)) {
            throw std::logic_error("Thermal data not loaded: density-only mixture");
        }

        validate_input(P_cgs, T);
        if (Z_ == 0.0) {
            validate_domain(gas_eos_, P_cgs, T);
            double rho_guess = gas_eos_.density(P_cgs, T, 0.0); validate_positive_finite(rho_guess,"gas density");
            double grad = gas_eos_.dTdP_S(P_cgs / 1e10, T, rho_guess);
            validate_positive_finite(grad, "gas gradient");
            return grad;
        }
        if (Z_ == 1.0) {
            validate_domain(water_eos_, P_cgs, T);
            double rho_guess = water_eos_.density(P_cgs, T, 0.0); validate_positive_finite(rho_guess,"water density");
            double grad = water_eos_.dTdP_S(P_cgs / 1e10, T, rho_guess);
            validate_positive_finite(grad, "water gradient");
            return grad;
        }
        validate_domain(gas_eos_, P_cgs, T);
        validate_domain(water_eos_, P_cgs, T);
        double rho_g = gas_eos_.density(P_cgs, T, 0.0);
        double rho_w = water_eos_.density(P_cgs, T, 0.0);
        validate_positive_finite(rho_g, "gas density");
        validate_positive_finite(rho_w, "water density");
        double rho_guess_g = rho_g;
        double rho_guess_w = rho_w;
        double grad_g = gas_eos_.dTdP_S(P_cgs / 1e10, T, rho_guess_g);
        double grad_w = water_eos_.dTdP_S(P_cgs / 1e10, T, rho_guess_w);
        validate_positive_finite(grad_g, "gas gradient");
        validate_positive_finite(grad_w, "water gradient");
        double cp_g = gas_thermo_->evaluate(P_cgs, T).cp;
        double cp_w = water_thermo_->evaluate(P_cgs, T).cp;
        validate_positive_finite(cp_g, "gas cp");
        validate_positive_finite(cp_w, "water cp");
        double result = ((1.0 - Z_) * cp_g * grad_g + Z_ * cp_w * grad_w) /
                        ((1.0 - Z_) * cp_g + Z_ * cp_w);
        validate_positive_finite(result, "mixture gradient");
        return result;
    }

    Diagnostic diagnostic(double P_cgs, double T) const {
        if (Z_ > 0.0 && Z_ < 1.0 && (!gas_thermo_ || !water_thermo_)) {
            throw std::logic_error("Thermal data not loaded: density-only mixture");
        }

        if (Z_ <= 0.0 || Z_ >= 1.0) {
            throw std::logic_error("diagnostic only valid for interior Z");
        }
        validate_input(P_cgs, T);
        validate_domain(gas_eos_, P_cgs, T);
        validate_domain(water_eos_, P_cgs, T);
        double rho_g = gas_eos_.density(P_cgs, T, 0.0);
        double rho_w = water_eos_.density(P_cgs, T, 0.0);
        validate_positive_finite(rho_g, "gas density");
        validate_positive_finite(rho_w, "water density");
        double rho_guess_g = rho_g;
        double rho_guess_w = rho_w;
        double grad_g = gas_eos_.dTdP_S(P_cgs / 1e10, T, rho_guess_g);
        double grad_w = water_eos_.dTdP_S(P_cgs / 1e10, T, rho_guess_w);
        validate_positive_finite(grad_g, "gas gradient");
        validate_positive_finite(grad_w, "water gradient");
        Diagnostic diag;
        diag.cp_g = gas_thermo_->evaluate(P_cgs, T).cp;
        diag.cp_w = water_thermo_->evaluate(P_cgs, T).cp;
        diag.nabla_entropy_g = gas_thermo_->evaluate(P_cgs, T).entropy_nabla;
        diag.nabla_entropy_w = water_thermo_->evaluate(P_cgs, T).entropy_nabla;
        diag.nabla_native_g = grad_g * (P_cgs / 1e10) / T;
        diag.nabla_native_w = grad_w * (P_cgs / 1e10) / T;
        return diag;
    }

private:
    EOS& gas_eos_;
    EOS& water_eos_;
    double Z_;
    std::unique_ptr<ThermoGrid> gas_thermo_;
    std::unique_ptr<ThermoGrid> water_thermo_;

    static void validate_input(double P, double T) {
        if (!std::isfinite(P) || P <= 0.0 || !std::isfinite(T) || T <= 0.0) {
            throw std::invalid_argument("P and T must be positive finite");
        }
    }

    static void validate_domain(const EOS& eos, double P, double T) {
        if (!eos.table_domain_contains(P, T)) {
            throw std::out_of_range("P,T outside EOS table domain");
        }
    }

    static void validate_positive_finite(double value, const char* name) {
        if (!std::isfinite(value) || value <= 0.0) {
            throw std::runtime_error(std::string(name) + " must be positive finite");
        }
    }
};

#endif
