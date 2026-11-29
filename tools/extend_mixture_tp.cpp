#include "tp_profile.h"
#include "EOS.h"
#include "volatile_mixture.h"
#include <cstdio>
#include <stdexcept>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <string>
#include <vector>
#include <cerrno>
#include <fcntl.h>
#include <unistd.h>
#include <gsl/gsl_errno.h>

struct ThermoRow {
    double P_bar, T_K, cp_g, cp_w, nae_g, nae_w, nan_g, nan_w;
};

static bool parse_double(const char* s, double& out) {
    if (!s || !*s) return false;
    errno = 0;
    char* end = nullptr;
    out = strtod(s, &end);
    if (errno == ERANGE || end == s || *end != '\0') return false;
    if (!std::isfinite(out)) return false;
    return true;
}

static bool write_all(int fd, const char* data, size_t len) {
    size_t off = 0;
    while (off < len) {
        ssize_t w = write(fd, data + off, len - off);
        if (w <= 0) return false;
        off += (size_t)w;
    }
    return true;
}

int main(int argc, char** argv) {
try {
    if (argc != 8) {
        fprintf(stderr, "usage: %s input.csv output.csv Pmax_bar max_dlnP Z rawHHe_path rawAQUA_path\n", argv[0]);
        return 1;
    }
    const char* input_path = argv[1];
    const char* output_path = argv[2];
    double Pmax_bar, max_dlnP, Z;
    if (!parse_double(argv[3], Pmax_bar) || !parse_double(argv[4], max_dlnP) || !parse_double(argv[5], Z)) {
        fprintf(stderr, "invalid numeric argument\n");
        return 1;
    }
    if (Z < 0.0 || Z > 1.0) { fprintf(stderr, "Z out of range\n"); return 1; }
    if (max_dlnP < 1e-5 || max_dlnP > 0.05) { fprintf(stderr, "max_dlnP out of range\n"); return 1; }
    const char* rawHHe_path = argv[6];
    const char* rawAQUA_path = argv[7];

    gsl_set_error_handler_off();
    EOS::set_strict_table_audit(true);

        if (access(output_path, F_OK) == 0) {
        throw std::runtime_error("output_path already exists");
    }
    std::string thermo_csv_path = std::string(output_path) + ".thermo.csv";
    if (access(thermo_csv_path.c_str(), F_OK) == 0) {
        throw std::runtime_error("thermo.csv output already exists");
    }
    TPProfile tp = TPProfile::load_csv(input_path);
    if (Pmax_bar <= tp.max_pressure_cgs() / 1e6) {
        fprintf(stderr, "target pressure not greater than input maximum\n");
        return 1;
    }

    FILE* fin = fopen(input_path, "rb");
    if (!fin) { fprintf(stderr, "cannot open input\n"); return 1; }
    std::vector<char> orig;
    char buf[4096];
    size_t n;
    while ((n = fread(buf, 1, sizeof(buf), fin)) > 0) orig.insert(orig.end(), buf, buf + n);
    fclose(fin);
    if (orig.empty()) { fprintf(stderr, "empty input\n"); return 1; }
    if (orig.back() != '\n') orig.push_back('\n');

    EOS gas("gas", "./tabulated/ChabrierHHe0275.txt");
    EOS water("water", "./tabulated/AQUA.txt");
    VolatileMixture mix(gas, water, Z, rawHHe_path, rawAQUA_path);

    double P_join_cgs = tp.max_pressure_cgs();
    double T_join = tp.at_cgs(P_join_cgs).temperature_K;
    double x_join = log(P_join_cgs);
    double x_target = log(Pmax_bar * 1e6);
    double x = x_join, T = T_join;
    double step = max_dlnP;
    long long count = 0;
    const long long max_steps = 200000;
    std::vector<ThermoRow> thermo;
    std::string accepted_rows;
    bool pure = (Z <= 0.0 || Z >= 1.0);

    auto record = [&](double P, double Tcur) -> bool {
                double endpoint_gradient = mix.gradient(P, Tcur); if (!std::isfinite(endpoint_gradient) || endpoint_gradient <= 0.0) return false;
        double rho = mix.density(P, Tcur);
        if (!std::isfinite(rho) || rho <= 0.0) return false;
        if (!pure) {
            auto diag = mix.diagnostic(P, Tcur);
            ThermoRow row;
            row.P_bar = P / 1e6;
            row.T_K = Tcur;
            row.cp_g = diag.cp_g;
            row.cp_w = diag.cp_w;
            row.nae_g = diag.nabla_entropy_g;
            row.nae_w = diag.nabla_entropy_w;
            row.nan_g = diag.nabla_native_g;
            row.nan_w = diag.nabla_native_w;
            thermo.push_back(row);
        }
        return true;
    };

    if (!record(P_join_cgs, T_join)) { fprintf(stderr, "join point invalid\n"); return 1; }

    while (x < x_target) {
        if (count >= max_steps) { fprintf(stderr, "too many steps\n"); return 1; }
        double h = step;
        if (x + h > x_target) h = x_target - x;
        if (h <= 0) break;

        double k1, k2, k3, k4;
        double P1 = exp(x);
        double d1 = (P1 / 1e10) * mix.gradient(P1, T);
        if (!std::isfinite(d1)) { fprintf(stderr, "derivative error\n"); return 1; }
        k1 = h * d1;

        double P2 = exp(x + 0.5 * h);
        double T2 = T + 0.5 * k1;
        double rho2 = mix.density(P2, T2);
        if (!std::isfinite(rho2) || rho2 <= 0.0) { fprintf(stderr, "density error\n"); return 1; }
        double d2 = (P2 / 1e10) * mix.gradient(P2, T2);
        if (!std::isfinite(d2)) { fprintf(stderr, "derivative error\n"); return 1; }
        k2 = h * d2;

        double P3 = exp(x + 0.5 * h);
        double T3 = T + 0.5 * k2;
        double rho3 = mix.density(P3, T3);
        if (!std::isfinite(rho3) || rho3 <= 0.0) { fprintf(stderr, "density error\n"); return 1; }
        double d3 = (P3 / 1e10) * mix.gradient(P3, T3);
        if (!std::isfinite(d3)) { fprintf(stderr, "derivative error\n"); return 1; }
        k3 = h * d3;

        double P4 = exp(x + h);
        double T4 = T + k3;
        double rho4 = mix.density(P4, T4);
        if (!std::isfinite(rho4) || rho4 <= 0.0) { fprintf(stderr, "density error\n"); return 1; }
        double d4 = (P4 / 1e10) * mix.gradient(P4, T4);
        if (!std::isfinite(d4)) { fprintf(stderr, "derivative error\n"); return 1; }
        k4 = h * d4;

        double Tnew = T + (k1 + 2*k2 + 2*k3 + k4) / 6.0;
        double xnew = x + h;
        double Pnew = exp(xnew);
        if (!std::isfinite(Tnew) || !std::isfinite(Pnew)) { fprintf(stderr, "non-finite step\n"); return 1; }
        if (!record(Pnew, Tnew)) { fprintf(stderr, "endpoint invalid\n"); return 1; }
                char accepted_line[128];
        double Pout_bar = (xnew == x_target) ? Pmax_bar : Pnew / 1e6;
        int len = snprintf(accepted_line, sizeof(accepted_line), "%.17g,%.17g\n", Pout_bar, Tnew);
        if (len <= 0 || len >= 128) throw std::runtime_error("format failure"); accepted_rows += accepted_line;
        x = xnew; T = Tnew; count++;
    }

    if (fabs(x - x_target) > 1e-12 * fabs(x_target)) {
        fprintf(stderr, "did not reach target\n");
        return 1;
    }
    double Pfinal = exp(x_target);
    if (fabs(Pfinal - Pmax_bar * 1e6) > 1e-6 * Pmax_bar * 1e6) {
        fprintf(stderr, "final pressure mismatch\n");
        return 1;
    }

    std::string out;
    out.reserve(orig.size() + 4096);
    out.append(orig.data(), orig.size());

    out += accepted_rows;int fd = open(output_path, O_WRONLY | O_CREAT | O_EXCL, 0644);
    if (fd < 0) { fprintf(stderr, "output exists or cannot create\n"); return 1; }
    if (!write_all(fd, out.data(), out.size())) { close(fd); unlink(output_path); fprintf(stderr, "write error\n"); return 1; }
    close(fd);

    if (!pure) {
        std::string sidecar_path = std::string(output_path) + ".thermo.csv";
        std::string sc;
        sc.reserve(thermo.size() * 256);
        sc += "P_bar,T_K,cp_g,cp_w,nabla_entropy_g,nabla_entropy_w,nabla_native_g,nabla_native_w\n";
        for (const auto& r : thermo) {
            char row[512];
            int rl = snprintf(row, sizeof(row), "%.17g,%.17g,%.17g,%.17g,%.17g,%.17g,%.17g,%.17g\n",
                r.P_bar, r.T_K, r.cp_g, r.cp_w, r.nae_g, r.nae_w, r.nan_g, r.nan_w);
            if (rl <= 0 || (size_t)rl >= sizeof(row)) { fprintf(stderr, "format error\n"); return 1; }
            sc.append(row, rl);
        }
        int sfd = open(sidecar_path.c_str(), O_WRONLY | O_CREAT | O_EXCL, 0644);
        if (sfd < 0) { unlink(output_path); fprintf(stderr, "sidecar exists or cannot create\n"); return 1; }
        if (!write_all(sfd, sc.data(), sc.size())) { close(sfd); unlink(output_path); unlink(sidecar_path.c_str()); fprintf(stderr, "write error\n"); return 1; }
        close(sfd);
    }

    fprintf(stderr, "TEST_CP_WEIGHTED_NATIVE_GRADIENT_EXTENSION joinP=%.17g joinT=%.17g targetP=%.17g Z=%.17g step=%.17g count=%lld\n",
        P_join_cgs / 1e6, T_join, Pmax_bar, Z, step, count);
    fprintf(stderr, "this is not certified entropy consistent or an inferred RCB\n");
    return 0;
} catch (const std::exception& e) {
    fprintf(stderr, "FAIL %s\n", e.what());
    return 1;
}
}
