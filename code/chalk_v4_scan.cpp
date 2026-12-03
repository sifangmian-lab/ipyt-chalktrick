// Screen compliant chalk configurations for periodic opening and recontact.
#include <algorithm>
#include <array>
#include <cmath>
#include <iostream>
#include <random>
#include <string>
#include <vector>

constexpr double pi = 3.141592653589793;
constexpr double gravity = 9.8;
constexpr int contacts = 8;
using State = std::array<double, 8 + contacts>;

struct Parameters {
    double angle, speed, preload, kx, ky, kt, young, kn;
    double cx, cy, ct, bend_zeta, cn, mus, muk, vs, slip_len;
};

struct Point {
    double x, y, xt, yt, xq, yq;
};

struct Observables {
    double gap, force, side_force, mode, centre, tip_x;
};

struct Model {
    Parameters p;
    static constexpr double length = .080;
    static constexpr double radius = .0035;
    static constexpr double density = 2300;
    const double mass = density * pi * radius * radius * length;
    const double inertia = mass * length * length / 12;
    const double mode_mass = mass * 9 / 2800;
    const double kb;
    const double cb;
    static constexpr double relax = .0005;
    static constexpr double p_smooth = 2e-6;
    // End face: two rim vertices. Sidewall: three cross sections on each flank.
    static constexpr double z[contacts] = {1, 1, .97, .97, 2./3, 2./3, 1./3, 1./3};
    static constexpr double r[contacts] = {-radius, radius, -radius, radius, -radius, radius, -radius, radius};
    double sx0{}, sy0{}, torque0{}, support_x{}, support_y{}, grip_angle{};
    State equilibrium{};

    explicit Model(Parameters values) : p(values), kb(3 * p.young * pi * std::pow(radius, 4) / (4 * std::pow(length, 3))),
        cb(2 * p.bend_zeta * std::sqrt(kb * mode_mass)) {
        const double sine = std::sin(p.angle), cosine = std::cos(p.angle);
        const double penetration = p.preload / p.kn;
        const double activity = penetration / (penetration + p_smooth);
        const double sigma = (activity * p.speed / p.slip_len) /
            (activity * p.speed / (p.slip_len * friction(p.speed)) + (1 - activity) / relax);
        const double resistance = p.preload * sigma;
        sx0 = resistance;
        sy0 = mass * gravity - p.preload;
        // Set the grip rest pose from the steady-sliding balance. For the tilt range
        // used in the scan, one tip rim vertex carries the complete initial preload.
        const int leading = p.angle >= 0 ? 0 : 1;
        double q = 0;
        for (int i = 0; i < 12; ++i) {
            const auto h = point(0, 0, sine, cosine, q);
            const auto a = point(z[leading], r[leading], sine, cosine, q);
            torque0 = -(h.xt * sx0 + h.yt * sy0 - a.xt * resistance + a.yt * p.preload);
            q = (h.xq * sx0 + h.yq * sy0 - a.xq * resistance + a.yq * p.preload +
                slope(0) * torque0) / kb;
        }
        const auto h = point(0, 0, sine, cosine, q);
        const auto a = point(z[leading], r[leading], sine, cosine, q);
        equilibrium[1] = -a.y - p.preload / p.kn;
        equilibrium[2] = p.angle;
        equilibrium[3] = q;
        equilibrium[8 + leading] = sigma;
        support_x = h.x;
        support_y = equilibrium[1] + h.y;
        grip_angle = p.angle + slope(0) * q;
    }

    static double shape(double zeta) { return .5 * zeta * zeta * (3 - zeta) + .15 - 1.05 * zeta; }
    static double slope(double zeta) { return (3 * zeta - 1.5 * zeta * zeta - 1.05) / length; }

    static Point point(double zeta, double offset, double sine, double cosine, double q) {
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
        double n_total = 0, n_side = 0, gap_min = 1;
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
                         (1 - activity) * sigma / relax;
            const double tangential = -normal * sigma;
            fx += tangential;
            fy += normal;
            torque += j.xt * tangential + j.yt * normal;
            modal += j.xq * tangential + j.yq * normal;
            n_total += normal;
            if (i >= 2) n_side += normal;
        }
        out[0] = vx; out[1] = vy; out[2] = omega; out[3] = wq;
        out[4] = fx / mass; out[5] = fy / mass - gravity;
        out[6] = (torque - 2 * mode_mass * q * wq * omega) / (inertia + mode_mass * q * q);
        out[7] = modal / mode_mass + q * omega * omega;
        if (obs) {
            const auto tip = point(1, 0, sine, cosine, q);
            *obs = {gap_min, n_total, n_side, q, xc, xc + tip.x};
        }
        return out;
    }
};

State add(const State& a, const State& b, double scale) {
    State sum;
    for (int i = 0; i < static_cast<int>(a.size()); ++i) sum[i] = a[i] + scale * b[i];
    return sum;
}

struct Result {
    int cycles{};
    double period{}, cv{1}, gap{}, flight{}, travel{}, side{}, angle{}, pressure{};
};

Result screen(const Model& model, double dt, double horizon, double perturb, std::ostream* trace = nullptr) {
    State a = model.equilibrium;
    a[2] += perturb;
    const int steps = static_cast<int>(std::round(horizon / dt));
    std::vector<double> entries;
    Result result;
    double gap_previous = 0, opened_at = -1, open_x = 0;
    if (trace) *trace << "time_s,board_x_m,gap_m,force_n,side_force_n,angle_rad,bend_m\n";
    for (int i = 0; i <= steps; ++i) {
        const double t = i * dt;
        Observables obs;
        const auto k1 = model.rhs(a, &obs);
        if (!std::isfinite(obs.force) || std::abs(a[2]) > 1.4 || std::abs(a[3]) > .015 ||
            std::abs(a[0]) > .08 || std::abs(a[1]) > .12) return {};
        if (trace && i % 5 == 0) *trace << t << ',' << obs.tip_x + model.p.speed * t << ',' << obs.gap << ','
                                      << obs.force << ',' << obs.side_force << ',' << a[2] << ',' << a[3] << '\n';
        if (t > .5 * horizon) {
            result.angle = std::max(result.angle, std::abs(a[2] - model.p.angle));
            result.side = std::max(result.side, obs.side_force);
            result.pressure = std::max(result.pressure, obs.force);
            result.gap = std::max(result.gap, obs.gap);
            if (gap_previous <= 0 && obs.gap > 0) {
                opened_at = t;
                open_x = obs.tip_x + model.p.speed * t;
            }
            if (gap_previous > 0 && obs.gap <= 0 && opened_at >= 0 && t - opened_at > 80e-6) {
                entries.push_back(opened_at);
                result.flight = std::max(result.flight, t - opened_at);
                result.travel = std::max(result.travel, obs.tip_x + model.p.speed * t - open_x);
            }
        }
        gap_previous = obs.gap;
        if (i == steps) break;
        const auto k2 = model.rhs(add(a, k1, dt / 2));
        const auto k3 = model.rhs(add(a, k2, dt / 2));
        const auto k4 = model.rhs(add(a, k3, dt));
        for (int j = 0; j < static_cast<int>(a.size()); ++j) a[j] += dt / 6 * (k1[j] + 2 * k2[j] + 2 * k3[j] + k4[j]);
    }
    result.cycles = static_cast<int>(entries.size());
    if (entries.size() > 3) {
        result.period = (entries.back() - entries.front()) / (entries.size() - 1);
        double variance = 0;
        for (size_t i = 1; i < entries.size(); ++i) variance += std::pow(entries[i] - entries[i - 1] - result.period, 2);
        result.cv = std::sqrt(variance / (entries.size() - 1)) / result.period;
    }
    return result;
}

void print_row(int i, const Parameters& p, const Result& r) {
    std::cout << i << ',' << p.angle << ',' << p.speed << ',' << p.preload << ',' << p.kx << ',' << p.ky << ',' << p.kt << ','
              << p.young << ',' << p.kn << ',' << p.cx << ',' << p.cy << ',' << p.ct << ',' << p.bend_zeta << ',' << p.cn << ','
              << p.mus << ',' << p.muk << ',' << p.vs << ',' << p.slip_len << ',' << r.cycles << ',' << r.period << ',' << r.cv << ','
              << r.gap << ',' << r.flight << ',' << r.travel << ',' << r.side << ',' << r.angle << ',' << r.pressure << '\n';
}

int main(int argc, char** argv) {
    if ((argc == 21 || argc == 22) && std::string(argv[1]) == "trace") {
        Parameters input{std::stod(argv[2]), std::stod(argv[3]), std::stod(argv[4]), std::stod(argv[5]),
                         std::stod(argv[6]), std::stod(argv[7]), std::stod(argv[8]), std::stod(argv[9]),
                         std::stod(argv[10]), std::stod(argv[11]), std::stod(argv[12]), std::stod(argv[13]),
                         std::stod(argv[14]), std::stod(argv[15]), std::stod(argv[16]), std::stod(argv[17]),
                         std::stod(argv[18])};
        std::cout.precision(12);
        const double perturb = argc == 22 ? std::stod(argv[21]) : .005;
        screen(Model(input), std::stod(argv[19]), std::stod(argv[20]), perturb, &std::cout);
        return 0;
    }
    const int start = argc > 1 ? std::stoi(argv[1]) : 0;
    const int count = argc > 2 ? std::stoi(argv[2]) : 1000;
    std::cout << "case,theta_rad,speed_m_s,preload_n,kx,ky,kt,E,kn,cx,cy,ct,bend_zeta,cn,mus,muk,vs,slip_len,cycles,period_s,period_cv,max_gap_m,flight_s,flight_travel_m,max_side_n,max_angle_dev_rad,max_normal_n\n";
    std::cout.precision(12);
    for (int i = start; i < start + count; ++i) {
        std::mt19937 engine(20261203u + static_cast<unsigned>(i));
        auto uniform = [&](double low, double high) { return std::uniform_real_distribution<double>(low, high)(engine); };
        auto log_uniform = [&](double low, double high) { return std::exp(uniform(std::log(low), std::log(high))); };
        const double sign = i % 2 ? 1 : -1;
        Parameters p{sign * uniform(5, 66) * pi / 180, log_uniform(.025, .65), log_uniform(.3, 5),
                     log_uniform(70, 7000), log_uniform(200, 2e5), log_uniform(.009, 3),
                     log_uniform(.5e9, 12e9), log_uniform(3e4, 8e5), log_uniform(.006, .8),
                     log_uniform(.009, 1.5), log_uniform(1e-5, .0012), log_uniform(.009, .09),
                     log_uniform(.08, 2.5), uniform(.61, .76), uniform(.40, .56), log_uniform(.008, .07),
                     log_uniform(2e-5, 2e-4)};
        const auto result = screen(Model(p), 4e-6, .24, .005);
        print_row(i, p, result);
        if (i % 20 == 0) std::cout.flush();
    }
}
