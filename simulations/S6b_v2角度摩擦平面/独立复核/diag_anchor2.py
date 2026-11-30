# -*- coding: utf-8 -*-
"""Robustness check for item 3: sensitivity of the rigid-contact
classification to the y_anchor initialisation convention.

Variant R  : v2_model convention, affine solve -> N(0)=n0 (=4 N)   [as in repo]
Variant Pl : penalty-limit convention, y_anchor = Lcos(th0)-(n0-Mg)/ky
             (this is the kn->inf limit of the penalty-model y_anchor, which
              does NOT give N(0)=n0 in the rigid constraint dynamics)

For both, identical copied rhs and added terminal events N>25 / |v_rel|>2.5 /
N<0 (release).  Also prints the affine-solve slope dN/dy_anchor vs theta.
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
REPO = str(Path(__file__).resolve().parents[3] / "code")
sys.path.insert(0, REPO)
import numpy as np  # noqa: E402
from scipy.integrate import solve_ivp  # noqa: E402
import v2_model as vm  # noqa: E402

L, M, G = vm.L, vm.M, vm.GRAV
T_IGNORE, V_STOP_TOL = 5e-5, 1e-3


def P(**over):
    p = dict(vm.DEFAULT)
    p.update(over)
    return p


def terms(p, s, ya):
    x, th, vx, w, z = s
    cth, sth = np.cos(th), np.sin(th)
    y = L * cth
    vy = -L * sth * w
    F = p["sigma0"] * z
    f = -F
    v_rel = vx + L * cth * w + p["v_board"]
    th_ref = np.deg2rad(p["theta0_deg"])
    Q0 = np.array([
        -p["kx"] * x - p["cx"] * vx + f,
        -p["ky"] * (y - ya) - p["cy"] * vy - M * G,
        -p["ktheta"] * (th - th_ref) - M * G * L / 2.0 * sth + f * L * cth,
    ])
    Minv = np.linalg.inv(vm._mass_matrix(th))
    acc0 = Minv @ (Q0 + vm._coriolis_vec(th, w))
    JN = np.array([0.0, 1.0, L * sth])
    accN = Minv @ JN
    den = accN[1] + L * sth * accN[2]
    N = -(acc0[1] + L * sth * acc0[2] + L * cth * w * w) / den
    acc = acc0 + N * accN
    return acc, N, v_rel


def zdot_of(p, s, N, v_rel):
    if N > 1e-12 * max(p["n0"], 1.0):
        g = N * (p["mu_k"] + (p["mu_s"] - p["mu_k"])
                 * np.exp(-(v_rel / p["vs"]) ** 2))
        return v_rel - p["sigma0"] * abs(v_rel) * s[4] / max(g, 1e-12)
    return 0.0


def rigid_run(p, ya, t_max=6e-3, rtol=1e-8, max_step=1e-5, npts=4001,
              N_cap=25.0, v_cap=2.5):
    th0 = np.deg2rad(p["theta0_deg"])
    g0 = p["n0"] * (p["mu_k"] + (p["mu_s"] - p["mu_k"])
                    * np.exp(-(p["v_board"] / p["vs"]) ** 2))
    s0 = (0.0, th0, 0.0, 0.0, g0 / p["sigma0"])

    def rhs(t, s):
        acc, N, vr = terms(p, s, ya)
        return [s[2], s[3], acc[0], acc[2], zdot_of(p, s, N, vr)]

    def ev_rel(t, s):
        return terms(p, s, ya)[1]
    ev_rel.terminal = True
    ev_rel.direction = -1

    def ev_ncap(t, s):
        return terms(p, s, ya)[1] - N_cap
    ev_ncap.terminal = True
    ev_ncap.direction = 1

    def ev_vcap(t, s):
        return abs(terms(p, s, ya)[2]) - v_cap
    ev_vcap.terminal = True
    ev_vcap.direction = 1

    sol = solve_ivp(rhs, (0.0, t_max), s0, method="DOP853", rtol=rtol,
                    atol=1e-10, dense_output=True, max_step=max_step,
                    events=[ev_rel, ev_ncap, ev_vcap])
    tt = np.linspace(0.0, sol.t[-1], npts)
    S = sol.sol(tt)
    N = np.empty(npts)
    vr = np.empty(npts)
    for i in range(npts):
        _, N[i], vr[i] = terms(p, (S[0, i], S[1, i], S[2, i], S[3, i], S[4, i]), ya)
    # stop = first (t>t_ignore) with vr<=0 or |vr|<tol
    istop = None
    for i in range(1, npts):
        if tt[i] > T_IGNORE and (vr[i] <= 0.0 or abs(vr[i]) < V_STOP_TOL):
            istop = i
            break
    ring = None
    if istop is not None:
        m = (tt >= tt[istop]) & (tt <= tt[istop] + 3e-4)
        ring = float(np.max(np.abs(vr[m])))
    fired_rel = bool(sol.t_events[0].size)
    fired_n = bool(sol.t_events[1].size)
    fired_v = bool(sol.t_events[2].size)
    if fired_rel:
        cls = "c"
    elif fired_n or fired_v:
        cls = "d"
    elif ring is not None and ring > 0.08:
        cls = "b"
    elif istop is not None:
        cls = "a"
    else:
        cls = "e"
    return dict(t_end_ms=float(tt[-1] * 1e3), cls=cls, stop_ms=None if istop is None else float(tt[istop] * 1e3),
                N0=float(N[0]), Nmax=float(N.max()), Nmin=float(N.min()),
                ring=ring, fired=dict(rel=fired_rel, ncap=fired_n, vcap=fired_v),
                t_rel_ms=float(sol.t_events[0][0] * 1e3) if fired_rel else None,
                t_ncap_ms=float(sol.t_events[1][0] * 1e3) if fired_n else None)


print("A) affine-solve slope dN/dy_anchor and accN_y vs theta (mu_s=0.62)")
print("%5s %10s %12s %14s %14s %18s"
      % ("th", "y0_pen[um]", "slope[N/m]", "accN_y", "den", "N_pen_anchor"))
slopes = {}
for th in (20.0, 25.0, 30.0, 32.0, 34.0, 35.0, 36.0, 38.0, 40.0):
    p = P(mu_s=0.62, theta0_deg=th, contact="rigid")
    _, _, meta = vm.rigid_factory(p)
    y0 = L * np.cos(np.deg2rad(th))
    a_pen = y0 - (p["n0"] - M * G) / p["ky"]
    s0 = (0.0, np.deg2rad(th), 0.0, 0.0, meta["z0"])
    cth, sth = np.cos(np.deg2rad(th)), np.sin(np.deg2rad(th))
    Minv = np.linalg.inv(vm._mass_matrix(np.deg2rad(th)))
    accN = Minv @ np.array([0.0, 1.0, L * sth])
    accN_y = accN[1]
    den = accN[1] + L * sth * accN[2]
    slope = terms(p, s0, 1.0)[1] - terms(p, s0, 0.0)[1]
    n_pen = terms(p, s0, a_pen)[1]
    slopes[th] = (slope, accN_y, den)
    print("%5.1f %10.2f %12.3e %14.4e %14.4f %18.4f"
          % (th, (a_pen - y0) * 1e6, slope, accN_y, den, n_pen))

print()
print("B) item-3 classification: variant R (v2 affine anchor) vs variant Pl "
      "(penalty-limit anchor); tmax=6 ms")
print("%5s %6s %10s %9s %10s %10s %9s %8s %8s"
      % ("th", "variant", "class", "t_end_ms", "t_stop_ms", "Nmax", "ring",
         "t_rel", "t_ncap"))
for th in (20.0, 30.0, 34.0, 36.0, 40.0):
    p = P(mu_s=0.62, theta0_deg=th, contact="rigid")
    _, _, meta = vm.rigid_factory(p)
    y0 = L * np.cos(np.deg2rad(th))
    a_pen = y0 - (p["n0"] - M * G) / p["ky"]
    for tag, ya in (("R", meta["y_anchor"]), ("Pl", a_pen)):
        r = rigid_run(p, ya)
        print("%5.1f %6s %10s %9.4f %10s %10.3f %9s %8s %8s"
              % (th, tag, r["cls"], r["t_end_ms"],
                 ("%.4f" % r["stop_ms"]) if r["stop_ms"] is not None else "None",
                 r["Nmax"],
                 ("%.4f" % r["ring"]) if r["ring"] is not None else "None",
                 ("%.4f" % r["t_rel_ms"]) if r["t_rel_ms"] else "-",
                 ("%.4f" % r["t_ncap_ms"]) if r["t_ncap_ms"] else "-"))

print()
print("C) penalty-model cross-check (kn=2e6, mu_s=0.62, ratio conv), tmax=2 ms")
for th in (34.0, 36.0, 40.0):
    p = P(mu_s=0.62, kn=2.0e6, theta0_deg=th)
    info, tr = vm.simulate(p, t_max=2e-3)
    print("th=%4.1f: t_end=%.4fms touch_end=%s Nmax=%.3f Nmin=%.3f vr_min=%.4f"
          % (th, info["t_end_ms"], info["touch_end"], info["N_max"],
             info["N_min"], info["v_rel_min"]))
