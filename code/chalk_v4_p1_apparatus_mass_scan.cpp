// P1: Moving-stage generalized inertia, empirical chalk geometry, retuned flexure feasibility,
// and 3D (U, theta0, N0) joint operating-window scanner for chalk-apparatus-v3 (v4 model, 0.60 s horizon).
#include <algorithm>
#include <array>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <string>
#include <vector>
#ifdef _OPENMP
#include <omp.h>
#endif

constexpr double pi = 3.141592653589793;
constexpr double gravity = 9.8;
constexpr int contacts = 8;
using State = std::array<double, 8 + contacts>;

struct Params {
    double length{0.08}, radius{0.0035}, density{2300.0}, young{3.0e9}, bend_zeta{0.04};
    double angle{42.5 * pi / 180.0}, speed{0.50}, preload{0.45};
    double kx{150.879}, ky{6180.0}, kt{0.1831}, cx{0.03}, cy{0.15}, ct{2.5e-5};
    double kn{1.3e5}, cn{1.2}, mus{0.68626}, muk{0.51}, vs{0.01}, slip_len{9.0e-5};
    double mx_add{0.0}, my_add{0.0}, ith_add{0.0};
    double mass_ovr{-1.0}, inertia_ovr{-1.0}, kb_ovr{-1.0}, mq_ovr{-1.0};
    bool flexible{true};
    bool hermite{false};
    double f_smooth{1.0e-3};
};

struct Point { double x, y, xt, yt, xq, yq; };

static inline void solve4(double A[4][4], double b[4], double x[4]) {
    for (int i = 0; i < 4; ++i) {
        int piv = i;
        for (int r = i + 1; r < 4; ++r) {
            if (std::abs(A[r][i]) > std::abs(A[piv][i])) piv = r;
        }
        if (piv != i) {
            for (int c = 0; c < 4; ++c) std::swap(A[i][c], A[piv][c]);
            std::swap(b[i], b[piv]);
        }
        double inv = 1.0 / A[i][i];
        for (int r = i + 1; r < 4; ++r) {
            double f = A[r][i] * inv;
            for (int c = i; c < 4; ++c) A[r][c] -= f * A[i][c];
            b[r] -= f * b[i];
        }
    }
    for (int i = 3; i >= 0; --i) {
        double s = b[i];
        for (int c = i + 1; c < 4; ++c) s -= A[i][c] * x[c];
        x[i] = s / A[i][i];
    }
}

static inline void solve3(double A[3][3], double b[3], double x[3]) {
    for (int i = 0; i < 3; ++i) {
        int piv = i;
        for (int r = i + 1; r < 3; ++r) {
            if (std::abs(A[r][i]) > std::abs(A[piv][i])) piv = r;
        }
        if (piv != i) {
            for (int c = 0; c < 3; ++c) std::swap(A[i][c], A[piv][c]);
            std::swap(b[i], b[piv]);
        }
        double inv = 1.0 / A[i][i];
        for (int r = i + 1; r < 3; ++r) {
            double f = A[r][i] * inv;
            for (int c = i; c < 3; ++c) A[r][c] -= f * A[i][c];
            b[r] -= f * b[i];
        }
    }
    for (int i = 2; i >= 0; --i) {
        double s = b[i];
        for (int c = i + 1; c < 3; ++c) s -= A[i][c] * x[c];
        x[i] = s / A[i][i];
    }
}

struct Model {
    Params p;
    double mass, inertia, mode_mass, kb, cb;
    static constexpr double relax = 5e-4, p_smooth = 2e-6;
    static constexpr double z[contacts] = {1, 1, .97, .97, 2. / 3, 2. / 3, 1. / 3, 1. / 3};
    double r[contacts]{};
    double sx0{}, sy0{}, torque0{}, support_x{}, support_y{}, grip_angle{};
    State eq{};
    int lead_idx{0};
    bool valid{true};

    double activity(double pen) const {
        if (pen <= 0.0) return 0.0;
        if (!p.hermite) return pen / (pen + p_smooth);
        double ds = p.f_smooth / std::max(p.kn, 1.0);
        if (pen >= ds) return 1.0;
        double u = pen / ds;
        return u * u * (3.0 - 2.0 * u);
    }

    explicit Model(const Params& val) : p(val) {
        mass = p.mass_ovr > 0.0 ? p.mass_ovr : p.density * pi * p.radius * p.radius * p.length;
        inertia = p.inertia_ovr > 0.0 ? p.inertia_ovr : mass * p.length * p.length / 12.0;
        mode_mass = p.mq_ovr > 0.0 ? p.mq_ovr : mass * 9.0 / 2800.0;
        kb = p.kb_ovr > 0.0 ? p.kb_ovr : 3.0 * p.young * pi * std::pow(p.radius, 4) / (4.0 * std::pow(p.length, 3));
        cb = 2.0 * p.bend_zeta * std::sqrt(kb * mode_mass);
        for (int i = 0; i < contacts; ++i) r[i] = (i % 2 == 0 ? -p.radius : p.radius);

        double s_th = std::sin(p.angle), c_th = std::cos(p.angle);
        double pen = p.preload / p.kn;
        double act = activity(pen);
        double sig = (act * p.speed / p.slip_len) / (act * p.speed / (p.slip_len * fric(p.speed)) + (1.0 - act) / relax);
        double res = p.preload * sig;
        sx0 = res;
        sy0 = mass * gravity - p.preload;
        int lead = p.angle >= 0 ? 0 : 1;
        double q = 0.0;
        for (int i = 0; i < contacts; ++i) {
            if (point(z[i], r[i], s_th, c_th, q).y < point(z[lead], r[lead], s_th, c_th, q).y) lead = i;
        }
        lead_idx = lead;
        for (int it = 0; it < 20; ++it) {
            auto h = point(0, 0, s_th, c_th, q);
            auto a = point(z[lead], r[lead], s_th, c_th, q);
            torque0 = -(h.xt * sx0 + h.yt * sy0 - a.xt * res + a.yt * p.preload);
            if (p.flexible) {
                q = (h.xq * sx0 + h.yq * sy0 - a.xq * res + a.yq * p.preload + slope(0) * torque0) / kb;
            }
        }
        auto h = point(0, 0, s_th, c_th, q);
        auto a = point(z[lead], r[lead], s_th, c_th, q);
        eq[1] = -a.y - pen;
        eq[2] = p.angle;
        eq[3] = q;
        eq[8 + lead] = sig;
        support_x = h.x;
        support_y = eq[1] + h.y;
        grip_angle = p.angle + slope(0) * q;
        for (int i = 0; i < contacts; ++i) {
            if (i != lead && eq[1] + point(z[i], r[i], s_th, c_th, q).y < -1e-9) valid = false;
        }
    }

    static double shape(double zeta) { return .5 * zeta * zeta * (3.0 - zeta) + .15 - 1.05 * zeta; }
    double slope(double zeta) const { return (3.0 * zeta - 1.5 * zeta * zeta - 1.05) / p.length; }

    Point point(double zeta, double offset, double s_th, double c_th, double q) const {
        double phi = shape(zeta), b = slope(zeta);
        double sa = std::sin(q * b), ca = std::cos(q * b);
        double along = (zeta - .5) * p.length - offset * sa;
        double across = q * phi + offset * ca;
        double aq = -offset * ca * b, bq = phi - offset * sa * b;
        return {along * s_th + across * c_th, -along * c_th + across * s_th,
                -(-along * c_th + across * s_th), along * s_th + across * c_th,
                aq * s_th + bq * c_th, -aq * c_th + bq * s_th};
    }

    double fric(double v) const {
        double u = v / p.vs;
        return p.muk + (p.mus - p.muk) * std::exp(-u * u);
    }

    double min_gap(const State& a) const {
        double s_th = std::sin(a[2]), c_th = std::cos(a[2]), q = a[3];
        double gm = 1.0;
        for (int i = 0; i < contacts; ++i) {
            gm = std::min(gm, a[1] + point(z[i], r[i], s_th, c_th, q).y);
        }
        return gm;
    }

    State rhs(const State& a, double* gap_out = nullptr, double* force_out = nullptr) const {
        State out{};
        double xc = a[0], yc = a[1], th = a[2], q = a[3], vx = a[4], vy = a[5], om = a[6], wq = a[7];
        double s_th = std::sin(th), c_th = std::cos(th);
        auto h = point(0, 0, s_th, c_th, q);
        double hvx = vx + h.xt * om + h.xq * wq;
        double hvy = vy + h.yt * om + h.yq * wq;
        double fx = sx0 - p.kx * (xc + h.x - support_x) - p.cx * hvx;
        double fy = sy0 - p.ky * (yc + h.y - support_y) - p.cy * hvy;
        double tg = torque0 - p.kt * (th + slope(0) * q - grip_angle) - p.ct * (om + slope(0) * wq);
        double torque = h.xt * fx + h.yt * fy + tg;
        double modal = h.xq * fx + h.yq * fy + slope(0) * tg - kb * q - cb * wq;
        double gap_min = 1.0, n_tot = 0.0;
        for (int i = 0; i < contacts; ++i) {
            auto j = point(z[i], r[i], s_th, c_th, q);
            double gap = yc + j.y;
            gap_min = std::min(gap_min, gap);
            double vslip = vx + j.xt * om + j.xq * wq + p.speed;
            double vnorm = vy + j.yt * om + j.yq * wq;
            double pen = std::max(-gap, 0.0);
            double act = activity(pen);
            double norm = pen > 0.0 ? (p.kn * pen + p.cn * act * std::max(-vnorm, 0.0)) : 0.0;
            n_tot += norm;
            double sig = a[8 + i];
            double mu = fric(vslip);
            out[8 + i] = act * (vslip - std::abs(vslip) * sig / mu) / p.slip_len - (1.0 - act) * sig / relax;
            double tang = -norm * sig;
            fx += tang;
            fy += norm;
            torque += j.xt * tang + j.yt * norm;
            modal += j.xq * tang + j.yq * norm;
        }
        out[0] = vx; out[1] = vy; out[2] = om; out[3] = wq;
        double i_eff = inertia + mode_mass * q * q;
        if (p.mx_add > 0.0 || p.my_add > 0.0 || p.ith_add > 0.0) {
            double J[3][4] = {{1.0, 0.0, h.xt, h.xq}, {0.0, 1.0, h.yt, h.yq}, {0.0, 0.0, 1.0, slope(0)}};
            double D[3] = {p.mx_add, p.my_add, p.ith_add};
            double cH[3] = {-h.x * om * om - 2.0 * h.yq * om * wq, -h.y * om * om + 2.0 * h.xq * om * wq, 0.0};
            double M[4][4] = {{mass,0,0,0},{0,mass,0,0},{0,0,i_eff,0},{0,0,0,mode_mass}};
            double Q[4] = {fx, fy - mass * gravity, torque - 2.0 * mode_mass * q * wq * om, modal + mode_mass * q * om * om};
            for (int r0 = 0; r0 < 4; ++r0) {
                for (int c0 = 0; c0 < 4; ++c0)
                    for (int k = 0; k < 3; ++k) M[r0][c0] += J[k][r0] * D[k] * J[k][c0];
                for (int k = 0; k < 3; ++k) Q[r0] -= J[k][r0] * D[k] * cH[k];
            }
            if (p.flexible) {
                double acc[4]{};
                solve4(M, Q, acc);
                out[4] = acc[0]; out[5] = acc[1]; out[6] = acc[2]; out[7] = acc[3];
            } else {
                double M3[3][3] = {{M[0][0],M[0][1],M[0][2]},{M[1][0],M[1][1],M[1][2]},{M[2][0],M[2][1],M[2][2]}};
                double Q3[3] = {Q[0], Q[1], Q[2]};
                double acc3[3]{};
                solve3(M3, Q3, acc3);
                out[4] = acc3[0]; out[5] = acc3[1]; out[6] = acc3[2]; out[7] = 0.0;
            }
        } else {
            out[4] = fx / mass;
            out[5] = fy / mass - gravity;
            out[6] = (torque - 2.0 * mode_mass * q * wq * om) / i_eff;
            out[7] = p.flexible ? (modal / mode_mass + q * om * om) : 0.0;
        }
        if (gap_out) *gap_out = gap_min;
        if (force_out) *force_out = n_tot;
        return out;
    }
};

struct Result {
    int status{}; // 0=invalid/diverged, 1=steady_contact, 2=periodic_dash, 3=irregular_bounce
    int cycles{};
    double init_gap_m{}, period_s{}, period_cv{1.0}, max_gap_m{}, flight_s{}, duty_flight{}, pitch_m{}, min_normal_n{1e9}, max_normal_n{};
};

Result run_sim(const Params& p, double kick_rad, bool contact_preserving, double horizon = 0.60, double settled_from = 0.35, double dt = 4e-6) {
    Model model(p);
    Result r;
    if (!model.valid) return r;
    State a = model.eq;
    a[2] += kick_rad;
    if (contact_preserving) {
        double g_cur = model.min_gap(a);
        double g_target = -p.preload / p.kn;
        a[1] += (g_target - g_cur);
    }
    r.init_gap_m = model.min_gap(a);
    const int steps = static_cast<int>(std::round(horizon / dt));
    std::vector<double> entries, flights;
    double gap_prev = r.init_gap_m, opened_at = -1.0;
    for (int i = 0; i <= steps; ++i) {
        const double t = i * dt;
        double g = 0.0, fn = 0.0;
        const auto k1 = model.rhs(a, &g, &fn);
        if (!std::isfinite(fn) || std::abs(a[2]) > 1.45 || std::abs(a[3]) > 0.02 ||
            std::abs(a[0]) > 0.10 || std::abs(a[1]) > 0.15) {
            r.status = 0;
            return r;
        }
        if (t >= settled_from) {
            r.max_normal_n = std::max(r.max_normal_n, fn);
            r.min_normal_n = std::min(r.min_normal_n, fn);
            r.max_gap_m = std::max(r.max_gap_m, g);
            if (gap_prev <= 0.0 && g > 0.0) {
                opened_at = t - gap_prev * dt / std::max(g - gap_prev, 1e-18);
            }
            if (gap_prev > 0.0 && g <= 0.0 && opened_at >= 0.0) {
                double closed_at = t - gap_prev * dt / std::min(g - gap_prev, -1e-18);
                if (closed_at - opened_at > 80e-6) {
                    entries.push_back(opened_at);
                    flights.push_back(closed_at - opened_at);
                }
                opened_at = -1.0;
            }
        }
        gap_prev = g;
        if (i == steps) break;
        State b;
        for (size_t j = 0; j < 16; ++j) b[j] = a[j] + 0.5 * dt * k1[j];
        const auto k2 = model.rhs(b);
        for (size_t j = 0; j < 16; ++j) b[j] = a[j] + 0.5 * dt * k2[j];
        const auto k3 = model.rhs(b);
        for (size_t j = 0; j < 16; ++j) b[j] = a[j] + dt * k3[j];
        const auto k4 = model.rhs(b);
        for (size_t j = 0; j < 16; ++j) a[j] += (dt / 6.0) * (k1[j] + 2.0 * k2[j] + 2.0 * k3[j] + k4[j]);
    }
    r.cycles = static_cast<int>(entries.size());
    if (entries.size() >= 4) {
        std::vector<double> diffs;
        diffs.reserve(entries.size() - 1);
        for (size_t i = 1; i < entries.size(); ++i) diffs.push_back(entries[i] - entries[i - 1]);
        double mean_p = (entries.back() - entries.front()) / static_cast<double>(diffs.size());
        double var = 0.0;
        for (double d : diffs) var += (d - mean_p) * (d - mean_p);
        r.period_s = mean_p;
        r.period_cv = std::sqrt(var / static_cast<double>(diffs.size())) / mean_p;
        double fsum = 0.0;
        for (double f : flights) fsum += f;
        r.flight_s = fsum / static_cast<double>(flights.size());
        r.duty_flight = r.flight_s / r.period_s;
        r.pitch_m = p.speed * r.period_s;
        r.status = (r.period_cv < 0.05 && r.max_normal_n < 35.0 && r.max_gap_m > 20e-6) ? 2 : 3;
    } else if (r.cycles == 0 && r.max_normal_n < 35.0) {
        r.status = 1;
    } else {
        r.status = 3;
    }
    return r;
}

Params base_route_a() {
    Params p;
    p.length = 0.080; p.radius = 0.0035; p.angle = 42.5 * pi / 180.0; p.speed = 0.50; p.preload = 0.45;
    p.kx = 150.879; p.ky = 6180.0; p.kt = 0.1831;
    p.cx = 0.03; p.cy = 0.15; p.ct = 2.5e-5;
    p.kn = 1.3e5; p.cn = 1.2; p.mus = 0.68626; p.muk = 0.51; p.vs = 0.01; p.slip_len = 9.0e-5;
    return p;
}

Params base_route_b() {
    Params p = base_route_a();
    p.angle = -10.0 * pi / 180.0; p.speed = 0.14; p.preload = 0.35;
    p.kx = 220.032; p.ky = 1201.392; p.kt = 0.0556;
    p.young = 1.5e9; p.kn = 2.0e5; p.cx = 0.08; p.cy = 0.055; p.ct = 1.0e-5;
    p.bend_zeta = 0.02; p.cn = 0.15; p.vs = 0.03; p.slip_len = 8.0e-5;
    return p;
}

void apply_matched_damping(Params& p, double zeta) {
    double m_c = p.mass_ovr > 0.0 ? p.mass_ovr : p.density * pi * p.radius * p.radius * p.length;
    double i_c = p.inertia_ovr > 0.0 ? p.inertia_ovr : m_c * p.length * p.length / 12.0;
    double i_h = i_c + m_c * 0.25 * p.length * p.length;
    p.cx = 2.0 * zeta * std::sqrt(p.kx * (m_c + p.mx_add));
    p.cy = 2.0 * zeta * std::sqrt(p.ky * (m_c + p.my_add));
    p.ct = 2.0 * zeta * std::sqrt(std::max(p.kt, 1e-4) * (i_h + p.ith_add));
}

struct Job {
    std::string tag, group;
    Params p;
    double kick{0.005};
    bool cp{false};
    double horizon{0.60};
    double settled_from{0.35};
};

void run_jobs_and_save(const std::string& path, const std::vector<Job>& jobs) {
    std::vector<Result> res(jobs.size());
    #pragma omp parallel for schedule(dynamic, 4)
    for (int i = 0; i < static_cast<int>(jobs.size()); ++i) {
        res[i] = run_sim(jobs[i].p, jobs[i].kick, jobs[i].cp, jobs[i].horizon, jobs[i].settled_from, 4e-6);
    }
    std::ofstream out(path);
    out << std::setprecision(10);
    out << "group,tag,length_m,radius_m,theta_deg,speed_m_s,preload_n,kx,ky,kt,cx,cy,ct,"
           "mx_add_kg,my_add_kg,ith_add_kgm2,hermite,kick_rad,contact_preserving,horizon_s,init_gap_um,"
           "status,cycles,period_ms,period_cv,max_gap_um,flight_ms,duty_flight,pitch_mm,min_normal_n,max_normal_n\n";
    for (size_t i = 0; i < jobs.size(); ++i) {
        const auto& j = jobs[i];
        const auto& r = res[i];
        out << j.group << ',' << j.tag << ',' << j.p.length << ',' << j.p.radius << ','
            << (j.p.angle * 180.0 / pi) << ',' << j.p.speed << ',' << j.p.preload << ','
            << j.p.kx << ',' << j.p.ky << ',' << j.p.kt << ',' << j.p.cx << ',' << j.p.cy << ',' << j.p.ct << ','
            << j.p.mx_add << ',' << j.p.my_add << ',' << j.p.ith_add << ','
            << (j.p.hermite ? 1 : 0) << ',' << j.kick << ',' << (j.cp ? 1 : 0) << ',' << j.horizon << ','
            << (r.init_gap_m * 1e6) << ',' << r.status << ',' << r.cycles << ','
            << (r.period_s * 1e3) << ',' << r.period_cv << ',' << (r.max_gap_m * 1e6) << ','
            << (r.flight_s * 1e3) << ',' << r.duty_flight << ',' << (r.pitch_m * 1e3) << ','
            << r.min_normal_n << ',' << r.max_normal_n << '\n';
    }
}

int main(int argc, char** argv) {
    const std::string outdir = argc > 1 ? argv[1] : ".";
    std::cerr << "[P1-0.60s] Running stage-mass & joint-window scanner -> " << outdir << "\n";

    // 1. Mass decoupling, fine 1D survival redlines, and 2D survival map (all 0.60 s)
    {
        std::vector<Job> jobs;
        struct Dec { std::string name; double mx, my, ith; };
        std::vector<Dec> decs = {
            {"bare_chalk", 0.0, 0.0, 0.0},
            {"only_mx_35p3g", 0.03528, 0.0, 0.0},
            {"only_my_86p3g", 0.0, 0.08627, 0.0},
            {"only_ith_3p3e-6", 0.0, 0.0, 3.295e-6},
            {"p04_clamp_only", 0.01553, 0.01553, 3.295e-6},
            {"pa12_stages", 0.03528, 0.08627, 3.295e-6},
            {"pa12_plus_ss_hw", 0.06700, 0.14200, 4.500e-6},
        };
        for (const auto& d : decs) {
            for (bool herm : {false, true}) {
                for (double kick : {0.005, 0.015}) {
                    Params p = base_route_a();
                    p.mx_add = d.mx; p.my_add = d.my; p.ith_add = d.ith; p.hermite = herm;
                    jobs.push_back({d.name, "decoupling", p, kick, false, 0.60, 0.35});
                }
            }
        }
        // Fine 1D mx_add sweep [0, 5.0 g] step 0.25 g + coarse [10, 20, 35.28 g]
        for (int i = 0; i <= 20; ++i) {
            Params p1 = base_route_a(); p1.mx_add = 0.00025 * i;
            jobs.push_back({"mx_isolated", "sweep_1d_mx", p1, 0.005, false, 0.60, 0.35});
        }
        for (double mx : {0.010, 0.020, 0.03528}) {
            Params p1 = base_route_a(); p1.mx_add = mx;
            jobs.push_back({"mx_isolated", "sweep_1d_mx", p1, 0.005, false, 0.60, 0.35});
        }
        // Fine 1D ith_add sweep [0, 1.0e-6] step 0.05e-6 + coarse
        for (int i = 0; i <= 20; ++i) {
            Params p = base_route_a(); p.ith_add = 0.05e-6 * i;
            jobs.push_back({"ith_isolated", "sweep_1d_ith", p, 0.005, false, 0.60, 0.35});
        }
        for (double ith : {2.0e-6, 3.295e-6}) {
            Params p = base_route_a(); p.ith_add = ith;
            jobs.push_back({"ith_isolated", "sweep_1d_ith", p, 0.005, false, 0.60, 0.35});
        }
        // Fine 2D survival map: mx_add in [0, 3.0 g] x ith_add in [0, 0.8e-6] (my_add = 0)
        for (int ix = 0; ix <= 12; ++ix) {
            for (int it = 0; it <= 8; ++it) {
                Params p = base_route_a();
                p.mx_add = 0.00025 * ix;
                p.ith_add = 0.10e-6 * it;
                jobs.push_back({"mx_ith_grid", "map_2d_survival", p, 0.005, false, 0.60, 0.35});
            }
        }
        std::cerr << "  [1/4] mass_decoupling_and_thresholds: " << jobs.size() << " jobs...\n";
        run_jobs_and_save(outdir + "/mass_decoupling_and_thresholds.csv", jobs);
    }

    // 2. Retuned stiffness feasibility (Route A & Route B, PA12_stages vs PA12_plus_SS_hw, orig vs zeta=0.03)
    {
        std::vector<Job> jobs;
        struct Cfg { std::string name; double mx, my, ith; };
        std::vector<Cfg> cfgs = {
            {"pa12_stages", 0.03528, 0.08627, 3.295e-6},
            {"pa12_plus_ss_hw", 0.06700, 0.14200, 4.500e-6},
        };
        const double kx_a[4] = {150.879, 600.0, 2000.0, 10000.0};
        const double ky_a[4] = {6180.0, 30000.0, 49440.0, 85432.0};
        const double kt_a[3] = {0.0556, 0.1831, 0.50};
        const double kx_b[3] = {220.032, 500.0, 1000.0};
        const double ky_b[5] = {1201.392, 4000.0, 6180.0, 8000.0, 12000.0};
        const double kt_b[3] = {0.0556, 0.1831, 0.50};

        for (const auto& c : cfgs) {
            for (bool damp_z : {false, true}) {
                std::string dtag = damp_z ? "_zeta0p03" : "_orig_damp";
                for (double kx : kx_a) for (double ky : ky_a) for (double kt : kt_a) {
                    Params p = base_route_a();
                    p.mx_add = c.mx; p.my_add = c.my; p.ith_add = c.ith;
                    p.kx = kx; p.ky = ky; p.kt = kt;
                    if (damp_z) apply_matched_damping(p, 0.03);
                    jobs.push_back({c.name + dtag, "route_a_retune", p, 0.012, false, 0.60, 0.35});
                }
                for (double kx : kx_b) for (double ky : ky_b) for (double kt : kt_b) {
                    Params p = base_route_b();
                    p.mx_add = c.mx; p.my_add = c.my; p.ith_add = c.ith;
                    p.kx = kx; p.ky = ky; p.kt = kt;
                    if (damp_z) apply_matched_damping(p, 0.03);
                    jobs.push_back({c.name + dtag, "route_b_retune", p, 0.012, false, 0.60, 0.35});
                }
            }
        }
        std::cerr << "  [2/4] retuned_stiffness_feasibility: " << jobs.size() << " jobs...\n";
        run_jobs_and_save(outdir + "/retuned_stiffness_feasibility.csv", jobs);
    }

    // 3. Joint 3D (U, theta0, N0) windows:
    //    (a) Feasible hardware route: Route B + PA12_plus_SS_hw + S02 ky=6180 N/m (0.60 s)
    //    (b) Bare chalk Route A baseline 3D window (Item 06 closure, 0.48 s)
    {
        std::vector<Job> jobs;
        // 3a. Route B + PA12_plus_SS_hw + S02 ky=6180 N/m (reusing S02 blade!)
        for (int iu = 0; iu < 10; ++iu) {
            double u = 0.06 + 0.02 * iu; // 0.06..0.24 m/s
            for (int ia = 0; ia < 10; ++ia) {
                double th = -25.0 + 2.5 * ia; // -25.0..-2.5 deg
                for (int ip = 0; ip < 6; ++ip) {
                    double n0 = 0.15 + 0.10 * ip; // 0.15..0.65 N
                    Params p = base_route_b();
                    p.mx_add = 0.06700; p.my_add = 0.14200; p.ith_add = 4.500e-6;
                    p.ky = 6180.0; p.speed = u; p.angle = th * pi / 180.0; p.preload = n0;
                    jobs.push_back({"routeB_ss_hw_S02", "window_3d_routeB_ss_hw", p, 0.008, false, 0.60, 0.35});
                }
            }
        }
        // Multi-IC & zeta=0.02 check on Route B nominal slice (N0=0.35 N)
        for (int iu = 0; iu < 10; ++iu) {
            double u = 0.06 + 0.02 * iu;
            for (double th : {-15.0, -10.0, -5.0}) {
                Params p = base_route_b();
                p.mx_add = 0.06700; p.my_add = 0.14200; p.ith_add = 4.500e-6;
                p.ky = 6180.0; p.speed = u; p.angle = th * pi / 180.0; p.preload = 0.35;
                jobs.push_back({"routeB_kick5mrad", "multi_ic_routeB", p, 0.005, false, 0.60, 0.35});
                jobs.push_back({"routeB_cp15mrad", "multi_ic_routeB", p, 0.015, true, 0.60, 0.35});
                Params pz = p; apply_matched_damping(pz, 0.02);
                jobs.push_back({"routeB_zeta0p02", "multi_ic_routeB", pz, 0.008, false, 0.60, 0.35});
            }
        }
        // 3b. Bare chalk Route A 3D joint window (17 x 7 x 7 = 833)
        for (int iu = 0; iu <= 16; ++iu) {
            double u = 0.25 + 0.025 * iu; // 0.25..0.65 m/s
            for (int ia = 0; ia < 7; ++ia) {
                double th = 37.5 + 2.5 * ia; // 37.5..52.5 deg
                for (int ip = 0; ip < 7; ++ip) {
                    double n0 = 0.20 + 0.10 * ip; // 0.20..0.80 N
                    Params p = base_route_a();
                    p.speed = u; p.angle = th * pi / 180.0; p.preload = n0;
                    jobs.push_back({"routeA_bare", "window_3d_routeA_bare", p, 0.005, false, 0.48, 0.28});
                }
            }
        }
        // Multi-IC prolonged check on Bare Route A (N0=0.45 N)
        for (int iu = 0; iu <= 16; ++iu) {
            double u = 0.25 + 0.025 * iu;
            for (double th : {40.0, 42.5, 47.5}) {
                Params p = base_route_a();
                p.speed = u; p.angle = th * pi / 180.0; p.preload = 0.45;
                jobs.push_back({"bare_kick15mrad", "multi_ic_routeA_bare", p, 0.015, false, 0.48, 0.28});
                jobs.push_back({"bare_cp15mrad", "multi_ic_routeA_bare", p, 0.015, true, 0.48, 0.28});
            }
        }
        std::cerr << "  [3/4] joint_3d_window_retuned: " << jobs.size() << " jobs...\n";
        run_jobs_and_save(outdir + "/joint_3d_window_retuned.csv", jobs);
    }

    // 4. Unified empirical chalk geometry comparison (Route A bare + Route B with SS_hw)
    {
        std::vector<Job> jobs;
        struct Geom { std::string name; double L, R, m, I, kb, mq; };
        std::vector<Geom> geoms = {
            {"G1_nom_cyl_7mm_80mm", 0.0800, 0.003500, -1.0, -1.0, -1.0, -1.0},
            {"G1_cad_cyl_7mm_100mm", 0.0800, 0.003500, 0.0088514, 7.4033e-6, 2071.74, 2.2761e-5},
            {"G2a_taper_small_tip", 0.06054, 0.0040925, 0.0129284, 6.5848e-6, 17474.91, 2.9941e-5},
            {"G2b_taper_large_tip", 0.06054, 0.0054225, 0.0129284, 6.5848e-6, 14688.14, 3.4019e-5},
            {"G3_cyl_10mm_80mm", 0.0800, 0.005000, 0.0180642, 1.5166e-5, 8628.64, 4.6451e-5},
        };
        for (const auto& g : geoms) {
            // Route A bare
            for (double th : {37.5, 42.5, 47.5}) {
                Params pa = base_route_a();
                pa.length = g.L; pa.radius = g.R;
                pa.mass_ovr = g.m; pa.inertia_ovr = g.I; pa.kb_ovr = g.kb; pa.mq_ovr = g.mq;
                pa.angle = th * pi / 180.0;
                jobs.push_back({g.name + "__routeA_bare", "chalk_geometry", pa, 0.008, false, 0.60, 0.35});
            }
            // Route B with PA12_plus_SS_hw + S02 ky=6180 and ky=8000
            for (double ky : {1201.392, 6180.0, 8000.0}) {
                for (double th : {-15.0, -10.0, -5.0}) {
                    Params pb = base_route_b();
                    pb.length = g.L; pb.radius = g.R;
                    pb.mass_ovr = g.m; pb.inertia_ovr = g.I; pb.kb_ovr = g.kb; pb.mq_ovr = g.mq;
                    pb.mx_add = 0.06700; pb.my_add = 0.14200; pb.ith_add = 4.500e-6;
                    pb.ky = ky; pb.angle = th * pi / 180.0;
                    std::string ktag = ky < 2000 ? "ky1201" : (ky < 7000 ? "ky6180" : "ky8000");
                    jobs.push_back({g.name + "__routeB_ss_hw_" + ktag, "chalk_geometry", pb, 0.008, false, 0.60, 0.35});
                }
            }
        }
        std::cerr << "  [4/4] chalk_geometry_comparison: " << jobs.size() << " jobs...\n";
        run_jobs_and_save(outdir + "/chalk_geometry_comparison.csv", jobs);
    }

    std::cerr << "[P1-0.60s] All C++ scans finished.\n";
    return 0;
}
