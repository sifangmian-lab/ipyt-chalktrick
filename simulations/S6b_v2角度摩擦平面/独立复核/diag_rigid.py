# -*- coding: utf-8 -*-
"""Diagnose rigid-contact early N spike / release for theta0 = 34/36/40 deg."""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
REPO = str(Path(__file__).resolve().parents[3] / "code")
sys.path.insert(0, REPO)
import numpy as np  # noqa: E402
from scipy.integrate import solve_ivp  # noqa: E402
import v2_model as vm  # noqa: E402


def P(**over):
    p = dict(vm.DEFAULT)
    p.update(over)
    return p


def diag(th, t_end=1.0e-4, max_step=5.0e-7, rtol=1e-10):
    p = P(mu_s=0.62, theta0_deg=th, contact="rigid")
    rhs, y0, meta = vm.rigid_factory(p)
    ya = meta["y_anchor"]
    print("th=%.1f n0_check=%.6f y_anchor=%.6e y0=%.6e"
          % (th, meta["n0_check"], ya, y0[0]))
    # analytic N at t=0
    _, _, N0, aux0 = vm._rigid_terms(p, tuple(y0), ya)
    print("   N(t=0)=%.6f  acc0=%s" % (N0, aux0["acc"]))
    sol = solve_ivp(rhs, (0.0, t_end), y0, method="DOP853", rtol=rtol,
                    atol=1e-12, dense_output=True, max_step=max_step)
    tt = np.linspace(0.0, sol.t[-1], 201)
    S = sol.sol(tt)
    print("   t[ms]     N        v_rel      theta[deg]    x        w")
    for i in range(0, 201, 10):
        x, thv, vx, w, z = S[:, i]
        _, _, Ni, aux = vm._rigid_terms(p, (x, thv, vx, w, z), ya)
        print("   %9.5f %9.4f %10.5f %9.5f %10.3e %10.3e"
              % (tt[i] * 1e3, Ni, aux["v_rel"], np.rad2deg(thv), x, w))
    # N over the whole 6 ms (coarse)
    sol2 = solve_ivp(rhs, (0.0, 6e-3), y0, method="DOP853", rtol=1e-8,
                     atol=1e-10, dense_output=True, max_step=1e-5)
    tt2 = np.linspace(0.0, sol2.t[-1], 4001)
    S2 = sol2.sol(tt2)
    N = np.empty(4001)
    vr = np.empty(4001)
    for i in range(4001):
        x, thv, vx, w, z = S2[:, i]
        _, _, Ni, aux = vm._rigid_terms(p, (x, thv, vx, w, z), ya)
        N[i] = Ni
        vr[i] = aux["v_rel"]
    print("   [6ms] t_end=%.4fms Nmax=%.3f Nmin=%.3f | vmin=%.4f vmax=%.4f"
          % (tt2[-1] * 1e3, N.max(), N.min(), vr.min(), vr.max()))
    idx = np.argsort(np.abs(N - 25.0))[:1]
    print("   first |N-25| min at t=%.5fms N=%.3f"
          % (tt2[idx[0]] * 1e3, N[idx[0]]))


for th in (20.0, 30.0, 34.0, 36.0, 40.0):
    diag(th)
    print()
