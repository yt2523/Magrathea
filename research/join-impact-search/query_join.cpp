#define main old_thermal_entry
#include "expanded-fit/thermal_probe-expanded-config.cpp"
#undef main

#include "EOSlist.h"
#include "EOS.h"

#include <iostream>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>
#include <stdexcept>
#include <iomanip>
#include <cmath>

static std::vector<std::string> split_csv(const std::string& line) {
    std::vector<std::string> out;
    std::string cur;
    for (char c : line) {
        if (c == ',') { out.push_back(cur); cur.clear(); }
        else cur += c;
    }
    out.push_back(cur);
    return out;
}

int main(int argc, char** argv) {
    if (argc != 3) {
        std::cerr << "Usage: query_join POTENTIAL QUERYCSV\n";
        return 1;
    }
    std::string potential = argv[1];
    std::string csv_path = argv[2];

    std::ifstream fin(csv_path.c_str());
    if (!fin) { std::cerr << "Cannot open " << csv_path << "\n"; return 1; }

    std::string line;
    if (!std::getline(fin, line)) { std::cerr << "Empty CSV\n"; return 1; }
    if (!line.empty() && line.back() == '\r') line.pop_back();
    std::vector<std::string> header = split_csv(line);
    if (header.size() != 4 || header[0] != "id" || header[1] != "P_GPa" || header[2] != "T_K" || header[3] != "Z") {
        std::cerr << "Bad header\n";
        return 1;
    }

    std::cout << std::setprecision(17);
    std::cout << "id,P_GPa,T_K,Z,old_HHe_kgm3,new_HHe_kgm3,old_water_kgm3,new_water_kgm3,old_mix_kgm3,new_mix_kgm3,delta_v_HHe_m3kg,delta_v_water_m3kg\n";

    while (std::getline(fin, line)) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        if (line.empty()) continue;
        std::vector<std::string> row = split_csv(line);
        if (row.size() != 4) { std::cerr << "Bad row: " << line << "\n"; return 1; }

        try {
            std::string id = row[0];
            double P_GPa = std::stod(row[1]);
            double T = std::stod(row[2]);
            double Z = std::stod(row[3]);

            if (!std::isfinite(P_GPa) || !std::isfinite(T) || !std::isfinite(Z) ||
                !(P_GPa > 0) || !(T > 0) || Z < 0.0 || Z > 1.0) {
                std::cerr << "Invalid values in row: " << line << "\n";
                return 1;
            }

            double P_Pa = P_GPa * 1e9;
            double P_cgs = P_GPa * 1e10; // dyn/cm^2

            HHePotential hpot(potential);
            HHeState new_hhe = hhe_at_P_T(P_Pa, T, hpot);
            WaterState new_water = water_at_P_T(P_Pa, T);

            double new_hhe_rho = new_hhe.rho;
            double new_water_rho = new_water.rho;

            if (!std::isfinite(new_hhe_rho) || !std::isfinite(new_water_rho) ||
                !(new_hhe_rho > 0) || !(new_water_rho > 0)) {
                std::cerr << "Non-positive density from new EOS for row: " << line << "\n";
                return 1;
            }

            double old_hhe_rho = Gas_hhe->density(P_cgs, T, 0.0) * 1000.0;
            double old_water_rho = H2O_AQUA->density(P_cgs, T, 0.0) * 1000.0;

            if (!std::isfinite(old_hhe_rho) || !std::isfinite(old_water_rho) ||
                !(old_hhe_rho > 0) || !(old_water_rho > 0)) {
                std::cerr << "Non-positive density from old EOS for row: " << line << "\n";
                return 1;
            }

            double old_mix_rho = 1.0 / ((1.0 - Z) / old_hhe_rho + Z / old_water_rho);
            double new_mix_rho = 1.0 / ((1.0 - Z) / new_hhe_rho + Z / new_water_rho);

            double delta_v_hhe = (1.0 - Z) * (1.0 / new_hhe_rho - 1.0 / old_hhe_rho);
            double delta_v_water = Z * (1.0 / new_water_rho - 1.0 / old_water_rho);

            std::cout << id << ","
                      << P_GPa << ","
                      << T << ","
                      << Z << ","
                      << old_hhe_rho << ","
                      << new_hhe_rho << ","
                      << old_water_rho << ","
                      << new_water_rho << ","
                      << old_mix_rho << ","
                      << new_mix_rho << ","
                      << delta_v_hhe << ","
                      << delta_v_water << "\n";
        } catch (const std::exception& e) {
            std::cerr << "Error processing row: " << line << " - " << e.what() << "\n";
            return 1;
        }
    }

    return 0;
}
