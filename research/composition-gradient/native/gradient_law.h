#ifndef GRADIENT_LAW_H
#define GRADIENT_LAW_H

#include <cmath>
#include <stdexcept>
#include <string>

class GradientLaw {
public:
    GradientLaw(const std::string& shape, double zout, double zin, double plo, double phi)
        : shape_(shape), zout_(zout), zin_(zin), plo_(plo), phi_(phi)
    {
        if (!std::isfinite(zout) || !std::isfinite(zin) || !std::isfinite(plo) || !std::isfinite(phi)) {
            throw std::invalid_argument("GradientLaw: all parameters must be finite");
        }
        if (zout < 0.0 || zout > zin || zin > 1.0) {
            throw std::invalid_argument("GradientLaw: require 0 <= zout <= zin <= 1");
        }
        if (!(plo > 0.0) || !(phi > plo)) {
            throw std::invalid_argument("GradientLaw: require 0 < plo < phi");
        }
        if (shape != "linear" && shape != "smooth") {
            throw std::invalid_argument("GradientLaw: shape must be 'linear' or 'smooth'");
        }
        ln_plo_ = std::log(plo);
        ln_phi_ = std::log(phi);
        ln_ratio_ = ln_phi_ - ln_plo_;
    }

    double Z(double P) const {
        if (!std::isfinite(P) || P <= 0.0) {
            throw std::invalid_argument("GradientLaw::Z: P must be positive and finite");
        }
        if (P <= plo_) return zout_;
        if (P >= phi_) return zin_;
        double lnP = std::log(P);
        double t = (lnP - ln_plo_) / ln_ratio_;
        if (shape_ == "linear") {
            return zout_ + (zin_ - zout_) * t;
        } else {
            return zout_ + (zin_ - zout_) * (3.0 * t * t - 2.0 * t * t * t);
        }
    }

    double dZ_dlnP(double P) const {
        if (!std::isfinite(P) || P <= 0.0) {
            throw std::invalid_argument("GradientLaw::dZ_dlnP: P must be positive and finite");
        }
        if (P <= plo_ || P >= phi_) return 0.0;
        double lnP = std::log(P);
        double t = (lnP - ln_plo_) / ln_ratio_;
        double dzdt;
        if (shape_ == "linear") {
            dzdt = zin_ - zout_;
        } else {
            dzdt = (zin_ - zout_) * (6.0 * t - 6.0 * t * t);
        }
        return dzdt / ln_ratio_;
    }

private:
    std::string shape_;
    double zout_;
    double zin_;
    double plo_;
    double phi_;
    double ln_plo_;
    double ln_phi_;
    double ln_ratio_;
};

#endif // GRADIENT_LAW_H
