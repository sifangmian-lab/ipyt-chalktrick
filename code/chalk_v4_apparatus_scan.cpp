// Systematic operating-window scanner for the upgraded chalk-trick apparatus (v4 model).
// Sweeps: (1) speed x angle, (2) preload, (3) protrusion length L (flex vs rigid),
// (4) flexure stiffness ky x kt, and (5) low-speed stage window with E1 measured mu_s = 0.68626.
#include <algorithm>
#include <array>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <string>
#include <vector>

constexpr double pi = 3.141592653589793;
constexpr double gravity = 9.8;
constexpr int contacts = 8;
using State = std::array<double, 8 + contacts>;

struct Parameters {
    double length, angle, speed, preload, kx, ky, kt, young, kn;
    double cx, cy, ct, bend_zeta, cn, mus, muk, vs, slip_len;
    bool flexible{true};
};

struct Point {
    double x, y, xt, yt, xq, yq;
};

struct Observables {
    double gap, force, side_force, mode, centre, tip_x;
};

struct Model {
    Parameters p;
    static constexpr double radius = .0035;
    static constexpr double density = 2300;
    const double length;
    const double mass;
    const double inertia;
    const double mode_mass;
    const double kb;
    const double cb;
    static constexpr double relax = .0005;
    static constexpr double p_smooth = 2e-6;
    static constexpr double z[contacts] = {1, 1, .97, .97, 2. / 3, 2. / 3, 1. / 3, 1. / 3};
    static constexpr double r[contacts] = {-radius, radius, -radius, radius, -radius, radius, -radius, radius};
    double sx0{}, sy0{}, torque0{}, support_x{}, support_y{}, grip_angle{};
    State equilibrium{};
    bool valid{true};

    explicit Model(Parameters values)
        : p(values),
          length(values.length),
          mass(density * pi * radius * radius * values.length),
          inertia(mass * values.length * values.length / 12.0),
          mode_mass(mass * 9.0 / 2800.0),
          kb(3.0 * p.young * pi * std::pow(radius, 4) / (4.0 * std::pow(values.length, 3))),
          cb(2.0 * p.bend_zeta * std::sqrt(kb * mode_mass)) {
        const double sine = std::sin(p.angle), cosine = std::cos(p.angle);
        const double penetration = p.preload / p.kn;
        const double activity = penetration / (penetration + p_smooth);
        const double sigma = (activity * p.speed / p.slip_len) /
            (activity * p.speed / (p.slip_len * friction(p.speed)) + (1.0 - activity) / relax);
        const double resistance = p.preload * sigma;
        sx0 = resistance;
        sy0 = mass * gravity - p.preload;
        int leading = p.angle >= 0 ? 0 : 1;
        double q = 0.0;
        for (int i = 0; i < contacts; ++i) {
            if (point(z[i], r[i], sine, cosine, q).y < point(z[leading], r[leading], sine, cosine, q).y) {
                leading = i;
            }
        }
        for (int i = 0; i < 12; ++i) {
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
        for (int i = 0; i < contacts; ++i) {
            if (i != leading && equilibrium[1] + point(z[i], r[i], sine, cosine, q).y < 0.0) {
                valid = false;
            }
        }
    }

    static double shape(double zeta) { return .5 * zeta * zeta * (3.0 - zeta) + .15 - 1.05 * zeta; }
    double slope(double zeta) const { return (3.0 * zeta - 1.5 * zeta * zeta - 1.05) / length; }

    Point point(double zeta, double offset, double sine, double cosine, double q) const {
        const double phi = shape(zeta), b = slope(zeta);
        const double sa = std::sin(q * b), ca = std::cos(q * b);
        const double along = (zeta - .5) * length - offset * sa;
        const double across = q * phi + offset * ca;
        const double along_q = -offset * ca * b, across_q = phi - offset * sa * b;
        const double x = along * sine + across * cosine;
        const double y = -along * cosine + across * sine;
        return {x, y, -y, x, along_q * sine + across_q * cosine, -along_q * cosine + across_q * sine};
    }

    double friction(double v) const {
        const double scaled = v / p.vs;
        return p.muk + (p.mus - p.muk) * std::exp(-scaled * scaled);
    }

    State rhs(const State& a, Observables* obs = nullptr) const {
        State out{};
        const auto [xc, yc, angle, q, vx, vy, omega, wq, z0, z1, z2, z3, z4, z5, z6, z7] = a;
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
        for (int i = 0; i < contacts; ++i) {
            const auto j = point(z[i], r[i], sine, cosine, q);
            const double gap = yc + j.y;
            gap_min = std::min(gap_min, gap);
            const double vslip = vx + j.xt * omega + j.xq * wq + p.speed;
            const double vnormal = vy + j.yt * omega + j.yq * wq;
            const double penetration = std::max(-gap, 0.0);
            const double activity = penetration / (penetration + p_smooth);
            const double normal = p.kn * penetration + p.cn * activity * std::max(-vnormal, 0.0);
            const double sigma = a[8 + i];
            const double mu = friction(vslip);
            out[8 + i] = activity * (vslip - std::abs(vslip) * sigma / mu) / p.slip_len -
                         (1.0 - activity) * sigma / relax;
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
        out[5] = fy / mass - gravity;
        out[6] = (torque - 2.0 * mode_mass * q * wq * omega) / (inertia + mode_mass * q * q);
        out[7] = p.flexible ? (modal / mode_mass + q * omega * omega) : 0.0;
        if (obs) {
            const auto tip = point(1, 0, sine, cosine, q);
            *obs = {gap_min, n_total, n_side, q, xc, xc + tip.x};
        }
        return out;
    }
};

State add(const State& a, const State& b, double scale) {
    State sum;
    for (size_t i = 0; i < a.size(); ++i) sum[i] = a[i] + scale * b[i];
    return sum;
}

struct Result {
    int status{}; // 0=diverged/invalid, 1=steady_contact, 2=periodic_dash, 3=irregular_bounce
    int cycles{};
    double period{}, cv{1.0}, max_gap{}, flight_s{}, duty_flight{}, pitch_m{}, min_normal{1e9}, max_normal{}, max_angle_dev{};
};

Result run_sim(const Parameters& p, double dt = 4e-6, double horizon = 0.28, double perturb = 0.005) {
    Model model(p);
    if (!model.valid) return {};
    State a = model.equilibrium;
    a[2] += perturb;
    const int steps = static_cast<int>(std::round(horizon / dt));
    std::vector<double> entries;
    std::vector<double> flights;
    Result r;
    double gap_prev = 0.0, opened_at = -1.0;
    for (int i = 0; i <= steps; ++i) {
        const double t = i * dt;
        Observables obs;
        const auto k1 = model.rhs(a, &obs);
        if (!std::isfinite(obs.force) || std::abs(a[2]) > 1.45 || std::abs(a[3]) > 0.015 ||
            std::abs(a[0]) > 0.08 || std::abs(a[1]) > 0.12) {
            r.status = 0;
            return r;
        }
        if (t > 0.5 * horizon) {
            r.max_angle_dev = std::max(r.max_angle_dev, std::abs(a[2] - p.angle));
            r.max_normal = std::max(r.max_normal, obs.force);
            r.min_normal = std::min(r.min_normal, obs.force);
            r.max_gap = std::max(r.max_gap, obs.gap);
            if (gap_prev <= 0.0 && obs.gap > 0.0) {
                opened_at = t;
            }
            if (gap_prev > 0.0 && obs.gap <= 0.0 && opened_at >= 0.0 && t - opened_at > 80e-6) {
                entries.push_back(opened_at);
                flights.push_back(t - opened_at);
                opened_at = -1.0;
            }
        }
        gap_prev = obs.gap;
        if (i == steps) break;
        const auto k2 = model.rhs(add(a, k1, 0.5 * dt));
        const auto k3 = model.rhs(add(a, k2, 0.5 * dt));
        const auto k4 = model.rhs(add(a, k3, dt));
        for (size_t j = 0; j < a.size(); ++j) {
            a[j] += (dt / 6.0) * (k1[j] + 2.0 * k2[j] + 2.0 * k3[j] + k4[j]);
        }
    }
    r.cycles = static_cast<int>(entries.size());
    if (entries.size() >= 4) {
        r.period = (entries.back() - entries.front()) / static_cast<double>(entries.size() - 1);
        double var = 0.0;
        for (size_t i = 1; i < entries.size(); ++i) {
            var += std::pow((entries[i] - entries[i - 1]) - r.period, 2);
        }
        r.cv = std::sqrt(var / static_cast<double>(entries.size() - 1)) / r.period;
        double fsum = 0.0;
        for (double f : flights) fsum += f;
        r.flight_s = fsum / static_cast<double>(flights.size());
        r.duty_flight = r.flight_s / r.period;
        r.pitch_m = p.speed * r.period;
        r.status = (r.cv < 0.05 && r.max_normal < 35.0 && r.max_gap > 20e-6) ? 2 : 3;
    } else if (r.cycles == 0 && r.max_normal < 35.0) {
        r.status = 1;
    } else {
        r.status = 3;
    }
    return r;
}

// Upgraded apparatus machinable baseline (spring-steel flexures + E1 measured mu_s = 0.68626)
Parameters upgraded_baseline() {
    return Parameters{
        0.080,           // length L (m)
        48.0 * pi / 180, // angle (rad)
        0.48,            // speed (m/s)
        0.45,            // preload (N)
        150.0,           // kx (N/m) - machinable steel leaf spring
        6000.0,          // ky (N/m) - machinable steel leaf spring
        0.18,            // kt (N*m/rad) - cross-flexure hinge
        3.0e9,           // E (Pa) - chalk Young's modulus
        1.3e5,           // kn (N/m)
        0.03,            // cx (N*s/m)
        0.15,            // cy (N*s/m)
        2.5e-5,          // ct (N*m*s/rad)
        0.04,            // bend_zeta
        1.2,             // cn (N*s/m)
        0.68626,         // mus (E1 measured)
        0.51,            // muk
        0.01,            // vs (m/s)
        9.0e-5,          // slip_len (m)
        true
    };
}

void write_header(std::ofstream& out) {
    out << "scan,id,length_m,theta_deg,speed_m_s,preload_n,kx,ky,kt,flexible,status,cycles,period_s,period_cv,max_gap_m,flight_s,duty_flight,pitch_m,min_normal_n,max_normal_n,max_angle_dev_rad\n";
    out << std::setprecision(10);
}

void write_row(std::ofstream& out, const std::string& scan, int id, const Parameters& p, const Result& r) {
    out << scan << ',' << id << ',' << p.length << ',' << (p.angle * 180.0 / pi) << ','
        << p.speed << ',' << p.preload << ',' << p.kx << ',' << p.ky << ',' << p.kt << ','
        << (p.flexible ? 1 : 0) << ',' << r.status << ',' << r.cycles << ',' << r.period << ','
        << r.cv << ',' << r.max_gap << ',' << r.flight_s << ',' << r.duty_flight << ','
        << r.pitch_m << ',' << r.min_normal << ',' << r.max_normal << ',' << r.max_angle_dev << '\n';
}

int main(int argc, char** argv) {
    const std::string outdir = argc > 1 ? argv[1] : ".";
    std::ofstream out(outdir + "/apparatus_scans.csv");
    write_header(out);

    int id = 0;
    // 1. Speed x Angle operating window (upgraded apparatus baseline)
    std::cerr << "[1/5] Scanning speed x angle (21 x 15 = 315)...\n";
    for (int iu = 0; iu <= 20; ++iu) {
        double u = 0.10 + 0.025 * iu; // 0.10 to 0.60 m/s
        for (int ia = 0; ia < 15; ++ia) {
            double deg = 25.0 + 2.5 * ia; // 25 to 60 deg
            Parameters p = upgraded_baseline();
            p.speed = u;
            p.angle = deg * pi / 180.0;
            write_row(out, "speed_angle", id++, p, run_sim(p));
        }
    }

    // 2. Preload window at nominal (0.48 m/s, 48 deg)
    std::cerr << "[2/5] Scanning preload (37)...\n";
    for (int ip = 0; ip <= 36; ++ip) {
        Parameters p = upgraded_baseline();
        p.preload = 0.20 + 0.05 * ip; // 0.20 to 2.00 N
        write_row(out, "preload", id++, p, run_sim(p));
    }

    // 3. Protrusion length L sweep (40..90 mm, flexible vs rigid)
    std::cerr << "[3/5] Scanning protrusion length L (22)...\n";
    for (int il = 0; il <= 10; ++il) {
        double L = 0.040 + 0.005 * il;
        for (int fl = 1; fl >= 0; --fl) {
            Parameters p = upgraded_baseline();
            p.length = L;
            p.flexible = (fl == 1);
            write_row(out, "protrusion_length", id++, p, run_sim(p, 4e-6, 0.36));
        }
    }

    // 4. Flexure stiffness map: ky x kt (comparing old v2/v3 vs upgraded apparatus)
    std::cerr << "[4/5] Scanning flexure stiffness ky x kt (10 x 10 = 100)...\n";
    const double ky_vals[10] = {500, 1000, 2000, 4000, 6000, 1e4, 2e4, 5e4, 2e5, 1e6};
    const double kt_vals[10] = {0.0, 0.02, 0.05, 0.10, 0.18, 0.30, 0.60, 1.5, 10.0, 1000.0};
    for (double ky : ky_vals) {
        for (double kt : kt_vals) {
            Parameters p = upgraded_baseline();
            p.ky = ky;
            p.kt = kt;
            write_row(out, "stiffness_ky_kt", id++, p, run_sim(p));
        }
    }

    // 5. Low-speed stage window (Route B: U <= 0.22 m/s, softer flexure)
    std::cerr << "[5/5] Scanning low-speed stage window (10 x 17 = 170)...\n";
    for (int iu = 0; iu < 10; ++iu) {
        double u = 0.06 + 0.02 * iu; // 0.06 to 0.24 m/s
        for (int ia = 0; ia < 17; ++ia) {
            double deg = -25.0 + 5.0 * ia; // -25 to +55 deg
            if (std::abs(deg) < 1e-6) continue;
            Parameters p = upgraded_baseline();
            p.speed = u;
            p.angle = deg * pi / 180.0;
            p.preload = 0.35;
            p.kx = 220.0;
            p.ky = 1200.0;
            p.kt = 0.055;
            p.young = 1.5e9;
            p.kn = 2.0e5;
            p.cx = 0.08;
            p.cy = 0.055;
            p.ct = 1.0e-5;
            p.bend_zeta = 0.02;
            p.cn = 0.15;
            p.vs = 0.03;
            p.slip_len = 8.0e-5;
            write_row(out, "low_speed_stage", id++, p, run_sim(p, 4e-6, 0.36));
        }
    }

    std::cerr << "Done. Total cases: " << id << "\n";
    return 0;
}
