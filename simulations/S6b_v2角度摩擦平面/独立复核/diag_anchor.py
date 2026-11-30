# -*- coding: utf-8 -*-
"""Fast diagnostic: rigid y_anchor mismatch vs penalty-limit anchor.

A) anchor table (instant)
B) initial acceleration / dN-dt at t=0 and a 0.1 ms transient for both anchors
C) penalty cross-check at kn=2e6
"""
import sys
from pathlib import Path
import time

sys.dont_write_bytecode = True
REPO = str(Path(__file__).resolve().parents[3] / "code")
sys.path.insert(0, REPO)
import numpy as np  # noqa: E402
from scipy.integrate import solve_ivp  # noqa: E402
import v2_model as vm  # noqa: E402

L, M, G = vm.L, vm.M, vm.GRAV


def P(**over):
    p = dict(vm.DEFAULT)
    p.update(over)
    return p


def rterms(p, s, ya):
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


def zdot_of(p, s, ya, N, v_rel):
    if N > 1e-12 * max(p["n0"], 1.0):
        g = N * (p["mu_k"] + (p["mu_s"] - p["mu_k"])
                 * np.exp(-(v_rel / p["vs"]) ** 2))
        return v_rel - p["sigma0"] * abs(v_rel) * s[4] / max(g, 1e-12)
    return 0.0


def sim(p, ya, t_max, rtol=1e-9, max_step=2.0e-7, npts=2001):
    th0 = np.deg2rad(p["theta0_deg"])
    g0 = p["n0"] * (p["mu_k"] + (p["mu_s"] - p["mu_k"])
                    * np.exp(-(p["v_board"] / p["vs"]) ** 2))
    s0 = (0.0, th0, 0.0, 0.0, g0 / p["sigma0"])

    def rhs(t, s):
        acc, N, vr = rterms(p, s, ya)
        return [s[2], s[3], acc[0], acc[2], zdot_of(p, s, ya, N, vr)]

    def ev_hit(t, s):
        acc, N, vr = rterms(p, s, ya)
        return max(N - 200.0, abs(vr) - 50.0, -1.0)
    ev_hit.terminal = True
    ev_hit.direction = 1
    sol = solve_ivp(rhs, (0.0, t_max), s0, method="DOP853", rtol=rtol,
                    atol=1e-12, dense_output=True, max_step=max_step,
                    events=ev_hit)
    tt = np.linspace(0.0, sol.t[-1], npts)
    S = sol.sol(tt)
    N = np.empty(npts)
    accs = np.empty((3, npts))
    for i in range(npts):
        a, Ni, vr = rterms(p, (S[0, i], S[1, i], S[2, i], S[3, i], S[4, i]), ya)
        N[i] = Ni
        accs[:, i] = a
    return tt, N, accs, sol


print("=" * 108)
print("A) rigid affine anchor (N(0)=n0) vs penalty-limit anchor; mu_s=0.62")
print("%5s %13s %13s %13s %10s %11s %12s %9s"
      % ("th", "anchor_pen", "anchor_rigid", "dy[um]", "ky*dy[N]",
         "N@pen_anch", "alpha0_r[1/s2]", "alpha0_p"))
for th in (20.0, 25.0, 30.0, 34.0, 36.0, 40.0):
    p = P(mu_s=0.62, theta0_deg=th, contact="rigid")
    _, _, meta = vm.rigid_factory(p)
    y0 = L * np.cos(np.deg2rad(th))
    a_pen = y0 - (p["n0"] - M * G) / p["ky"]
    a_rig = meta["y_anchor"]
    s0 = (0.0, np.deg2rad(th), 0.0, 0.0, meta["z0"])
    acc_p, N_p, _ = rterms(p, s0, a_pen)
    acc_r, N_r, _ = rterms(p, s0, a_rig)
    print("%5.1f %13.7f %13.7f %10.2f %11.3f %12.4f %12.3e %10.3e"
          % (th, a_pen, a_rig, (a_rig - a_pen) * 1e6,
             p["ky"] * (a_rig - a_pen), N_p, acc_r[2], acc_p[2]))
print("   (N at rigid affine anchor = 4.0 by construction)")

print("=" * 108)
print("B) short transient N(t) for both anchors, t_max=0.10 ms")
for th in (20.0, 30.0, 34.0, 36.0, 40.0):
    p = P(mu_s=0.62, theta0_deg=th, contact="rigid")
    _, _, meta = vm.rigid_factory(p)
    y0 = L * np.cos(np.deg2rad(th))
    a_pen = y0 - (p["n0"] - M * G) / p["ky"]
    for tag, ya in (("rigid", meta["y_anchor"]), ("penlim", a_pen)):
        t0 = time.time()
        tt, N, accs, sol = sim(p, ya, 1.0e-4)
        w = time.time() - t0
        n_at = [float(np.interp(x, tt, N)) for x in (0.01, 0.02, 0.05, 1.0e-1)]
        print("th=%4.1f %-7s N(t=0)=%8.3f  N@10us=%8.3f @20us=%8.3f @50us=%8.3f "
              "@100us=%8.3f | N_min=%9.3f N_max=%9.3f | vr_min=%8.3f | %.2fs"
              % (th, tag, N[0], n_at[0], n_at[1], n_at[2], n_at[3],
                 N.min(), N.max(), 0.0, w))

print("=" * 108)
print("C) penalty cross-check (kn=2e6, mu_s=0.62) for theta=34/36/40, tmax=2ms")
for th in (34.0, 36.0, 40.0):
    p = P(mu_s=0.62, kn=2.0e6, theta0_deg=th)
    t0 = time.time()
    info, tr = vm.simulate(p, t_max=2e-3)
    print("th=%4.1f penalty: t_end=%.4fms touch_end=%s Nmax=%.3f Nmin=%.3f "
          "vr_min=%.4f (%.2fs)"
          % (th, info["t_end_ms"], info["touch_end"], info["N_max"],
             info["N_min"], info["v_rel_min"], time.time() - t0))
