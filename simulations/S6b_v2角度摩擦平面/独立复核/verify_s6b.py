# -*- coding: utf-8 -*-
"""Independent verification of S6b key numerical claims (task-1).

Reads only the v2 model interface (code/v2_model.py); writes nothing outside
D:\\vibelab\\iypt\\_verify_s6b\\.

Convention established by item 1 probe: mu_k = mu_s / (0.62/0.51) = mu_s/1.215686...
i.e. the S6b parameter plane is parametrised by mu_s along the fixed default ratio.

Items:
  1) penalty kn=2e4, theta0=20deg, tmax=12ms, mu_s = 0.19/0.20/0.21/0.22
  2) penalty kn=2e6, theta0=20/25/30 x mu_s=0.40/0.62/0.90, tmax=6ms
  3) rigid contact, theta0=20/30/34/36/40, mu_s=0.62; classification a/b/c/d
     (copied simulate_rigid with added terminal events N>25 or |v_rel|>2.5;
      v2_model.py itself is never modified)
  4) tan(theta0) criterion table.
"""
import hashlib
import json
import os
import sys
from pathlib import Path
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = str(Path(__file__).resolve().parents[3] / "code")
VM_PATH = os.path.join(REPO, "v2_model.py")
sys.path.insert(0, REPO)

import numpy as np  # noqa: E402
from scipy.integrate import solve_ivp  # noqa: E402
import v2_model as vm  # noqa: E402

RATIO = vm.DEFAULT["mu_s"] / vm.DEFAULT["mu_k"]   # 1.215686...
MASS = vm.M
OUT = {}

T_IGNORE = 5e-5
V_STOP_TOL = 1e-3


def P(**over):
    p = dict(vm.DEFAULT)
    p.update(over)
    return p


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def stop_indices(tt, vr, tol=V_STOP_TOL):
    """(i_abs, i_zero): first |v_rel|<tol and first v_rel<=0, both t>t_ignore."""
    i_abs = i_zero = None
    for i in range(1, len(tt)):
        if tt[i] <= T_IGNORE:
            continue
        if i_abs is None and abs(vr[i]) < tol:
            i_abs = i
        if i_zero is None and vr[i] <= 0.0:
            i_zero = i
        if i_abs is not None and i_zero is not None:
            break
    return i_abs, i_zero


def stop_summary(tt, vr):
    i_abs, i_zero = stop_indices(tt, vr)
    cand = [i for i in (i_abs, i_zero) if i is not None]
    i_stop = min(cand) if cand else None
    return dict(i_abs=i_abs, i_zero=i_zero, i_stop=i_stop,
                t_stop_ms=None if i_stop is None else float(tt[i_stop] * 1e3))


def ring_after_stop(tt, vr, i_stop, window=3.0e-4):
    """max |v_rel| in [t_stop, t_stop+window] and window coverage."""
    if i_stop is None:
        return dict(ring_max=None, window_covered_ms=None)
    t0 = tt[i_stop]
    m = (tt >= t0) & (tt <= t0 + window)
    covered = float((tt[-1] - t0) * 1e3)
    return dict(ring_max=float(np.max(np.abs(vr[m]))),
                window_covered_ms=covered)


# ---------------------------------------------------------------------------
# item 1: penalty kn=2e4, theta0=20 deg, find stop / no-stop in 12 ms
# ---------------------------------------------------------------------------
def item1():
    rows = []
    for mu_s in (0.19, 0.20, 0.21, 0.22):
        mu_k = mu_s / RATIO
        p = P(kn=2.0e4, theta0_deg=20.0, mu_s=mu_s, mu_k=mu_k)
        t0 = time.time()
        info, tr = vm.simulate(p, t_max=12e-3)
        wall = time.time() - t0
        tt, vr = tr["tt"], tr["v_rel"]
        st = stop_summary(tt, vr)
        # sampling-robustness rerun (4x denser output grid)
        info2, tr2 = vm.simulate(p, t_max=12e-3, npts=16001)
        st2 = stop_summary(tr2["tt"], tr2["v_rel"])
        # longer horizon: is "never stops" only a 12 ms statement?
        infoL, trL = vm.simulate(p, t_max=30e-3)
        stL = stop_summary(trL["tt"], trL["v_rel"])
        isp = info["i_stop"]  # repo fallback = len-1 when no stop
        row = dict(
            mu_s=mu_s, mu_k=mu_k,
            t_end_ms=info["t_end_ms"], touch_end=info["touch_end"],
            t_stop_ms=st["t_stop_ms"], t_stop_zero_ms=(None if st["i_zero"] is None else float(tt[st["i_zero"]] * 1e3)),
            stopped=st["i_stop"] is not None,
            repo_i_stop=int(info["i_stop"]), repo_i_stop_is_fallback=bool(isp == len(tt) - 1),
            repo_t_stop_ms=float(info["t_stop_ms"]),
            v_rel_min_prestop=float(vr[:isp + 1].min()),
            v_rel_min_full=float(vr.min()),
            v_rel_end=float(vr[-1]),
            xi_end_mm=float(info["xi_end_mm"]),
            N_min=float(info["N_min"]), N_max=float(info["N_max"]),
            N_rel_std=float(info["N_rel_std"]),
            t_stop_dense_ms=st2["t_stop_ms"], v_rel_min_dense=float(tr2["v_rel"].min()),
            t_stop_30ms_ms=stL["t_stop_ms"], v_rel_min_30ms=float(trL["v_rel"].min()),
            wall_s=wall,
        )
        rows.append(row)
        print("[item1] mu_s=%.2f mu_k=%.4f | t_end=%.3f touch=%s stop=%-5s "
              "t_stop=%s v_min=%.5f v_end=%.5f xi_end=%.3f | 16k:t_stop=%s "
              "v_min=%.5f | 30ms:t_stop=%s v_min=%.5f"
              % (mu_s, mu_k, row["t_end_ms"], row["touch_end"], row["stopped"],
                 ("%.4f" % row["t_stop_ms"]) if row["t_stop_ms"] else "None",
                 row["v_rel_min_prestop"], row["v_rel_end"], row["xi_end_mm"],
                 ("%.4f" % row["t_stop_dense_ms"]) if row["t_stop_dense_ms"] else "None",
                 row["v_rel_min_dense"],
                 ("%.4f" % row["t_stop_30ms_ms"]) if row["t_stop_30ms_ms"] else "None",
                 row["v_rel_min_30ms"]))
    stopped = [r["mu_s"] for r in rows if r["stopped"]]
    not_stopped = [r["mu_s"] for r in rows if not r["stopped"]]
    OUT["item1"] = dict(rows=rows, ratio=RATIO,
                        stopped_mu_s=stopped, not_stopped_mu_s=not_stopped)
    return rows


# ---------------------------------------------------------------------------
# item 2: penalty kn=2e6, 3x3 grid, tmax=6ms
# ---------------------------------------------------------------------------
def run_item2_case(theta0_deg, mu_s, convention="ratio", **sim_kw):
    if convention == "ratio":
        mu_k = mu_s / RATIO
    elif convention == "literal":
        mu_k = vm.DEFAULT["mu_k"]
    elif convention == "equal":
        mu_k = mu_s
    else:
        raise ValueError(convention)
    p = P(kn=2.0e6, theta0_deg=theta0_deg, mu_s=mu_s, mu_k=mu_k)
    info, tr = vm.simulate(p, t_max=6e-3, **sim_kw)
    tt, vr = tr["tt"], tr["v_rel"]
    st = stop_summary(tt, vr)
    i_lim = info["i_stop"] if st["i_stop"] is None else st["i_stop"]
    i_lim = min(i_lim, len(tt) - 1)
    N = tr["N"]
    row = dict(
        theta0_deg=theta0_deg, mu_s=mu_s, mu_k=mu_k,
        t_end_ms=info["t_end_ms"], touch_end=info["touch_end"],
        release_events=int(info.get("release_events", 0)),
        t_stop_ms=st["t_stop_ms"], stopped=st["i_stop"] is not None,
        repo_t_stop_ms=float(info["t_stop_ms"]),
        N_min_prestop=float(N[:i_lim + 1].min()),
        N_max_prestop=float(N[:i_lim + 1].max()),
        N_mean_prestop=float(N[:i_lim + 1].mean()),
        N_rel_std_prestop=float(N[:i_lim + 1].std() / max(N[:i_lim + 1].mean(), 1e-12)),
        N_min_full=float(N.min()), N_max_full=float(N.max()),
        v_rel_min=float(vr.min()), v_rel_end=float(vr[-1]),
        xi_end_mm=float(info["xi_end_mm"]),
        loss_before_stop=bool(info["touch_end"] and
                              (st["t_stop_ms"] is None or info["t_end_ms"] < st["t_stop_ms"])),
    )
    return row, info, tr


def item2():
    rows, rows_lit = [], []
    for th in (20.0, 25.0, 30.0):
        for ms in (0.40, 0.62, 0.90):
            row, info, tr = run_item2_case(th, ms, "ratio")
            rows.append(row)
            print("[item2 ratio] th=%4.1f mu_s=%.2f mu_k=%.4f | t_end=%.4f touch=%s "
                  "stop=%-5s t_stop=%s | N:[%.3f,%.3f] rel=%.3f | loss_before_stop=%s"
                  % (th, ms, row["mu_k"], row["t_end_ms"], row["touch_end"],
                     row["stopped"],
                     ("%.4f" % row["t_stop_ms"]) if row["t_stop_ms"] else "None",
                     row["N_min_prestop"], row["N_max_prestop"],
                     row["N_rel_std_prestop"], row["loss_before_stop"]))
            rowl, _, _ = run_item2_case(th, ms, "literal")
            rows_lit.append(rowl)

    # resolution-robustness: rerun every ratio case with max_step/rtol tightened
    ref = []
    for row in rows:
        r2, _, _ = run_item2_case(row["theta0_deg"], row["mu_s"], "ratio",
                                  rtol=1e-9, max_step=2e-6, npts=8001)
        ref.append(dict(theta0_deg=row["theta0_deg"], mu_s=row["mu_s"],
                        t_end_ms=r2["t_end_ms"], touch_end=r2["touch_end"],
                        t_stop_ms=r2["t_stop_ms"], stopped=r2["stopped"],
                        N_max_full=r2["N_max_full"],
                        v_rel_min=r2["v_rel_min"]))
        print("[item2 refine] th=%4.1f mu_s=%.2f | t_end=%.4f touch=%s stop=%-5s "
              "t_stop=%s  (vs base t_end=%.4f touch=%s)"
              % (row["theta0_deg"], row["mu_s"], r2["t_end_ms"], r2["touch_end"],
                 r2["stopped"],
                 ("%.4f" % r2["t_stop_ms"]) if r2["t_stop_ms"] else "None",
                 row["t_end_ms"], row["touch_end"]))
    OUT["item2"] = dict(rows=rows, rows_literal=rows_lit, refine=ref, ratio=RATIO)
    return rows


# ---------------------------------------------------------------------------
# item 3: rigid contact, copied simulate_rigid + added terminal events
# ---------------------------------------------------------------------------
def sim_rigid_capped(p, t_max=6e-3, rtol=1e-8, max_step=1e-5, npts=4001,
                     cap=True, N_cap=25.0, v_cap=2.5):
    """Copy of the solve_ivp call in vm.simulate_rigid with extra terminal
    events N>N_cap and |v_rel|>v_cap (only in this scratch script)."""
    rhs, y0, meta = vm.rigid_factory(p)
    y_anchor = meta["y_anchor"]

    def ev_release(t, s):
        return vm._rigid_N(p, s, y_anchor)
    ev_release.terminal = True
    ev_release.direction = -1

    events, names = [ev_release], ["release"]
    if cap:
        def ev_ncap(t, s):
            return vm._rigid_N(p, s, y_anchor) - N_cap
        ev_ncap.terminal = True
        ev_ncap.direction = 1

        def ev_vcap(t, s):
            x, th, vx, w, z = s
            vr = vx + vm.L * np.cos(th) * w + p["v_board"]
            return abs(vr) - v_cap
        ev_vcap.terminal = True
        ev_vcap.direction = 1
        events += [ev_ncap, ev_vcap]
        names += ["N_cap", "v_cap"]

    sol = solve_ivp(rhs, (0.0, t_max), y0, method="DOP853", rtol=rtol,
                    atol=1e-10, events=events, dense_output=True,
                    max_step=max_step)
    tt = np.linspace(0.0, sol.t[-1], npts)
    S = sol.sol(tt)
    x, th, vx, w, z = S
    cth = np.cos(th)
    v_rel = vx + vm.L * cth * w + p["v_board"]
    N = np.empty_like(tt)
    for i in range(len(tt)):
        _, _, Ni, _ = vm._rigid_terms(p, (x[i], th[i], vx[i], w[i], z[i]),
                                     y_anchor)
        N[i] = Ni
    fired = {names[k]: (float(sol.t_events[k][0]) if sol.t_events[k].size else None)
             for k in range(len(names))}
    st = stop_summary(tt, v_rel)
    ring = ring_after_stop(tt, v_rel, st["i_stop"])
    i_lim = len(tt) - 1 if st["i_stop"] is None else st["i_stop"]
    out = dict(
        contact="rigid", t_end_ms=float(tt[-1] * 1e3),
        touch_end=bool(sol.t_events[0].size > 0),
        fired=fired, n0_check=float(meta["n0_check"]),
        t_stop_ms=st["t_stop_ms"], stopped=st["i_stop"] is not None,
        i_abs=st["i_abs"], i_zero=st["i_zero"],
        N_max=float(N.max()), N_min=float(N.min()),
        N_max_prestop=float(N[:i_lim + 1].max()),
        N_mean_prestop=float(N[:i_lim + 1].mean()),
        N_rel_std_prestop=float(N[:i_lim + 1].std() / max(N[:i_lim + 1].mean(), 1e-12)),
        v_rel_min=float(v_rel.min()), v_rel_max=float(v_rel.max()),
        v_rel_end=float(v_rel[-1]),
        ring_max_after_stop=ring["ring_max"],
        ring_window_covered_ms=ring["window_covered_ms"],
        xi_span_mm=(float(np.ptp(np.concatenate([[0.0], np.cumsum(
            0.5 * (v_rel[:-1] + v_rel[1:]) * np.diff(tt))])[:i_lim + 1]))
            if i_lim > 0 else 0.0),
    )
    return out


def classify(item3_row):
    """Priority: c (release) > d (N or |v_rel| cap) > b (ringing) > a (clean)."""
    flags = dict(
        a_clean_stop=bool(item3_row["stopped"] and not item3_row["touch_end"]
                          and item3_row["fired"].get("N_cap") is None
                          and item3_row["fired"].get("v_cap") is None
                          and (item3_row["ring_max_after_stop"] is not None)
                          and item3_row["ring_max_after_stop"] <= 0.08),
        b_ringing=bool(item3_row["ring_max_after_stop"] is not None
                       and item3_row["ring_max_after_stop"] > 0.08),
        c_release=bool(item3_row["touch_end"]),
        d_cap=bool(item3_row["fired"].get("N_cap") is not None
                   or item3_row["fired"].get("v_cap") is not None),
    )
    if flags["c_release"]:
        cls = "c"
    elif flags["d_cap"]:
        cls = "d"
    elif flags["b_ringing"]:
        cls = "b"
    elif flags["a_clean_stop"]:
        cls = "a"
    else:
        cls = "e(no stop)"
    return cls, flags


def item3():
    rows = []
    for th in (20.0, 30.0, 34.0, 36.0, 40.0):
        p = P(mu_s=0.62, theta0_deg=th, contact="rigid")
        cap = sim_rigid_capped(p, t_max=6e-3, cap=True)
        base = sim_rigid_capped(p, t_max=6e-3, cap=False)
        # resolution check on the capped run
        capf = sim_rigid_capped(p, t_max=6e-3, cap=True, rtol=1e-9,
                                max_step=2e-6, npts=8001)
        cls, flags = classify(cap)
        cls_f, _ = classify(capf)
        row = dict(theta0_deg=th, mu_s=0.62, mu_k=vm.DEFAULT["mu_k"],
                   classification=cls, class_flags=flags, class_fine=cls_f,
                   t_end_cap_ms=cap["t_end_ms"],
                   t_end_base_ms=base["t_end_ms"],
                   event=("release" if cap["fired"].get("release") is not None
                          else "N_cap" if cap["fired"].get("N_cap") is not None
                          else "v_cap" if cap["fired"].get("v_cap") is not None
                          else "none(6ms)"),
                   t_event_ms=(cap["fired"].get("release")
                               or cap["fired"].get("N_cap")
                               or cap["fired"].get("v_cap")),
                   t_stop_ms=cap["t_stop_ms"],
                   N_max_cap=cap["N_max"], N_max_base=base["N_max"],
                   N_min_base=base["N_min"],
                   N_max_prestop=cap["N_max_prestop"],
                   N_rel_std_prestop=cap["N_rel_std_prestop"],
                   ring_max_after_stop=cap["ring_max_after_stop"],
                   ring_window_covered_ms=cap["ring_window_covered_ms"],
                   ring_max_after_stop_base=base["ring_max_after_stop"],
                   ring_window_covered_base_ms=base["ring_window_covered_ms"],
                   v_rel_min=cap["v_rel_min"], v_rel_max=cap["v_rel_max"],
                   v_rel_min_base=base["v_rel_min"],
                   v_rel_max_base=base["v_rel_max"],
                   touch_end=cap["touch_end"],
                   t_end_cap_fine_ms=capf["t_end_ms"],
                   class_fine_consistent=bool(cls_f == cls),
                   n0_check=cap["n0_check"])
        rows.append(row)
        print("[item3] th=%4.1f | class=%s (fine:%s) event=%-9s t_end_cap=%.4f "
              "t_event=%s t_stop=%s | Nmax_cap=%.2f Nmax_base(6ms)=%.2f | "
              "ring(0.3ms)=%s (base %s) | vmin=%.4f vmax=%.3f"
              % (th, cls, cls_f, row["event"], row["t_end_cap_ms"],
                 ("%.4f" % row["t_event_ms"]) if row["t_event_ms"] else "None",
                 ("%.4f" % row["t_stop_ms"]) if row["t_stop_ms"] else "None",
                 row["N_max_cap"], row["N_max_base"],
                 ("%.4f" % row["ring_max_after_stop"]) if row["ring_max_after_stop"] is not None else "None",
                 ("%.4f" % row["ring_max_after_stop_base"]) if row["ring_max_after_stop_base"] is not None else "None",
                 row["v_rel_min_base"], row["v_rel_max_base"]))
    OUT["item3"] = dict(rows=rows, N_cap=25.0, v_cap=2.5, t_max_ms=6.0)
    return rows


# ---------------------------------------------------------------------------
# item 4: tan(theta0) criterion table
# ---------------------------------------------------------------------------
def item4():
    rows = []
    for th in (20.0, 25.0, 30.0, 35.0):
        t = np.tan(np.deg2rad(th))
        rows.append(dict(theta0_deg=th, tan=float(t),
                         mu_s_eq_tan=float(t),
                         mu_s_ratio_mu_k_eq_tan=float(t * RATIO),
                         mu_k_for_ratio=float(t)))
    # inverse-angle cross checks used to compare against items 1-3
    sup = []
    for ms in (0.19, 0.20, 0.21, 0.22):
        sup.append(dict(param="mu_s", value=ms, mu_k=ms / RATIO,
                        theta_static_boundary_deg=float(np.rad2deg(np.arctan(ms))),
                        theta_kinetic_boundary_deg=float(np.rad2deg(np.arctan(ms / RATIO)))))
    for ms in (0.40, 0.62, 0.90):
        sup.append(dict(param="mu_s", value=ms, mu_k=ms / RATIO,
                        theta_static_boundary_deg=float(np.rad2deg(np.arctan(ms))),
                        theta_kinetic_boundary_deg=float(np.rad2deg(np.arctan(ms / RATIO)))))
    print("[item4] theta0  tan      mu_s=tan  mu_s(ratio,mu_k=tan)")
    for r in rows:
        print("[item4] %5.1f  %.5f  %.5f   %.5f"
              % (r["theta0_deg"], r["tan"], r["mu_s_eq_tan"],
                 r["mu_s_ratio_mu_k_eq_tan"]))
    for r in sup:
        print("[item4x] mu_s=%.2f -> mu_k=%.4f | arctan(mu_s)=%.2f deg | "
              "arctan(mu_k)=%.2f deg"
              % (r["value"], r["mu_k"], r["theta_static_boundary_deg"],
                 r["theta_kinetic_boundary_deg"]))
    OUT["item4"] = dict(rows=rows, boundary_map=sup, ratio=RATIO)
    return rows


def main():
    t_start = time.time()
    h_before = sha256(VM_PATH)
    parts = sys.argv[1:] or ["1", "2", "3", "4"]
    if "1" in parts:
        item1()
    if "2" in parts:
        item2()
    if "3" in parts:
        item3()
    if "4" in parts:
        item4()
    h_after = sha256(VM_PATH)
    OUT["meta"] = dict(hash_before=h_before, hash_after=h_after,
                       repo_unchanged=bool(h_before == h_after),
                       wall_s=time.time() - t_start,
                       numpy=np.__version__, scipy=__import__("scipy").__version__,
                       python=sys.version.split()[0],
                       ratio=RATIO)
    with open(os.path.join(HERE, "results_s6b.json"), "w", encoding="utf-8") as f:
        json.dump(OUT, f, ensure_ascii=False, indent=1, default=float)
    print("[meta] v2_model.py sha256 before=%s after=%s unchanged=%s wall=%.1fs"
          % (h_before[:16], h_after[:16], h_before == h_after,
             time.time() - t_start))


if __name__ == "__main__":
    main()
