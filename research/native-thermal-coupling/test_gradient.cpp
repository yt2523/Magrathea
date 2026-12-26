#include <cstdlib>
#include <cerrno>
#include "four_layer_recipe.h"
#include "gradient_law.h"
#include "deep_curve.h"
#include <sstream>
#include <fstream>
#include <iomanip>
#include <fcntl.h>
#include <unistd.h>
#include <cstring>
#include <algorithm>
#include <iostream>

void need(bool b, const char* s) { if (!b) throw std::runtime_error(s); }

void exclusive(const std::string& path, const std::string& s) {
    int fd = open(path.c_str(), O_WRONLY | O_CREAT | O_EXCL, 0644);
    need(fd >= 0, "output exists or creation failed");
    size_t k = 0;
    while (k < s.size()) {
        ssize_t n = write(fd, s.data() + k, s.size() - k);
        need(n > 0, "output write failed");
        k += n;
    }
    need(close(fd) == 0, "close failed");
}

static GradientLaw* active_gradient_law = nullptr;
static DeepCurve* active_deep_curve = nullptr;
static bool mode_legacy = false;
static std::string first_gradient_callback_error;

static double gradient_density(double P, double T, double guess) {
    try {
        if (!(P > 0.0 && T > 0.0 && std::isfinite(P) && std::isfinite(T))) return std::numeric_limits<double>::quiet_NaN();
        if (!active_gradient_law) return std::numeric_limits<double>::quiet_NaN();
        double Z = active_gradient_law->Z(P);
        if (!std::isfinite(Z) || Z < 0.0 || Z > 1.0) return std::numeric_limits<double>::quiet_NaN();

        if (active_deep_curve && P >= active_deep_curve->minP()) {
            double pathrho = active_deep_curve->density(P, T, Z);
            if (!mode_legacy) return pathrho;
        }

        if (Z == 0.0) {
            double rhog = Gas_hhe->density(P, T, 0.0);
            if (!(rhog > 0.0 && std::isfinite(rhog))) return std::numeric_limits<double>::quiet_NaN();
            return rhog;
        }
        if (Z == 1.0) {
            double rhow = H2O_AQUA->density(P, T, 0.0);
            if (!(rhow > 0.0 && std::isfinite(rhow))) return std::numeric_limits<double>::quiet_NaN();
            return rhow;
        }
        double rhog = Gas_hhe->density(P, T, 0.0);
        double rhow = H2O_AQUA->density(P, T, 0.0);
        if (!(rhog > 0.0 && std::isfinite(rhog) && rhow > 0.0 && std::isfinite(rhow))) return std::numeric_limits<double>::quiet_NaN();
        double mixture = 1.0 / ((1.0 - Z) / rhog + Z / rhow);
        if (!(mixture > 0.0 && std::isfinite(mixture))) return std::numeric_limits<double>::quiet_NaN();
        return mixture;
    } catch (const std::exception& e) {
        if (first_gradient_callback_error.empty()) first_gradient_callback_error = e.what();
        return std::numeric_limits<double>::quiet_NaN();
    } catch (...) {
        if (first_gradient_callback_error.empty()) first_gradient_callback_error = "unknown error";
        return std::numeric_limits<double>::quiet_NaN();
    }
}

int main(int argc, char** argv) {
    try {
        need(argc == 11, "profile.csv out.csv normal|tight Mearth Fe shape Zout Zin Plo_bar Phi_bar");
        bool tight = std::string(argv[3]) == "tight";
        need(tight || std::string(argv[3]) == "normal", "precision");

        const char* deep_path_env = std::getenv("TOI_DEEP_CURVE");
        need(deep_path_env != nullptr, "TOI_DEEP_CURVE environment variable required");
        std::string deep_path = deep_path_env;

        const char* backend_env = std::getenv("TOI_DENSITY_BACKEND");
        std::string backend = backend_env ? backend_env : "path";
        need(backend == "path" || backend == "legacy", "TOI_DENSITY_BACKEND must be path or legacy");
        mode_legacy = (backend == "legacy");

        DeepCurve curve;
        curve.load(deep_path);
        active_deep_curve = &curve;

        double args[6];
        const int indices[6] = {4, 5, 7, 8, 9, 10};
        for (int k = 0; k < 6; ++k) {
            const char* start = argv[indices[k]];
            char* end;
            double value = strtod(start, &end);
            need(end != start && *end == 0 && std::isfinite(value), "finite numeric argument");
            args[k] = value;
        }

        double M = args[0];
        double Fe = args[1];
        std::string shape = argv[6];
        double Zout = args[2];
        double Zin = args[3];
        double Plo_bar = args[4];
        double Phi_bar = args[5];

        need(M > 0.0, "Mearth must be positive");
        need(Fe > 0.20001 && Fe < 1.0, "Fe must be in (0.20001, 1)");

        double Plo_cgs = Plo_bar * 1e6;
        double Phi_cgs = Phi_bar * 1e6;

        GradientLaw law(shape, Zout, Zin, Plo_cgs, Phi_cgs);

        for(const auto& n : curve.nodes()) need(std::abs(law.Z(n.P_bar*1e6) - n.Z) <= 1e-8, "analytic composition matches curve nodes");

        need(access(argv[2], F_OK) != 0 && access((std::string(argv[2]) + ".meta.csv").c_str(), F_OK) != 0, "refuse overwrite");

        gsl_set_error_handler_off();
        auto tp = TPProfile::load_csv(argv[1]);

        need(tp.at_cgs(Plo_cgs).temperature_K > 0.0, "Plo outside TP domain");
        need(tp.at_cgs(Phi_cgs).temperature_K > 0.0, "Phi outside TP domain");

        bool plo_found = false, phi_found = false;
        const auto& pressures = tp.pressures_cgs();
        for (double p : pressures) {
            if (std::abs(p / Plo_cgs - 1.0) <= 1e-12) plo_found = true;
            if (std::abs(p / Phi_cgs - 1.0) <= 1e-12) phi_found = true;
        }
        need(plo_found && phi_found, "Plo/Phi must be existing TP nodes; refine TP");

        FourLayerBudget budget(M, Fe, (1.0 - Fe) * 0.5, (1.0 - Fe) * 0.5, 1.0, 1.0);

        EOS gradientEOS("TEST_GRADIENT_AVL", gradient_density);

        active_gradient_law = &law;
        first_gradient_callback_error.clear();

        VolatileMixture placeholder(*Gas_hhe, *H2O_AQUA, 0.5);

        hydro* h = run_four_recipe(budget, tight, tp, placeholder, gradientEOS);

        need(four_thermal_calls == 0, "mixture gradient was not requested");
        need(ode_eps_rel0 == (tight ? 1e-8 : 1e-7) && fit_eps_rel == (tight ? 1e-7 : 1e-5), "recipe actually changes global tolerance");
        need(EOS::strict_table_audit(), "strict EOS audit enabled");
        need(h != nullptr, "native fit null");
        need(h->getsize() > 10 && h->getstatus() == 0, "native model status or rows");

        auto d = h->tp_diagnostics();
        need(d.error.empty() && !d.corrected_fit, "native TP diagnostics");

        auto masses = h->component_masses();
        need(masses.size() == 4, "four slots");
        auto expected = budget.masses();
        for (int k = 0; k < 4; k++) {
            need(std::abs(masses[k] - expected[k]) <= 1e-10 * budget.mass_earth, "layer budget");
        }

        need(std::abs(h->totalM() / ME - budget.mass_earth) < budget.mass_earth * 1e-10, "total mass");

        std::ostringstream out, meta;
        out << std::setprecision(17);
        meta << std::setprecision(17);
        out << "i,R_earth,P_GPa,M_earth,rho_gcm3,T_K,material,phase_id,rho_recomputed,T_prescribed,Z,dZ_dlnP,eos_region\n";

        double rerr = 0, terr = 0, interfacesT = 0;
        int volatileRows = 0, coreRows = 0, boundaries = 0;
        double coreInterfaceP = 0, gasInterfaceP = 0;

        for (int i = 0; i < h->getsize(); i++) {
            auto e = const_cast<EOS*>(h->getphase(i));
            double P = h->getP(i), T = h->getT(i), rho = h->getrho(i);
            std::string material = (e == &gradientEOS) ? "mixture" : (e == Gas_hhe ? "hhe" : (e == H2O_AQUA ? "water" : "core"));
            std::string eos_region = "core";

            need(std::isfinite(P) && std::isfinite(T) && std::isfinite(rho) && P > 0 && T > 0 && rho > 0, "positive finite state");

            double check = e->density(P, T, rho);
            need(std::isfinite(check) && check > 0, "density query valid");
            rerr = std::max(rerr, std::abs(check / rho - 1));

            double prescribed = T;
            double Z = 0.0;
            double dZ = 0.0;

            if (material != "core") {
                prescribed = tp.at_cgs(P).temperature_K;
                terr = std::max(terr, std::abs(T / prescribed - 1));
                volatileRows++;
                coreInterfaceP = std::max(coreInterfaceP, P);
                Z = law.Z(P);
                dZ = law.dZ_dlnP(P);

                if (active_deep_curve && !mode_legacy && P >= active_deep_curve->minP()) {
                    eos_region = "DEEP_SAME_SOURCE_CURVE";
                } else if (active_deep_curve && mode_legacy) {
                    eos_region = "DIAGNOSTIC_LEGACY_CONTROL";
                } else {
                    eos_region = "OUTER_LEGACY";
                }
            } else {
                coreRows++;
                eos_region = "core";
            }

            if (material == "hhe") gasInterfaceP = std::max(gasInterfaceP, P);

            if (i && e != h->getphase(i - 1) && std::abs(h->getM(i) - h->getM(i - 1)) < 1e-10 * ME) {
                boundaries++;
                interfacesT = std::max(interfacesT, std::abs(T / h->getT(i - 1) - 1));
            }

            need(h->getM(i) >= 0 && h->getR(i) >= 0 && (i == 0 || h->getR(i) > 0), "nonnegative centre and positive outer radius");

            out << i << ',' << h->getR(i) / RE << ',' << P / 1e10 << ',' << h->getM(i) / ME << ',' << rho << ',' << T << ','
                << material << ',' << e->audit_id() << ',' << check << ',' << prescribed << ',' << Z << ',' << dZ << ',' << eos_region << '\n';
        }

        need(rerr <= 1e-7 && terr <= 5e-5, "stored density/TP agreement");
        need(volatileRows && coreRows, "both regions exercised");
        need(interfacesT <= 5e-5, "material interface temperature continuity");

        double join_P_GPa = active_deep_curve->minP() / 1e10;
        double join_T_K = active_deep_curve->firstT();
        const double zj = curve.constantZ();
        double invrho = 0;
        if (zj < 1) {
            double rg = Gas_hhe->density(curve.minP(), curve.firstT(), 0.0);
            need(rg > 0 && std::isfinite(rg), "join gas");
            invrho += (1 - zj) / rg;
        }
        if (zj > 0) {
            double rw = H2O_AQUA->density(curve.minP(), curve.firstT(), 0.0);
            need(rw > 0 && std::isfinite(rw), "join water");
            invrho += zj / rw;
        }
        double join_legacy_rho = 1 / invrho;
        double join_new_rho = active_deep_curve->firstRho();
        double join_rel_change = join_new_rho / join_legacy_rho - 1.0;
        bool join_inversion = join_new_rho < join_legacy_rho;

        auto val = [&](const char* k, double v) { meta << k << ',' << v << '\n'; };
        val("TEST_CONDITIONAL", 1);
        val("TEST_PARTITIONED_EOS_THERMAL_COUPLED", 1);
        val("DEEP_T_AND_RHO_SAME_PROVIDER", mode_legacy ? 0 : 1);
        val("DIAGNOSTIC_LEGACY_DENSITY_CONTROL", mode_legacy ? 1 : 0);
        val("OUTER_PRESCRIBED_TP", 1);
        val("PHYSICAL_EQUILIBRIUM_CERTIFIED", 0);
        val("join_P_GPa", join_P_GPa);
        val("join_T_K", join_T_K);
        val("join_legacy_rho_gcm3", join_legacy_rho);
        val("join_new_rho_gcm3", join_new_rho);
        val("join_density_relative_change", join_rel_change);
        val("join_artificial_density_inversion", (!mode_legacy && join_inversion) ? 1 : 0);
        val("deep_path_min_GPa", active_deep_curve->minP() / 1e10);
        val("deep_path_max_GPa", active_deep_curve->maxP() / 1e10);
        val("deep_density_calls", active_deep_curve->density_calls);
        val("deep_temperature_deviation_max", active_deep_curve->max_temperature_deviation);
        val("deep_temperature_rejected", active_deep_curve->temperature_rejected);
        val("THERMAL_PRECOMPUTED_COMPOSITION_COUPLED", 1);
        val("GRADIENT_THERMAL_PARAMETERIZED", 1);
        val("gradient_eta", .01);
        val("deep_Z_projection_max", curve.max_Z_deviation);
        val("tight", tight);
        val("R_Earth", h->totalR() / RE);
        val("totalM_Earth", h->totalM() / ME);
        val("Fe_mass", masses[0]);
        val("rows", h->getsize());
        val("status", h->getstatus());
        val("density_max_rel", rerr);
        val("tp_max_rel", terr);
        val("interface_T_max_rel", interfacesT);
        val("material_boundaries", boundaries);
        val("volatile_base_bar", coreInterfaceP / 1e6);
        val("gas_base_bar", gasInterfaceP / 1e6);
        val("fit_Ri", d.fit_Ri);
        val("fit_Ro", d.fit_Ro);
        val("fit_Pi", d.fit_Pi);
        val("fit_Po", d.fit_Po);
        val("fit_Ti", d.fit_Ti);
        val("fit_To", d.fit_To);
        val("fit_mass", d.fit_mass);
        val("fit_eps_rel", fit_eps_rel);
        val("table_rejected", EOS::rejected_table_queries());
        val("thermal_calls", four_thermal_calls);
        val("ode_eps_rel0", ode_eps_rel0);
        val("ode_eps_rel1", ode_eps_rel1);
        val("ode_eps_rel2", ode_eps_rel2);
        val("R_eps_rel", R_eps_rel);
        val("Zout", Zout);
        val("Zin", Zin);
        val("Plo_bar", Plo_bar);
        val("Phi_bar", Phi_bar);
        meta << "shape," << shape << '\n';

        for (auto q : EOS::density_audit_counts()) meta << "density_calls_" << q.first << ',' << q.second << '\n';
        for (auto q : EOS::gradient_audit_counts()) meta << "gradient_calls_" << q.first << ',' << q.second << '\n';

        delete h;
        exclusive(argv[2], out.str());
        exclusive(std::string(argv[2]) + ".meta.csv", meta.str());
        std::cout << "TEST_PARTITIONED_EOS_THERMAL_PATH_NATIVE_NUMERICAL_PASS; phase and seam separate\n";
        return 0;
    } catch (const std::exception& e) {
        std::cerr << "FAIL " << e.what() << " callback=" << first_gradient_callback_error << '\n';
        return 1;
    }
}
