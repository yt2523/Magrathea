#ifndef THERMO_GRID_H
#define THERMO_GRID_H

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <limits>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

class ThermoGrid {
public:
    struct Value {
        double cp;
        double entropy_nabla;
    };

    ThermoGrid(const std::string& path, bool water) : water_(water) {
        std::ifstream in(path.c_str());
        if (!in) throw std::runtime_error("ThermoGrid: cannot open file");

        struct Node {
            double x, y;
            double cp, sp, S;
            int phase;
        };

        std::vector<Node> nodes;
        std::vector<double> xs_raw, ys_raw;
        const std::size_t ncol = water_ ? 11u : 10u;

        std::string line;
        while (std::getline(in, line)) {
            std::istringstream ss(line);
            std::vector<std::string> tok;
            std::string t;
            while (ss >> t) tok.push_back(t);
            if (tok.empty()) continue;

            const char* p = tok[0].c_str();
            char* end = nullptr;
            double first = std::strtod(p, &end);

            if (end == p) continue; // nonnumeric first token: header/comment
            if (end != p + tok[0].size() || !std::isfinite(first))
                throw std::runtime_error("ThermoGrid: malformed numeric first token");

            if (tok.size() != ncol)
                throw std::runtime_error("ThermoGrid: wrong number of numeric columns");

            Node n;
            if (water_) {
                double vals[10];
                for (int i = 0; i < 10; ++i) {
                    if (!parse_double(tok[i], vals[i]))
                        throw std::runtime_error("ThermoGrid: invalid water numeric field");
                }

                int phase = 0;
                if (!parse_int(tok[10], phase))
                    throw std::runtime_error("ThermoGrid: invalid water phaseID");

                const double P_Pa = vals[0];
                const double T_K = vals[1];
                if (!(P_Pa > 0.0) || !(T_K > 0.0))
                    throw std::runtime_error("ThermoGrid: water P,T must be positive");

                n.x = std::log(P_Pa * 10.0);
                n.y = std::log(T_K);
                n.S = vals[4];
                n.cp = 0.0;
                n.sp = 0.0;
                n.phase = phase;

                if (!std::isfinite(n.x) || !std::isfinite(n.y) || !std::isfinite(n.S))
                    throw std::runtime_error("ThermoGrid: non-finite water coordinate/data");
            } else {
                double vals[10];
                for (int i = 0; i < 10; ++i) {
                    if (!parse_double(tok[i], vals[i]))
                        throw std::runtime_error("ThermoGrid: invalid HHe numeric field");
                }

                const double x = (vals[1] + 10.0) * std::log(10.0);
                const double y = vals[0] * std::log(10.0);
                const double S = std::pow(10.0, vals[4]);
                const double cp_node = S * 1.0e6 * vals[7];
                const double sp_node = S * 1.0e6 * vals[8];

                if (!std::isfinite(x) || !std::isfinite(y) ||
                    !std::isfinite(cp_node) || !std::isfinite(sp_node))
                    throw std::runtime_error("ThermoGrid: non-finite HHe coordinate/derived data");

                n.x = x;
                n.y = y;
                n.cp = cp_node;
                n.sp = sp_node;
                n.S = 0.0;
                n.phase = 0;
            }

            nodes.push_back(n);
            xs_raw.push_back(n.x);
            ys_raw.push_back(n.y);
        }

        if (nodes.empty()) throw std::runtime_error("ThermoGrid: no data");

        xs_ = xs_raw;
        ys_ = ys_raw;
        std::sort(xs_.begin(), xs_.end());
        std::sort(ys_.begin(), ys_.end());
        xs_.erase(std::unique(xs_.begin(), xs_.end()), xs_.end());
        ys_.erase(std::unique(ys_.begin(), ys_.end()), ys_.end());


        if (xs_.size() < 2 || ys_.size() < 2)
            throw std::runtime_error("ThermoGrid: need at least two nodes per axis");

        if (nodes.size() != xs_.size() * ys_.size())
            throw std::runtime_error("ThermoGrid: missing/extra grid nodes");

        const std::size_t ny = ys_.size();
        std::vector<char> occupied(nodes.size(), 0);

        if (water_) {
            S_.assign(nodes.size(), 0.0);
            phase_.assign(nodes.size(), 0);
        } else {
            cp_.assign(nodes.size(), 0.0);
            sp_.assign(nodes.size(), 0.0);
        }

        for (std::size_t i = 0; i < nodes.size(); ++i) {
            std::vector<double>::const_iterator ix =
                std::lower_bound(xs_.begin(), xs_.end(), nodes[i].x);
            std::vector<double>::const_iterator iy =
                std::lower_bound(ys_.begin(), ys_.end(), nodes[i].y);

            if (ix == xs_.end() || iy == ys_.end() ||
                *ix != nodes[i].x || *iy != nodes[i].y)
                throw std::runtime_error("ThermoGrid: node coordinate not on sorted axis");

            const std::size_t idx = (ix - xs_.begin()) * ny + (iy - ys_.begin());
            if (occupied[idx])
                throw std::runtime_error("ThermoGrid: duplicate grid node");

            occupied[idx] = 1;
            if (water_) {
                S_[idx] = nodes[i].S;
                phase_[idx] = nodes[i].phase;
            } else {
                cp_[idx] = nodes[i].cp;
                sp_[idx] = nodes[i].sp;
            }
        }
    }

    Value evaluate(double P_cgs, double T_K) const {
        if (!(P_cgs > 0.0) || !(T_K > 0.0) ||
            !std::isfinite(P_cgs) || !std::isfinite(T_K))
            throw std::runtime_error("ThermoGrid: P,T must be positive finite");

        double x = std::log(P_cgs);
        double y = std::log(T_K);

        int ix, iy;
        double wx, wy;
        locate(x, xs_, ix, wx);
        locate(y, ys_, iy, wy);

        const std::size_t ny = ys_.size();
        const std::size_t i00 = ix * ny + iy;
        const std::size_t i01 = i00 + 1;
        const std::size_t i10 = (ix + 1) * ny + iy;
        const std::size_t i11 = i10 + 1;

        Value out;

        if (!water_) {
            const double cp00 = cp_[i00], cp01 = cp_[i01];
            const double cp10 = cp_[i10], cp11 = cp_[i11];
            const double sp00 = sp_[i00], sp01 = sp_[i01];
            const double sp10 = sp_[i10], sp11 = sp_[i11];

            if (!(std::isfinite(cp00) && std::isfinite(cp01) &&
                  std::isfinite(cp10) && std::isfinite(cp11) &&
                  cp00 > 0.0 && cp01 > 0.0 &&
                  cp10 > 0.0 && cp11 > 0.0))
                throw std::runtime_error("ThermoGrid: nonpositive/nonfinite cp corner");

            if (!(std::isfinite(sp00) && std::isfinite(sp01) &&
                  std::isfinite(sp10) && std::isfinite(sp11)))
                throw std::runtime_error("ThermoGrid: nonfinite sp corner");

            const double cp = bilinear(cp00, cp01, cp10, cp11, wx, wy);
            const double sp = bilinear(sp00, sp01, sp10, sp11, wx, wy);

            if (!(std::isfinite(cp) && cp > 0.0) || !std::isfinite(sp))
                throw std::runtime_error("ThermoGrid: invalid interpolated cp/sp");

            out.cp = cp;
            out.entropy_nabla = -sp / cp;
        } else {
            const int ph00 = phase_[i00], ph01 = phase_[i01];
            const int ph10 = phase_[i10], ph11 = phase_[i11];

            if (!(ph00 == ph01 && ph01 == ph10 && ph10 == ph11))
                throw std::runtime_error("ThermoGrid: phase-straddling cell");

            const double S00 = S_[i00], S01 = S_[i01];
            const double S10 = S_[i10], S11 = S_[i11];

            const double dx = xs_[ix + 1] - xs_[ix];
            const double dy = ys_[iy + 1] - ys_[iy];

            const double dSdy =
                ((1.0 - wx) * (S01 - S00) + wx * (S11 - S10)) / dy;
            const double dSdx =
                ((1.0 - wy) * (S10 - S00) + wy * (S11 - S01)) / dx;

            if (!(std::isfinite(dSdy) && dSdy > 0.0) || !std::isfinite(dSdx))
                throw std::runtime_error("ThermoGrid: invalid water entropy derivatives");

            out.cp = dSdy;
            out.entropy_nabla = -dSdx / dSdy;

            if (!std::isfinite(out.entropy_nabla))
                throw std::runtime_error("ThermoGrid: nonfinite entropy_nabla");
        }

        return out;
    }

private:
    bool water_;
    std::vector<double> xs_, ys_;
    std::vector<double> cp_, sp_;  // HHe only
    std::vector<double> S_;        // water only
    std::vector<int> phase_;       // water only

    static bool parse_double(const std::string& s, double& v) {
        const char* p = s.c_str();
        char* e = nullptr;
        v = std::strtod(p, &e);
        return e != p && e == p + s.size() && std::isfinite(v);
    }

    static bool parse_int(const std::string& s, int& v) {
        const char* p = s.c_str();
        char* e = nullptr;
        long long val = std::strtoll(p, &e, 10);
        if (e != p && e == p + s.size() &&
            val >= std::numeric_limits<int>::min() &&
            val <= std::numeric_limits<int>::max()) {
            v = static_cast<int>(val);
            return true;
        }
        return false;
    }

    static double bilinear(double f00, double f01, double f10, double f11,
                           double wx, double wy) {
        return (1.0 - wx) * (1.0 - wy) * f00 +
               (1.0 - wx) * wy * f01 +
               wx * (1.0 - wy) * f10 +
               wx * wy * f11;
    }

    void locate(double& v, const std::vector<double>& axis,
                int& idx, double& w) const {
        const double eps = std::numeric_limits<double>::epsilon();

        double tol = 8.0 * eps * std::max(1.0, std::abs(axis.front()));
        if (v < axis.front()) {
            if (v >= axis.front() - tol) v = axis.front();
            else throw std::runtime_error("ThermoGrid: query below axis minimum");
        }

        tol = 8.0 * eps * std::max(1.0, std::abs(axis.back()));
        if (v > axis.back()) {
            if (v <= axis.back() + tol) v = axis.back();
            else throw std::runtime_error("ThermoGrid: query above axis maximum");
        }

        if (v <= axis.front()) {
            idx = 0;
            w = 0.0;
            return;
        }

        if (v >= axis.back()) {
            idx = static_cast<int>(axis.size()) - 2;
            w = 1.0;
            return;
        }

        std::vector<double>::const_iterator it =
            std::upper_bound(axis.begin(), axis.end(), v);
        idx = static_cast<int>(it - axis.begin()) - 1;
        w = (v - axis[idx]) / (axis[idx + 1] - axis[idx]);
    }
};

#endif
