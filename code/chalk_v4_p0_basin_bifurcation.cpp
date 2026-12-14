// P0-3: Multi-initial-condition basin of attraction, quasi-static hysteresis continuation,
// and separatrix dwell-time bisection for the v4 apparatus nominal model.
// Compile to %TEMP%\chalk_v4_p0_basin.exe with: g++ -O3 -std=c++17
#include <algorithm>
#include <array>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

constexpr double PI = 3.14159265358979323846;
constexpr double GRAVITY = 9.8;
constexpr int CONTACTS = 8;
using State = std::array<double, 8 + CONTACTS>;

enum class ActivityMode { Rational = 0, Hermite = 1 };

struct Parameters {
    double length = 0.080;
    double angle = 42.5 * PI / 180.0;
    double speed = 0.50;
    double preload = 0.45;
    double kx = 150.0;
    double ky = 6000.0;
    double kt = 0.18;
    double young = 3.0e9;
    double kn = 1.3e5;
    double cx = 0.03;
    double cy = 0.15;
    double ct = 2.5e-5;
    double bend_zeta = 0.04;
    double cn = 1.2;
    double mus = 0.68626;
    double muk = 0.51;
    double vs = 0.01;
    double slip_len = 90e-6;
    double air_relax = 5e-4;
    double p_smooth = 2e-6;
    double f_smooth = 1e-3;
    ActivityMode act_mode = ActivityMode::Rational;
    bool flexible = true;
};

struct Point {
    double x, y, xt, yt, xq, yq;
};

struct Observables {
    double gap, force, side_force;
};

struct Model {
    Parameters p;
    static constexpr double radius = 0.0035;
    static constexpr double density = 2300.0;
    const double length;
    const double mass;
    const double inertia;
    const double mode_mass;
    const double kb;
    const double cb;
    static constexpr double z[CONTACTS] = {1.0, 1.0, 0.97, 0.97, 2.0 / 3.0, 2.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0};
    static constexpr double r[CONTACTS] = {-radius, radius, -radius, radius, -radius, radius, -radius, radius};
    double sx0{}, sy0{}, torque0{}, support_x{}, support_y{}, grip_angle{};
    int leading_idx{0};
    State equilibrium{};
    bool valid{true};

    explicit Model(Parameters values)
        : p(values),
          length(values.length),
          mass(density * PI * radius * radius * values.length),
          inertia(mass * values.length * values.length / 12.0),
          mode_mass(mass * 9.0 / 2800.0),
          kb(3.0 * p.young * PI * std::pow(radius, 4) / (4.0 * std::pow(values.length, 3))),
          cb(2.0 * p.bend_zeta * std::sqrt(kb * mode_mass)) {
        const double sine = std::sin(p.angle), cosine = std::cos(p.angle);
        const double penetration = p.preload / p.kn;
        const double activity = eval_activity(penetration);
        const double mu_u = friction(p.speed);
        const double sigma = (activity * p.speed / p.slip_len) /
            (activity * p.speed / (p.slip_len * mu_u) + (1.0 - activity) / p.air_relax);
        const double resistance = p.preload * sigma;
        sx0 = resistance;
        sy0 = mass * GRAVITY - p.preload;
        int leading = p.angle >= 0 ? 0 : 1;
        double q = 0.0;
        for (int i = 0; i < CONTACTS; ++i) {
            if (point(z[i], r[i], sine, cosine, q).y < point(z[leading], r[leading], sine, cosine, q).y) {
                leading = i;
            }
        }
        leading_idx = leading;
        for (int i = 0; i < 20; ++i) {
            const auto h = point(0, 0, sine, cosine, q);
            const auto a = point(z[leading], r[leading], sine, cosine, q);
            torque0 = -(h.xt * sx0 + h.yt * sy0 - a.xt * resistance + a.yt * p.preload);
            if (p.flexible) {
                q = (h.xq * sx0 + h.yq * sy0 - a.xq * resistance + a.yq * p.preload +
                     slope(0) * torque0) / kb;
            }
        }
        const auto h = point(0, 0, sine, cosine, q);
        const auto a = point(z[leading], r[leading], sine, cosine, q);
        equilibrium[1] = -a.y - penetration;
        equilibrium[2] = p.angle;
        equilibrium[3] = q;
        equilibrium[8 + leading] = sigma;
        support_x = h.x;
        support_y = equilibrium[1] + h.y;
        grip_angle = p.angle + slope(0) * q;
        for (int i = 0; i < CONTACTS; ++i) {
            if (i != leading && equilibrium[1] + point(z[i], r[i], sine, cosine, q).y < 0.0) {
                valid = false;
            }
        }
    }

    static double shape(double zeta) { return 0.5 * zeta * zeta * (3.0 - zeta) + 0.15 - 1.05 * zeta; }
    double slope(double zeta) const { return (3.0 * zeta - 1.5 * zeta * zeta - 1.05) / length; }

    double eval_activity(double pen) const {
        if (pen <= 0.0) return 0.0;
        if (p.act_mode == ActivityMode::Rational) {
            return pen / (pen + p.p_smooth);
        }
        const double d_s = p.f_smooth / std::max(p.kn, 1.0);
        if (pen >= d_s) return 1.0;
        const double u = pen / d_s;
        return u * u * (3.0 - 2.0 * u);
    }

    Point point(double zeta, double offset, double sine, double cosine, double q) const {
        const double phi = shape(zeta), b = slope(zeta);
        const double sa = std::sin(q * b), ca = std::cos(q * b);
        const double along = (zeta - 0.5) * length - offset * sa;
        const double across = q * phi + offset * ca;
        const double along_q = -offset * ca * b, across_q = phi - offset * sa * b;
        const double x = along * sine + across * cosine;
        const double y = -along * cosine + across * sine;
        return {x, y, -y, x, along_q * sine + across_q * cosine, -along_q * cosine + across_q * sine};
    }

    double min_gap_at(const State& st) const {
        const double sine = std::sin(st[2]), cosine = std::cos(st[2]);
        double g_min = 1e9;
        for (int i = 0; i < CONTACTS; ++i) {
            g_min = std::min(g_min, st[1] + point(z[i], r[i], sine, cosine, st[3]).y);
        }
        return g_min;
    }

    double friction(double v) const {
        const double scaled = v / p.vs;
        return p.muk + (p.mus - p.muk) * std::exp(-scaled * scaled);
    }

    State rhs(const State& a, double u_board, Observables* obs = nullptr) const {
        State out{};
        const double xc = a[0], yc = a[1], angle = a[2], q = a[3];
        const double vx = a[4], vy = a[5], omega = a[6], wq = a[7];
        const double sine = std::sin(angle), cosine = std::cos(angle);
        const auto h = point(0, 0, sine, cosine, q);
        const double h_vx = vx + h.xt * omega + h.xq * wq;
        const double h_vy = vy + h.yt * omega + h.yq * wq;
        double fx = sx0 - p.kx * (xc + h.x - support_x) - p.cx * h_vx;
        double fy = sy0 - p.ky * (yc + h.y - support_y) - p.cy * h_vy;
        const double tg = torque0 - p.kt * (angle + slope(0) * q - grip_angle) -
                          p.ct * (omega + slope(0) * wq);
        double torque = h.xt * fx + h.yt * fy + tg;
        double modal = h.xq * fx + h.yq * fy + slope(0) * tg - kb * q - cb * wq;
        double n_total = 0.0, n_side = 0.0, gap_min = 1.0;
        for (int i = 0; i < CONTACTS; ++i) {
            const auto j = point(z[i], r[i], sine, cosine, q);
            const double gap = yc + j.y;
            gap_min = std::min(gap_min, gap);
            const double vslip = vx + j.xt * omega + j.xq * wq + u_board;
            const double vnormal = vy + j.yt * omega + j.yq * wq;
            const double penetration = std::max(-gap, 0.0);
            const double activity = eval_activity(penetration);
            const double normal = p.kn * penetration + p.cn * activity * std::max(-vnormal, 0.0);
            const double sigma = a[8 + i];
            const double mu = friction(vslip);
            out[8 + i] = activity * (vslip - std::abs(vslip) * sigma / mu) / p.slip_len -
                         (u_board > 0.0 ? (1.0 - activity) * sigma / p.air_relax : 0.0);
            const double tangential = -normal * sigma;
            fx += tangential;
            fy += normal;
            torque += j.xt * tangential + j.yt * normal;
            modal += j.xq * tangential + j.yq * normal;
            n_total += normal;
            if (i >= 2) n_side += normal;
        }
        out[0] = vx;
        out[1] = vy;
        out[2] = omega;
        out[3] = wq;
        out[4] = fx / mass;
        out[5] = fy / mass - GRAVITY;
        out[6] = (torque - 2.0 * mode_mass * q * wq * omega) / (inertia + mode_mass * q * q);
        out[7] = p.flexible ? (modal / mode_mass + q * omega * omega) : 0.0;
        if (obs) {
            *obs = {gap_min, n_total, n_side};
        }
        return out;
    }
};

State add(const State& a, const State& b, double scale) {
    State sum{};
    for (size_t i = 0; i < a.size(); ++i) sum[i] = a[i] + scale * b[i];
    return sum;
}

struct SimSummary {
    int status{}; // 0=diverged, 1=steady_contact, 2=periodic_dash, 3=irregular
    std::string label;
    double g0_um{};
    double n0_n{};
    int total_flights{};
    int settled_cycles{};
    double period_ms{};
    double cv{1.0};
    double max_gap_um{};
    double max_normal_n{};
    double flight_ms{};
    double first_liftoff_ms{-1.0};
    double last_liftoff_ms{-1.0};
    State final_state{};
};

SimSummary run_trajectory(const Model& model, State y0, double u_board,
                          double horizon = 0.48, double settled_from = 0.30, double dt = 4e-6) {
    SimSummary res;
    Observables obs0{};
    model.rhs(y0, u_board, &obs0);
    res.g0_um = obs0.gap * 1e6;
    res.n0_n = obs0.force;

    State a = y0;
    const int steps = static_cast<int>(std::round(horizon / dt));
    std::vector<double> settled_entries;
    std::vector<double> settled_flights;
    double gap_prev = obs0.gap;
    double opened_at = -1.0;

    for (int i = 0; i <= steps; ++i) {
        const double t = i * dt;
        Observables obs{};
        const auto k1 = model.rhs(a, u_board, &obs);
        if (!std::isfinite(obs.force) || std::abs(a[2]) > 1.45 || std::abs(a[3]) > 0.015 ||
            std::abs(a[0]) > 0.12 || std::abs(a[1]) > 0.12) {
            res.status = 0;
            res.label = "diverged";
            res.final_state = a;
            return res;
        }
        if (gap_prev <= 0.0 && obs.gap > 0.0) {
            const double frac = -gap_prev / std::max(obs.gap - gap_prev, 1e-18);
            const double t_cross = (i - 1 + frac) * dt;
            opened_at = t_cross;
            if (res.first_liftoff_ms < 0.0) res.first_liftoff_ms = t_cross * 1e3;
        }
        if (gap_prev > 0.0 && obs.gap <= 0.0 && opened_at >= 0.0) {
            const double frac = gap_prev / std::max(gap_prev - obs.gap, 1e-18);
            const double t_down = (i - 1 + frac) * dt;
            const double fl = t_down - opened_at;
            if (fl > 80e-6) {
                res.total_flights++;
                res.last_liftoff_ms = opened_at * 1e3;
                if (opened_at >= settled_from) {
                    settled_entries.push_back(opened_at);
                    settled_flights.push_back(fl);
                }
            }
            opened_at = -1.0;
        }
        if (t >= settled_from) {
            res.max_gap_um = std::max(res.max_gap_um, obs.gap * 1e6);
            res.max_normal_n = std::max(res.max_normal_n, obs.force);
        }
        gap_prev = obs.gap;
        if (i == steps) break;
        const auto k2 = model.rhs(add(a, k1, 0.5 * dt), u_board);
        const auto k3 = model.rhs(add(a, k2, 0.5 * dt), u_board);
        const auto k4 = model.rhs(add(a, k3, dt), u_board);
        for (size_t j = 0; j < a.size(); ++j) {
            a[j] += (dt / 6.0) * (k1[j] + 2.0 * k2[j] + 2.0 * k3[j] + k4[j]);
        }
    }

    res.final_state = a;
    res.settled_cycles = static_cast<int>(settled_entries.size());
    if (settled_entries.size() >= 4) {
        std::vector<double> diffs;
        diffs.reserve(settled_entries.size() - 1);
        for (size_t i = 1; i < settled_entries.size(); ++i) {
            diffs.push_back(settled_entries[i] - settled_entries[i - 1]);
        }
        double mean_p = 0.0;
        for (double d : diffs) mean_p += d;
        mean_p /= static_cast<double>(diffs.size());
        double var = 0.0;
        for (double d : diffs) var += (d - mean_p) * (d - mean_p);
        res.cv = std::sqrt(var / static_cast<double>(diffs.size())) / std::max(mean_p, 1e-12);
        res.period_ms = mean_p * 1e3;
        double fsum = 0.0;
        for (double f : settled_flights) fsum += f;
        res.flight_ms = (fsum / static_cast<double>(settled_flights.size())) * 1e3;
        if (res.cv < 0.05 && res.max_normal_n < 35.0 && res.max_gap_um > 20.0) {
            res.status = 2;
            res.label = "periodic_dash";
        } else {
            res.status = 3;
            res.label = "irregular";
        }
    } else if (res.settled_cycles == 0 && res.max_normal_n < 35.0) {
        res.status = 1;
        res.label = "steady_contact";
    } else {
        res.status = 3;
        res.label = "irregular";
    }
    return res;
}

State make_contact_preserving_angle(const Model& m, double dtheta) {
    State st = m.equilibrium;
    const double g_target = m.min_gap_at(m.equilibrium);
    st[2] += dtheta;
    const double g_cur = m.min_gap_at(st);
    st[1] += (g_target - g_cur);
    return st;
}

int main(int argc, char** argv) {
    std::string out_dir = ".";
    if (argc > 1) out_dir = argv[1];
    auto join_path = [&](const std::string& name) { return out_dir + "/" + name; };

    Parameters p_rat;
    p_rat.act_mode = ActivityMode::Rational;
    Model m_rat(p_rat);

    Parameters p_her;
    p_her.act_mode = ActivityMode::Hermite;
    Model m_her(p_her);

    // 1. 1D perturbation rays
    {
        std::ofstream f(join_path("basin_1d_rays.csv"));
        f << std::setprecision(10);
        f << "activity_mode,ray,param_val,param_unit,g0_um,n0_n,init_category,status,label,total_flights,settled_cycles,period_ms,cv,max_gap_um,max_normal_n,flight_ms,first_liftoff_ms,last_liftoff_ms\n";
        auto emit = [&](const char* mode_s, const char* ray_s, double val, const char* unit, const SimSummary& r) {
            const char* cat = (r.g0_um > 0.0) ? "initially_open" : "initially_in_contact";
            f << mode_s << "," << ray_s << "," << val << "," << unit << ","
              << r.g0_um << "," << r.n0_n << "," << cat << ","
              << r.status << "," << r.label << "," << r.total_flights << "," << r.settled_cycles << ","
              << r.period_ms << "," << r.cv << "," << r.max_gap_um << "," << r.max_normal_n << ","
              << r.flight_ms << "," << r.first_liftoff_ms << "," << r.last_liftoff_ms << "\n";
        };

        // Ray 1: raw angle kick (rational)
        for (int i = -40; i <= 40; ++i) {
            double dth = i * 0.0005;
            State st = m_rat.equilibrium;
            st[2] += dth;
            emit("rational", "raw_angle_rad", dth, "rad", run_trajectory(m_rat, st, p_rat.speed));
        }
        // Include exact geometric threshold check
        {
            double dth = 0.000142;
            State st = m_rat.equilibrium;
            st[2] += dth;
            emit("rational", "raw_angle_rad", dth, "rad", run_trajectory(m_rat, st, p_rat.speed));
        }
        // Ray 2: contact-preserving angle kick (rational & hermite)
        for (int i = -40; i <= 40; ++i) {
            double dth = i * 0.0005;
            emit("rational", "contact_angle_rad", dth, "rad",
                 run_trajectory(m_rat, make_contact_preserving_angle(m_rat, dth), p_rat.speed));
            emit("hermite", "contact_angle_rad", dth, "rad",
                 run_trajectory(m_her, make_contact_preserving_angle(m_her, dth), p_her.speed));
        }
        // Ray 3: angular velocity kick omega0 (rational & hermite)
        for (int i = -40; i <= 40; ++i) {
            double w0 = i * 0.075;
            State s1 = m_rat.equilibrium; s1[6] = w0;
            emit("rational", "omega0_rad_s", w0, "rad/s", run_trajectory(m_rat, s1, p_rat.speed));
            State s2 = m_her.equilibrium; s2[6] = w0;
            emit("hermite", "omega0_rad_s", w0, "rad/s", run_trajectory(m_her, s2, p_her.speed));
        }
        // Ray 4: vertical displacement kick dy_c (rational)
        for (int i = -40; i <= 40; ++i) {
            double dy_um = -200.0 + (i + 40) * (500.0 / 80.0);
            State st = m_rat.equilibrium;
            st[1] += dy_um * 1e-6;
            emit("rational", "dy_um", dy_um, "um", run_trajectory(m_rat, st, p_rat.speed));
        }
        // Ray 5: vertical velocity kick vy0 (rational)
        for (int i = -40; i <= 40; ++i) {
            double vy0 = i * (0.15 / 40.0);
            State st = m_rat.equilibrium;
            st[5] = vy0;
            emit("rational", "vy0_m_s", vy0, "m/s", run_trajectory(m_rat, st, p_rat.speed));
        }
    }
    std::cout << "[C++] Finished 1D perturbation rays.\n";

    // 2. 2D Basins: contact-preserving (dtheta_contact x omega0) and raw (dtheta_raw x omega0)
    {
        std::ofstream f(join_path("basin_2d_contact_preserving.csv"));
        f << std::setprecision(9);
        f << "dtheta_contact_rad,omega0_rad_s,g0_um,n0_n,status,label,period_ms,max_gap_um,total_flights\n";
        for (int ix = 0; ix < 25; ++ix) {
            double dth = -0.015 + ix * (0.030 / 24.0);
            for (int iy = 0; iy < 25; ++iy) {
                double w0 = -2.5 + iy * (5.0 / 24.0);
                State st = make_contact_preserving_angle(m_rat, dth);
                st[6] = w0;
                auto r = run_trajectory(m_rat, st, p_rat.speed, 0.40, 0.25, 4e-6);
                f << dth << "," << w0 << "," << r.g0_um << "," << r.n0_n << ","
                  << r.status << "," << r.label << "," << r.period_ms << "," << r.max_gap_um << "," << r.total_flights << "\n";
            }
        }
    }
    {
        std::ofstream f(join_path("basin_2d_raw_kick.csv"));
        f << std::setprecision(9);
        f << "dtheta_raw_rad,omega0_rad_s,g0_um,n0_n,status,label,period_ms,max_gap_um,total_flights\n";
        for (int ix = 0; ix < 25; ++ix) {
            double dth = -0.010 + ix * (0.020 / 24.0);
            for (int iy = 0; iy < 25; ++iy) {
                double w0 = -2.5 + iy * (5.0 / 24.0);
                State st = m_rat.equilibrium;
                st[2] += dth;
                st[6] = w0;
                auto r = run_trajectory(m_rat, st, p_rat.speed, 0.40, 0.25, 4e-6);
                f << dth << "," << w0 << "," << r.g0_um << "," << r.n0_n << ","
                  << r.status << "," << r.label << "," << r.period_ms << "," << r.max_gap_um << "," << r.total_flights << "\n";
            }
        }
    }
    std::cout << "[C++] Finished 2D basin slices.\n";

    // 3. Separatrix bisection along omega0 (contact-preserving) and raw dtheta
    {
        std::ofstream f(join_path("separatrix_bisection.csv"));
        f << std::setprecision(11);
        f << "ray,iter,val,status,label,total_flights,first_liftoff_ms,last_liftoff_ms,max_gap_um\n";
        // Find positive omega0 threshold in [0, 3.0]
        double lo = 0.0, hi = 3.0;
        for (int it = 0; it < 28; ++it) {
            double mid = 0.5 * (lo + hi);
            State st = m_rat.equilibrium;
            st[6] = mid;
            auto r = run_trajectory(m_rat, st, p_rat.speed, 0.60, 0.40, 4e-6);
            f << "omega0_pos," << it << "," << mid << "," << r.status << "," << r.label << ","
              << r.total_flights << "," << r.first_liftoff_ms << "," << r.last_liftoff_ms << "," << r.max_gap_um << "\n";
            if (r.status == 2) hi = mid; else lo = mid;
        }
        // Negative omega0 threshold in [-3.0, 0]
        lo = 0.0; hi = -3.0;
        for (int it = 0; it < 28; ++it) {
            double mid = 0.5 * (lo + hi);
            State st = m_rat.equilibrium;
            st[6] = mid;
            auto r = run_trajectory(m_rat, st, p_rat.speed, 0.60, 0.40, 4e-6);
            f << "omega0_neg," << it << "," << mid << "," << r.status << "," << r.label << ","
              << r.total_flights << "," << r.first_liftoff_ms << "," << r.last_liftoff_ms << "," << r.max_gap_um << "\n";
            if (r.status == 2) hi = mid; else lo = mid;
        }
        // Raw positive dtheta threshold in [0, 0.005]
        lo = 0.0; hi = 0.005;
        for (int it = 0; it < 28; ++it) {
            double mid = 0.5 * (lo + hi);
            State st = m_rat.equilibrium;
            st[2] += mid;
            auto r = run_trajectory(m_rat, st, p_rat.speed, 0.60, 0.40, 4e-6);
            f << "raw_dtheta_pos," << it << "," << mid << "," << r.status << "," << r.label << ","
              << r.total_flights << "," << r.first_liftoff_ms << "," << r.last_liftoff_ms << "," << r.max_gap_um << "\n";
            if (r.status == 2) hi = mid; else lo = mid;
        }
        // Contact-preserving angle threshold (positive and negative)
        for (const auto& [name, bound] : std::vector<std::pair<std::string, double>>{
                {"contact_dtheta_pos", 0.020}, {"contact_dtheta_neg", -0.020}}) {
            double l = 0.0, h = bound;
            State st_b = make_contact_preserving_angle(m_rat, h);
            auto rb = run_trajectory(m_rat, st_b, p_rat.speed, 0.60, 0.40, 4e-6);
            if (rb.status == 2) {
                for (int it = 0; it < 28; ++it) {
                    double mid = 0.5 * (l + h);
                    State st = make_contact_preserving_angle(m_rat, mid);
                    auto r = run_trajectory(m_rat, st, p_rat.speed, 0.60, 0.40, 4e-6);
                    f << name << "," << it << "," << mid << "," << r.status << "," << r.label << ","
                      << r.total_flights << "," << r.first_liftoff_ms << "," << r.last_liftoff_ms << "," << r.max_gap_um << "\n";
                    if (r.status == 2) h = mid; else l = mid;
                }
            } else {
                f << name << ",0," << h << "," << rb.status << "," << rb.label << ","
                  << rb.total_flights << "," << rb.first_liftoff_ms << "," << rb.last_liftoff_ms << "," << rb.max_gap_um << "\n";
            }
        }
    }
    std::cout << "[C++] Finished separatrix bisection.\n";

    // 4. Quasi-static speed continuation / hysteresis (U = 0.05 .. 0.65 step 0.01)
    {
        std::ofstream f(join_path("hysteresis_continuation.csv"));
        f << std::setprecision(10);
        f << "activity_mode,branch,speed_m_s,status,label,settled_cycles,period_ms,cv,max_gap_um,max_normal_n,flight_ms\n";
        const int n_u = 61;
        std::vector<double> speeds(n_u);
        for (int i = 0; i < n_u; ++i) speeds[i] = 0.05 + 0.01 * i;

        for (ActivityMode am : {ActivityMode::Rational, ActivityMode::Hermite}) {
            const char* mode_s = (am == ActivityMode::Rational) ? "rational" : "hermite";
            Parameters p_ref;
            p_ref.act_mode = am;
            p_ref.speed = 0.50;
            Model m_fixed(p_ref); // Fixed apparatus calibration at nominal 0.50 m/s

            auto log_row = [&](const char* branch, double u, const SimSummary& r) {
                f << mode_s << "," << branch << "," << u << "," << r.status << "," << r.label << ","
                  << r.settled_cycles << "," << r.period_ms << "," << r.cv << ","
                  << r.max_gap_um << "," << r.max_normal_n << "," << r.flight_ms << "\n";
            };

            // Branch A: Upward continuation from steady contact at U=0.05 (fixed apparatus clamp)
            {
                Parameters p0 = p_ref; p0.speed = speeds[0];
                Model m0(p0);
                State cur = m0.equilibrium;
                for (double u : speeds) {
                    auto r = run_trajectory(m_fixed, cur, u, 0.40, 0.25, 4e-6);
                    log_row("up_from_contact_fixed_clamp", u, r);
                    cur = r.final_state;
                }
            }
            // Branch B: Upward continuation from steady contact with tiny in-contact perturbation dw=1e-3
            {
                Parameters p0 = p_ref; p0.speed = speeds[0];
                Model m0(p0);
                State cur = m0.equilibrium;
                for (double u : speeds) {
                    cur[6] += 1e-3;
                    auto r = run_trajectory(m_fixed, cur, u, 0.40, 0.25, 4e-6);
                    log_row("up_from_contact_tiny_kick", u, r);
                    cur = r.final_state;
                }
            }
            // Branch C: Downward continuation from periodic orbit at U=0.65 (fixed clamp)
            {
                State seed = m_fixed.equilibrium;
                seed[2] += 0.005;
                auto r_seed = run_trajectory(m_fixed, seed, speeds.back(), 0.40, 0.25, 4e-6);
                State cur = r_seed.final_state;
                for (int i = n_u - 1; i >= 0; --i) {
                    double u = speeds[i];
                    auto r = run_trajectory(m_fixed, cur, u, 0.40, 0.25, 4e-6);
                    log_row("down_from_periodic_fixed_clamp", u, r);
                    cur = r.final_state;
                }
            }
            // Branch D: Downward continuation with per-U re-centered equilibrium clamp
            {
                Parameters pu = p_ref; pu.speed = speeds.back();
                Model mu(pu);
                State seed = mu.equilibrium;
                seed[2] += 0.005;
                auto r_seed = run_trajectory(mu, seed, speeds.back(), 0.40, 0.25, 4e-6);
                State cur = r_seed.final_state;
                for (int i = n_u - 1; i >= 0; --i) {
                    double u = speeds[i];
                    Parameters pk = p_ref; pk.speed = u;
                    Model mk(pk);
                    auto r = run_trajectory(mk, cur, u, 0.40, 0.25, 4e-6);
                    log_row("down_from_periodic_recentered", u, r);
                    cur = r.final_state;
                }
            }
            // Branch E: Fresh re-initialized controls
            for (double u : speeds) {
                Parameters pk = p_ref; pk.speed = u;
                Model mk(pk);
                log_row("fresh_no_kick", u, run_trajectory(mk, mk.equilibrium, u, 0.40, 0.25, 4e-6));
                State s_w = mk.equilibrium; s_w[6] = 1.5;
                log_row("fresh_omega1p5_contact", u, run_trajectory(mk, s_w, u, 0.40, 0.25, 4e-6));
                State s_raw = mk.equilibrium; s_raw[2] += 0.005;
                log_row("fresh_raw_0p005", u, run_trajectory(mk, s_raw, u, 0.40, 0.25, 4e-6));
            }
        }
    }
    std::cout << "[C++] Finished hysteresis continuation.\n";
    return 0;
}
