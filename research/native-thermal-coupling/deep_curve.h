#ifndef DEEP_CURVE_H
#define DEEP_CURVE_H

#include <string>
#include <vector>
#include <cmath>
#include <cstdlib>
#include <cerrno>
#include <stdexcept>
#include <algorithm>
#include <sstream>
#include <fstream>
#include <iostream>
#include <limits>

class DeepCurve {
public:
    struct Node {
        double P_bar;
        double T_K;
        double Z;
        double rho_kg_m3;
        double cp_J_kg_K;
        double alpha_per_K;
        double nabla_ad;
    };

    DeepCurve() : nodes_(), lnP_bar_(), lnrho_gcm3_(), 
                  density_calls(0), temperature_rejected(0),
                  max_temperature_deviation(0.0), max_Z_deviation(0.0) {
        reset_counters();
    }

    void load(const std::string& filename) {
        reset_counters();
        nodes_.clear();
        lnP_bar_.clear();
        lnrho_gcm3_.clear();
        
        std::ifstream file(filename.c_str(), std::ios::binary);
        if (!file.is_open()) {
            throw std::runtime_error("DeepCurve::load: Cannot open file: " + filename);
        }
        
        std::string line;
        size_t line_number = 0;
        if (!getline(file, line)) {
            throw std::runtime_error("Missing CSV header");
        }
        if (!line.empty() && line.back() == '\r') {
            line.pop_back();
        }
        if (line != "P_bar,T_K,Z,rho_kg_m3,cp_J_kg_K,alpha_per_K,nabla_ad") {
            throw std::runtime_error("Invalid CSV header");
        }
        double prev_P = -std::numeric_limits<double>::infinity();
        double prev_Z = -std::numeric_limits<double>::infinity();
        
        while (std::getline(file, line)) {
            line_number++;
            
            // Handle CRLF line endings
            if (!line.empty() && line[line.length() - 1] == '\r') {
                line.erase(line.length() - 1);
            }
            
            // Skip empty lines
            if (line.empty()) continue;
            
            if (std::count(line.begin(), line.end(), ',') != 6 || line.back() == ',') {
                throw std::runtime_error("exact7cols required");
            }
            // Parse CSV line
            std::vector<std::string> fields;
            std::stringstream ss(line);
            std::string field;
            
            while (std::getline(ss, field, ',')) {
                fields.push_back(field);
            }
            
            // Check for exactly 7 fields
            if (fields.size() != 7) {
                throw std::runtime_error("DeepCurve::load: Line " + std::to_string(line_number) + 
                                        " has " + std::to_string(fields.size()) + 
                                        " fields, expected 7");
            }
            
            // Parse each field
            Node node;
            char* endptr = nullptr;
            errno = 0;
            
            // Parse P_bar
            node.P_bar = std::strtod(fields[0].c_str(), &endptr);
            if (errno != 0 || endptr == fields[0].c_str() || *endptr != '\0' || 
                !std::isfinite(node.P_bar) || node.P_bar <= 0.0) {
                throw std::runtime_error("DeepCurve::load: Invalid P_bar on line " + std::to_string(line_number));
            }
            
            // Parse T_K
            errno = 0;
            node.T_K = std::strtod(fields[1].c_str(), &endptr);
            if (errno != 0 || endptr == fields[1].c_str() || *endptr != '\0' || 
                !std::isfinite(node.T_K) || node.T_K <= 0.0) {
                throw std::runtime_error("DeepCurve::load: Invalid T_K on line " + std::to_string(line_number));
            }
            
            // Parse Z
            errno = 0;
            node.Z = std::strtod(fields[2].c_str(), &endptr);
            if (errno != 0 || endptr == fields[2].c_str() || *endptr != '\0' || 
                !std::isfinite(node.Z) || node.Z < 0.0 || node.Z > 1.0) {
                throw std::runtime_error("DeepCurve::load: Invalid Z on line " + std::to_string(line_number));
            }
            
            // Parse rho_kg_m3
            errno = 0;
            node.rho_kg_m3 = std::strtod(fields[3].c_str(), &endptr);
            if (errno != 0 || endptr == fields[3].c_str() || *endptr != '\0' || 
                !std::isfinite(node.rho_kg_m3) || node.rho_kg_m3 <= 0.0) {
                throw std::runtime_error("DeepCurve::load: Invalid rho_kg_m3 on line " + std::to_string(line_number));
            }
            
            // Parse cp_J_kg_K
            errno = 0;
            node.cp_J_kg_K = std::strtod(fields[4].c_str(), &endptr);
            if (errno != 0 || endptr == fields[4].c_str() || *endptr != '\0' || 
                !std::isfinite(node.cp_J_kg_K) || node.cp_J_kg_K <= 0.0) {
                throw std::runtime_error("DeepCurve::load: Invalid cp_J_kg_K on line " + std::to_string(line_number));
            }
            
            // Parse alpha_per_K
            errno = 0;
            node.alpha_per_K = std::strtod(fields[5].c_str(), &endptr);
            if (errno != 0 || endptr == fields[5].c_str() || *endptr != '\0' || 
                !std::isfinite(node.alpha_per_K) || node.alpha_per_K <= 0.0) {
                throw std::runtime_error("DeepCurve::load: Invalid alpha_per_K on line " + std::to_string(line_number));
            }
            
            // Parse nabla_ad
            errno = 0;
            node.nabla_ad = std::strtod(fields[6].c_str(), &endptr);
            if (errno != 0 || endptr == fields[6].c_str() || *endptr != '\0' || 
                !std::isfinite(node.nabla_ad) || node.nabla_ad <= 0.0) {
                throw std::runtime_error("DeepCurve::load: Invalid nabla_ad on line " + std::to_string(line_number));
            }
            
            if (!(std::isfinite(node.P_bar * 1e6) && node.P_bar * 1e6 > 0 && std::isfinite(node.rho_kg_m3 / 1000) && node.rho_kg_m3 / 1000 > 0)) {
                throw std::runtime_error("unitconversion range");
            }
            // Check ascending P
            if (node.P_bar <= prev_P) {
                throw std::runtime_error("DeepCurve::load: P_bar not strictly ascending on line " + std::to_string(line_number));
            }
            
            // Check non-decreasing Z
            if (node.Z < prev_Z) {
                throw std::runtime_error("DeepCurve::load: Z not non-decreasing on line " + std::to_string(line_number));
            }
            
            prev_P = node.P_bar;
            prev_Z = node.Z;
            
            nodes_.push_back(node);
            lnP_bar_.push_back(std::log(node.P_bar));
            lnrho_gcm3_.push_back(std::log(node.rho_kg_m3 / 1000.0));
        }
        
        // Check minimum 3 rows
        if (nodes_.size() < 3) {
            throw std::runtime_error("DeepCurve::load: Need at least 3 data rows, got " + std::to_string(nodes_.size()));
        }
    }

    double minP() const {
        if (nodes_.empty()) {
            throw std::runtime_error("DeepCurve::minP: No data loaded");
        }
        return nodes_.front().P_bar * 1e6;
    }

    double maxP() const {
        if (nodes_.empty()) {
            throw std::runtime_error("DeepCurve::maxP: No data loaded");
        }
        return nodes_.back().P_bar * 1e6;
    }

    double firstT() const {
        if (nodes_.empty()) {
            throw std::runtime_error("DeepCurve::firstT: No data loaded");
        }
        return nodes_.front().T_K;
    }

    double constantZ() const {
        if (nodes_.empty()) {
            throw std::runtime_error("DeepCurve::constantZ: No data loaded");
        }
        return nodes_.front().Z;
    }

    double firstRho() const {
        if (nodes_.empty()) {
            throw std::runtime_error("DeepCurve::firstRho: No data loaded");
        }
        return nodes_.front().rho_kg_m3 / 1000.0;
    }

    const std::vector<Node>& nodes() const {
        return nodes_;
    }

    double temperature(double Pcgs) const {
        if (nodes_.empty()) {
            throw std::runtime_error("DeepCurve::temperature: No data loaded");
        }
        
        double P_bar = normalize_pressure(Pcgs);
        double lnP = std::log(P_bar);
        size_t idx = find_interval(lnP);
        
        const double w = (lnP - lnP_bar_[idx]) / (lnP_bar_[idx + 1] - lnP_bar_[idx]);
        return nodes_[idx].T_K + w * (nodes_[idx + 1].T_K - nodes_[idx].T_K);
    }

    double composition(double Pcgs) const {
        if (nodes_.empty()) {
            throw std::runtime_error("DeepCurve::composition: No data loaded");
        }
        
        double P_bar = normalize_pressure(Pcgs);
        double lnP = std::log(P_bar);
        size_t idx = find_interval(lnP);
        
        const double w = (lnP - lnP_bar_[idx]) / (lnP_bar_[idx + 1] - lnP_bar_[idx]);
        return nodes_[idx].Z + w * (nodes_[idx + 1].Z - nodes_[idx].Z);
    }

    double density(double Pcgs, double T, double Z) const {
        if (nodes_.empty()) {
            throw std::runtime_error("DeepCurve::density: No data loaded");
        }
        
        density_calls++;
        
        // Validate inputs
        if (!std::isfinite(T) || T <= 0.0) {
            throw std::invalid_argument("DeepCurve::density: Invalid temperature");
        }
        if (!std::isfinite(Z) || Z < 0.0 || Z > 1.0) {
            throw std::invalid_argument("DeepCurve::density: Invalid composition Z");
        }
        
        double P_bar = normalize_pressure(Pcgs);
        double lnP = std::log(P_bar);
        size_t idx = find_interval(lnP);
        
        // Interpolate density
        double lnrho = interpolate_linear(lnP_bar_, lnrho_gcm3_, lnP, idx);
        double rho = std::exp(lnrho);
        
        // Validate against interpolated T and Z
        const double w = (lnP - lnP_bar_[idx]) / (lnP_bar_[idx + 1] - lnP_bar_[idx]);
        double interp_T = nodes_[idx].T_K + w * (nodes_[idx + 1].T_K - nodes_[idx].T_K);
        double interp_Z = nodes_[idx].Z + w * (nodes_[idx + 1].Z - nodes_[idx].Z);
        
        // Check temperature deviation
        double T_deviation = std::abs(T - interp_T) / interp_T;
        max_temperature_deviation = std::max(max_temperature_deviation, T_deviation);
        if (T_deviation > 5e-5) {
            temperature_rejected++;
            throw std::invalid_argument("DeepCurve::density: Temperature deviation too large");
        }
        
        // Check composition deviation
        double Z_deviation = std::abs(Z - interp_Z);
        max_Z_deviation = std::max(max_Z_deviation, Z_deviation);
        if (Z_deviation > 5e-5) {
            throw std::invalid_argument("DeepCurve::density: Composition deviation too large");
        }
        
        if (!std::isfinite(rho) || rho <= 0.0) {
            throw std::runtime_error("DeepCurve::density: Computed invalid density");
        }
        
        return rho;
    }

    // Public counters
    mutable size_t density_calls = 0;
    mutable size_t temperature_rejected = 0;
    mutable double max_temperature_deviation = 0.0;
    mutable double max_Z_deviation = 0.0;

private:
    std::vector<Node> nodes_;
    std::vector<double> lnP_bar_;
    std::vector<double> lnrho_gcm3_;

    double normalize_pressure(double Pcgs) const {
        if (!std::isfinite(Pcgs) || Pcgs <= 0.0) {
            throw std::invalid_argument("DeepCurve: Invalid pressure");
        }
        
        double P_bar = Pcgs / 1e6;
        double minP_bar = nodes_.front().P_bar;
        double maxP_bar = nodes_.back().P_bar;
        
        // Handle rounding at endpoints
        double rel_tol = 1e-12;
        if (P_bar < minP_bar) {
            if (std::abs(P_bar - minP_bar) / minP_bar <= rel_tol) {
                return minP_bar;
            }
            throw std::out_of_range("DeepCurve: Pressure below minimum");
        }
        if (P_bar > maxP_bar) {
            if (std::abs(P_bar - maxP_bar) / maxP_bar <= rel_tol) {
                return maxP_bar;
            }
            throw std::out_of_range("DeepCurve: Pressure above maximum");
        }
        
        return P_bar;
    }

    size_t find_interval(double lnP) const {
        if (lnP <= lnP_bar_.front()) {
            return 0;
        }
        if (lnP >= lnP_bar_.back()) {
            return lnP_bar_.size() - 2;
        }
        
        // Binary search
        size_t low = 0;
        size_t high = lnP_bar_.size() - 1;
        
        while (high - low > 1) {
            size_t mid = (low + high) / 2;
            if (lnP_bar_[mid] <= lnP) {
                low = mid;
            } else {
                high = mid;
            }
        }
        
        return low;
    }

    double interpolate_linear(const std::vector<double>& x, const std::vector<double>& y, 
                              double xq, size_t idx) const {
        if (idx >= x.size() - 1) {
            idx = x.size() - 2;
        }
        
        double x0 = x[idx];
        double x1 = x[idx + 1];
        double y0 = y[idx];
        double y1 = y[idx + 1];
        
        if (x1 == x0) {
            return y0;
        }
        
        double t = (xq - x0) / (x1 - x0);
        return y0 + t * (y1 - y0);
    }

    std::vector<double> get_T_values() const {
        std::vector<double> T_values;
        T_values.reserve(nodes_.size());
        for (size_t i = 0; i < nodes_.size(); ++i) {
            T_values.push_back(nodes_[i].T_K);
        }
        return T_values;
    }

    std::vector<double> get_Z_values() const {
        std::vector<double> Z_values;
        Z_values.reserve(nodes_.size());
        for (size_t i = 0; i < nodes_.size(); ++i) {
            Z_values.push_back(nodes_[i].Z);
        }
        return Z_values;
    }

    void reset_counters() {
        density_calls = 0;
        temperature_rejected = 0;
        max_temperature_deviation = 0.0;
        max_Z_deviation = 0.0;
    }
};

#endif // DEEP_CURVE_H
