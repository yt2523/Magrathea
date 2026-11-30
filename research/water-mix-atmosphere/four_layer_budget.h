#ifndef FOUR_LAYER_BUDGET_H
#define FOUR_LAYER_BUDGET_H

#include <vector>
#include <cmath>
#include <stdexcept>

// Four-layer composition bookkeeping:
// Slot 0: Fe core
// Slot 1: pure water layer
// Slot 2: mixed water/HHe layer
// Slot 3: HHe atmosphere
// Global composition differs from local Z in mixed layer
struct FourLayerBudget {
    double mass_earth;    // total mass in Earth masses
    double fe;            // global Fe fraction
    double water;         // global water fraction
    double hhe;           // global HHe fraction
    double water_to_mix;  // fraction of water in mixed layer
    double hhe_to_mix;    // fraction of HHe in mixed layer

    FourLayerBudget(double mass_earth_, double fe_, double water_, double hhe_,
                    double water_to_mix_, double hhe_to_mix_)
        : mass_earth(mass_earth_), fe(fe_), water(water_), hhe(hhe_),
          water_to_mix(water_to_mix_), hhe_to_mix(hhe_to_mix_) {
        // Validate mass
        if (!std::isfinite(mass_earth) || mass_earth <= 0.0) {
            throw std::invalid_argument("mass_earth must be finite and positive");
        }
        // Validate fractions
        if (!std::isfinite(fe) || fe < 0.0 ||
            !std::isfinite(water) || water < 0.0 ||
            !std::isfinite(hhe) || hhe < 0.0) {
            throw std::invalid_argument("composition fractions must be finite and non-negative");
        }
        if (std::abs(fe + water + hhe - 1.0) > 1e-12) {
            throw std::invalid_argument("composition fractions must sum to 1");
        }
        // Validate split fractions
        if (!std::isfinite(water_to_mix) || water_to_mix < 0.0 || water_to_mix > 1.0 ||
            !std::isfinite(hhe_to_mix) || hhe_to_mix < 0.0 || hhe_to_mix > 1.0) {
            throw std::invalid_argument("split fractions must be finite and in [0,1]");
        }
    }

    // Returns layer masses in Earth masses
    std::vector<double> masses() const {
        std::vector<double> m(4);
        m[0] = mass_earth * fe;
        m[1] = mass_earth * water * (1.0 - water_to_mix);
        m[2] = mass_earth * (water * water_to_mix + hhe * hhe_to_mix);
        m[3] = mass_earth * hhe * (1.0 - hhe_to_mix);
        return m;
    }

    // Local Z (water fraction) in mixed layer
    double mixed_Z() const {
        double water_mass = water * water_to_mix;
        double hhe_mass = hhe * hhe_to_mix;
        double denom = water_mass + hhe_mass;
        if (denom > 0.0) {
            return water_mass / denom;
        }
        return 0.0;  // absent mixture
    }

    // Reconstructed water mass (Earth masses)
    double water_mass() const {
        std::vector<double> m = masses();
        return m[1] + mixed_Z() * m[2];
    }

    // Reconstructed HHe mass (Earth masses)
    double hhe_mass() const {
        std::vector<double> m = masses();
        return m[3] + (1.0 - mixed_Z()) * m[2];
    }
};

#endif // FOUR_LAYER_BUDGET_H
