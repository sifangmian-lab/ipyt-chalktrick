"""Unified v4 4-DOF flexible finite-radius 8-point contact chalk model.

Upgrades v3 (3-DOF rigid rod, point tip, dimensional bristle) to v4 physics:
1. 4th DOF: Euler-Bernoulli bending Ritz mode q with mass-orthogonal shape phi(zeta).
2. Finite cylinder radius R = 3.5 mm with 8 unilateral surface sampling points
   (end rim zeta=1 and sidewall stations zeta=0.97, 2/3, 1/3 at +/- R).
3. Normalized multi-asperity bristle friction s_i (tau_b = l_b / |v_i|, R_i = N_i * s_i
   in dry LuGre) with out-of-contact relaxation and scale-invariant C1 Hermite activity
   (or rational p/(p+p_smooth) when matching COMSOL ChalkTrickV4Apparatus).
4. Optional compliant rotational grip (kt, cx, cy, ct) and exact rigid-surface limit.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from math import cos, exp, sin, sqrt, tanh
from typing import Callable
import numpy as np
from scipy.integrate import solve_ivp


CONTACT_ZETAS = (1.0, 1.0, 0.97, 0.97, 2.0 / 3.0, 2.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0)
CONTACT_SIGNS = (-1.0, 1.0, -1.0, 1.0, -1.0, 1.0, -1.0, 1.0)
N_REF_FOR_SLIP_LEN = 4.0  # Nominal v3 preload mapping l_b = N_ref / sigma0 (40 um at 1e5 N/m)


class InfeasiblePreload(ValueError):
    """The specified static configuration cannot support the preload."""


@dataclass(frozen=True)
class V4Parameters:
    # Core v3-compatible parameter fields
    length_m: float = 0.08
    radius_m: float = 0.0035
    density_kg_m3: float = 2300.0
    gravity_m_s2: float = 9.8
    angle_deg: float = 20.0
    preload_n: float = 4.0
    board_speed_m_s: float = 0.5
    kx_n_m: float = 300.0
    ky_n_m: float = 1.0e6
    kn_n_m: float = 2.0e4
    cn_ns_m: float = 1.0
    mu_s: float = 0.62
    mu_k: float = 0.51
    stribeck_speed_m_s: float = 0.01
    sigma0_n_m: float = 1.0e5
    support_arm_ratio: float = 0.5
    sigma1_ns_m: float = 0.0
    sigma2_ns_m: float = 0.0
    tanh_speed_m_s: float | None = None
    rigid: bool = False
    # v4 physical extensions
    young_pa: float = 3.0e9
    bend_zeta: float = 0.04
    kt_n_m_rad: float = 0.0
    cx_ns_m: float = 0.0
    cy_ns_m: float = 0.0
    ct_nms_rad: float = 0.0
    flexible: bool = True
    finite_radius: bool = True
    normalized_bristle: bool = True
    slip_len_m: float | None = None
    air_relax_s: float = 5.0e-4
    activity_mode: str = "hermite"  # "hermite", "rational" (COMSOL 2um), or "step" (A=1 if pen>0)
    f_smooth_n: float = 1.0e-3
    p_smooth_m: float = 2.0e-6
    steady_init: bool = False
    theta_kick_rad: float = 0.0
    # Apparatus moving-stage generalized inertia & empirical chalk geometry overrides
    stage_mass_x_kg: float = 0.0
    stage_mass_y_kg: float = 0.0
    clamp_inertia_kg_m2: float = 0.0
    mass_override_kg: float | None = None
    inertia_override_kg_m2: float | None = None
    kb_override_n_m: float | None = None
    mode_mass_override_kg: float | None = None


def _shape(zeta: float) -> float:
    return 0.5 * zeta * zeta * (3.0 - zeta) + 0.15 - 1.05 * zeta


def _slope(zeta: float, length: float) -> float:
    return (3.0 * zeta - 1.5 * zeta * zeta - 1.05) / length


def _shape_arr(zeta: np.ndarray) -> np.ndarray:
    return 0.5 * zeta**2 * (3.0 - zeta) + 0.15 - 1.05 * zeta


def _slope_arr(zeta: np.ndarray, length: float) -> np.ndarray:
    return (3.0 * zeta - 1.5 * zeta**2 - 1.05) / length


class V4Model:
    """4-DOF flexible chalk with 8 finite-radius contact stations (16 states)."""

    def __init__(self, p: V4Parameters):
        self.p = p
        self.L = p.length_m
        self.R = p.radius_m
        self.mass = (
            float(p.mass_override_kg)
            if p.mass_override_kg is not None
            else p.density_kg_m3 * np.pi * p.radius_m**2 * p.length_m
        )
        self.inertia = (
            float(p.inertia_override_kg_m2)
            if p.inertia_override_kg_m2 is not None
            else self.mass * p.length_m**2 / 12.0
        )
        self.weight = self.mass * p.gravity_m_s2
        self.mode_mass = (
            float(p.mode_mass_override_kg)
            if p.mode_mass_override_kg is not None
            else self.mass * 9.0 / 2800.0
        )
        self.kb = (
            float(p.kb_override_n_m)
            if p.kb_override_n_m is not None
            else 3.0 * p.young_pa * np.pi * p.radius_m**4 / (4.0 * p.length_m**3)
        )
        self.cb = 2.0 * p.bend_zeta * sqrt(self.kb * self.mode_mass)
        self.has_stage_inertia = (
            p.stage_mass_x_kg > 0.0 or p.stage_mass_y_kg > 0.0 or p.clamp_inertia_kg_m2 > 0.0
        )
        if p.rigid and self.has_stage_inertia:
            raise NotImplementedError("Rigid-surface limit with moving stage inertia is not implemented.")
        self.slip_len = (
            p.slip_len_m if p.slip_len_m is not None else N_REF_FOR_SLIP_LEN / p.sigma0_n_m
        )
        self.zeta_h = 0.5 - p.support_arm_ratio
        self.phi_h = _shape(self.zeta_h)
        self.slope_h = _slope(self.zeta_h, self.L)
        self.stiffness = np.array([p.kx_n_m, p.ky_n_m, p.kt_n_m_rad], dtype=float)

        if p.rigid and (p.tanh_speed_m_s is not None or p.sigma1_ns_m or p.sigma2_ns_m):
            raise ValueError("Rigid-surface limit uses dry LuGre.")
        if p.rigid and not p.normalized_bristle and p.flexible:
            raise ValueError("Rigid-surface comparison requires normalized bristle or rigid rod.")

        if p.finite_radius:
            self.zetas = CONTACT_ZETAS
            self.offsets = tuple(s * p.radius_m for s in CONTACT_SIGNS)
        else:
            self.zetas = (1.0,)
            self.offsets = (0.0,)
        self.n_contacts = len(self.zetas)
        self.phis = tuple(_shape(z) for z in self.zetas)
        self.slopes = tuple(_slope(z, self.L) for z in self.zetas)
        self.zetas_arr = np.asarray(self.zetas, dtype=float)
        self.offsets_arr = np.asarray(self.offsets, dtype=float)
        self.phis_arr = np.asarray(self.phis, dtype=float)
        self.slopes_arr = np.asarray(self.slopes, dtype=float)

        self._solve_initial_equilibrium()

    def _point_scalar(
        self, zeta: float, offset: float, phi: float, b: float, s_th: float, c_th: float, q: float
    ) -> tuple[float, float, float, float, float]:
        sa = sin(q * b)
        ca = cos(q * b)
        along = (zeta - 0.5) * self.L - offset * sa
        across = q * phi + offset * ca
        aq = -offset * ca * b
        bq = phi - offset * sa * b
        rx = along * s_th + across * c_th
        ry = -along * c_th + across * s_th
        xq = aq * s_th + bq * c_th
        yq = -aq * c_th + bq * s_th
        yqq = -(offset * sa * b * b) * c_th - (offset * ca * b * b) * s_th
        return rx, ry, xq, yq, yqq

    def _activity_scalar(self, pen: float) -> float:
        if pen <= 0.0:
            return 0.0
        if self.p.activity_mode == "step":
            return 1.0
        if self.p.activity_mode == "rational":
            return pen / (pen + self.p.p_smooth_m)
        d_s = self.p.f_smooth_n / max(self.p.kn_n_m, 1.0)
        if pen >= d_s:
            return 1.0
        u = pen / d_s
        return u * u * (3.0 - 2.0 * u)

    def _activity_array(self, pen: np.ndarray) -> np.ndarray:
        if self.p.activity_mode == "step":
            return np.where(pen > 0.0, 1.0, 0.0)
        if self.p.activity_mode == "rational":
            return np.where(pen > 0.0, pen / (pen + self.p.p_smooth_m), 0.0)
        d_s = self.p.f_smooth_n / max(self.p.kn_n_m, 1.0)
        u = np.clip(pen / d_s, 0.0, 1.0)
        return u * u * (3.0 - 2.0 * u)

    def _mu_scalar(self, v: float) -> float:
        r = v / self.p.stribeck_speed_m_s
        return self.p.mu_k + (self.p.mu_s - self.p.mu_k) * (exp(-r * r) if r * r < 700.0 else 0.0)

    def _mu_array(self, v: np.ndarray) -> np.ndarray:
        r2 = np.minimum((v / self.p.stribeck_speed_m_s) ** 2, 700.0)
        return self.p.mu_k + (self.p.mu_s - self.p.mu_k) * np.exp(-r2)

    def _solve_initial_equilibrium(self) -> None:
        p = self.p
        theta0 = np.radians(p.angle_deg)
        s_th, c_th = sin(theta0), cos(theta0)

        def eval_for_q(q_val: float):
            pts = [
                self._point_scalar(self.zetas[i], self.offsets[i], self.phis[i], self.slopes[i], s_th, c_th, q_val)
                for i in range(self.n_contacts)
            ]
            h = self._point_scalar(self.zeta_h, 0.0, self.phi_h, self.slope_h, s_th, c_th, q_val)
            rys = [pt[1] for pt in pts]
            lead_idx = int(np.argmin(rys))
            if p.rigid:
                yc = -rys[lead_idx]
                normals = [p.preload_n if i == lead_idx else 0.0 for i in range(self.n_contacts)]
            else:
                # Solve sum_i kn * max(-(yc + ry_i), 0) = preload_n monotonically
                ry_min = min(rys)
                lo = -max(rys) - p.preload_n / p.kn_n_m - 0.05
                hi = -ry_min
                for _ in range(90):
                    mid = 0.5 * (lo + hi)
                    n_sum = sum(p.kn_n_m * max(-(mid + ry), 0.0) for ry in rys)
                    if n_sum > p.preload_n:
                        lo = mid
                    else:
                        hi = mid
                yc = 0.5 * (lo + hi)
                normals = [p.kn_n_m * max(-(yc + ry), 0.0) for ry in rys]

            # Moment balance about H (with grip torque = 0 at rest pose):
            # sum_i [ -(ry_i - ry_h)*(-R_i) + (rx_i - rx_h)*N_i ] - (-rx_h)*mg = 0
            # With common tangential ratio s0: R_i = N_i * s0 =>
            # s0 * sum_i (ry_i - ry_h)*N_i + sum_i (rx_i - rx_h)*N_i + rx_h * mg = 0
            denom = sum((pts[i][1] - h[1]) * normals[i] for i in range(self.n_contacts))
            num = sum((pts[i][0] - h[0]) * normals[i] for i in range(self.n_contacts)) + h[0] * self.weight
            s0 = -num / denom
            if p.steady_init:
                # Steady-sliding initialization at board speed (for periodic-dash regime)
                mu_u = self._mu_scalar(p.board_speed_m_s)
                if p.rigid:
                    s_eff = mu_u
                else:
                    act = self._activity_scalar(max(-(yc + rys[lead_idx]), 0.0))
                    s_eff = (act * p.board_speed_m_s / self.slip_len) / (
                        act * p.board_speed_m_s / (self.slip_len * mu_u) + (1.0 - act) / p.air_relax_s
                    )
                fx_0 = p.preload_n * s_eff
                fy_0 = self.weight - p.preload_n
                tau_0 = -(
                    -h[1] * fx_0
                    + h[0] * fy_0
                    + sum(pts[i][1] * normals[i] * s_eff + pts[i][0] * normals[i] for i in range(self.n_contacts))
                )
                s_vec = [s_eff if normals[i] > 0.0 else 0.0 for i in range(self.n_contacts)]
            else:
                fx_0 = sum(normals[i] * s0 for i in range(self.n_contacts))
                fy_0 = self.weight - sum(normals)
                tau_0 = 0.0
                s_vec = [s0 if normals[i] > 0.0 else 0.0 for i in range(self.n_contacts)]

            q_modal_ext = (
                h[2] * fx_0
                + h[3] * fy_0
                + self.slope_h * tau_0
                + sum(
                    pts[i][2] * (-normals[i] * s_vec[i]) + pts[i][3] * normals[i]
                    for i in range(self.n_contacts)
                )
            )
            return yc, h, pts, normals, s0, s_vec, fx_0, fy_0, tau_0, q_modal_ext, lead_idx

        q = 0.0
        if p.flexible:
            for _ in range(80):
                res = eval_for_q(q)
                q_new = res[9] / self.kb
                dq = q_new - q
                q = q + 0.9 * dq
                if abs(dq) * self.kb < 1e-13:
                    break
        yc, h, pts, normals, s0, s_vec, fx_0, fy_0, tau_0, q_modal_ext, lead_idx = eval_for_q(q)

        if not p.steady_init and abs(s0) > p.mu_s:
            raise InfeasiblePreload(
                f"Static preload requires |s0|={abs(s0):.6g} > mu_s={p.mu_s:.6g}."
            )
        if p.rigid:
            for i in range(self.n_contacts):
                if i != lead_idx and yc + pts[i][1] < -1e-7:
                    raise InfeasiblePreload("Secondary contact penetrates in rigid preload state.")

        self.lead_idx = lead_idx
        self.initial_s0 = float(s0)
        self.initial_friction_n = float(sum(normals[i] * s_vec[i] for i in range(self.n_contacts)))
        self.spring_preload = np.array([fx_0, fy_0, tau_0], dtype=float)
        self.support0 = np.array([h[0], yc + h[1], theta0 + q * self.slope_h], dtype=float)

        y0 = np.zeros(8 + self.n_contacts, dtype=float)
        y0[1] = yc
        y0[2] = theta0
        y0[3] = q
        for i in range(self.n_contacts):
            if normals[i] > 0.0:
                if p.normalized_bristle:
                    y0[8 + i] = s_vec[i]
                else:
                    y0[8 + i] = (normals[i] * s_vec[i]) / p.sigma0_n_m
        self.initial = y0

    def loads(self, state: np.ndarray, board_speed: float) -> tuple[np.ndarray, float, float, np.ndarray]:
        """Return net (fx, fy), net_torque, net_modal_force, s_dot_array at a single state."""
        rhs_vec = self.rhs(0.0, state, board_speed_override=board_speed)
        net_fx = rhs_vec[4] * self.mass
        net_fy = rhs_vec[5] * self.mass
        q, omega, wq = state[3], state[6], state[7]
        i_eff = self.inertia + self.mode_mass * q * q
        net_tau = rhs_vec[6] * i_eff + 2.0 * self.mode_mass * q * wq * omega
        if self.p.flexible:
            net_modal = (rhs_vec[7] - q * omega * omega) * self.mode_mass
        else:
            net_modal = 0.0
        return np.array([net_fx, net_fy]), float(net_tau), float(net_modal), np.asarray(rhs_vec[8:])

    def rhs(self, _t: float, state: np.ndarray, *, board_speed_override: float | None = None) -> tuple[float, ...]:
        p = self.p
        u_board = p.board_speed_m_s if board_speed_override is None else board_speed_override
        xc, yc, angle, q, vx, vy, omega, wq = (
            float(state[0]), float(state[1]), float(state[2]), float(state[3]),
            float(state[4]), float(state[5]), float(state[6]), float(state[7]),
        )
        s_th, c_th = sin(angle), cos(angle)
        hx, hy, hxq, hyq, _ = self._point_scalar(self.zeta_h, 0.0, self.phi_h, self.slope_h, s_th, c_th, q)
        hvx = vx - hy * omega + hxq * wq
        hvy = vy + hx * omega + hyq * wq
        dx_g = xc + hx - self.support0[0]
        dy_g = yc + hy - self.support0[1]
        dth_g = angle + q * self.slope_h - self.support0[2]
        omega_g = omega + wq * self.slope_h

        fx_g = self.spring_preload[0] - p.kx_n_m * dx_g - p.cx_ns_m * hvx
        fy_g = self.spring_preload[1] - p.ky_n_m * dy_g - p.cy_ns_m * hvy
        tau_g = self.spring_preload[2] - p.kt_n_m_rad * dth_g - p.ct_nms_rad * omega_g

        fx = fx_g
        fy = fy_g
        torque = -hy * fx_g + hx * fy_g + tau_g
        modal = hxq * fx_g + hyq * fy_g + self.slope_h * tau_g - self.kb * q - self.cb * wq
        i_eff = self.inertia + self.mode_mass * q * q

        s_dots = [0.0] * self.n_contacts
        if p.rigid:
            i = self.lead_idx
            rx, ry, xq, yq, yqq = self._point_scalar(
                self.zetas[i], self.offsets[i], self.phis[i], self.slopes[i], s_th, c_th, q
            )
            s_i = float(state[8 + i])
            v_slip = vx - ry * omega + xq * wq + u_board
            mu_v = self._mu_scalar(v_slip)
            s_dot = (v_slip - abs(v_slip) * s_i / mu_v) / self.slip_len
            flex_flag = 1.0 if p.flexible else 0.0
            a_conv = -ry * omega * omega + 2.0 * xq * omega * wq + yqq * wq * wq
            a_free = (
                (fy_g - self.weight) / self.mass
                + rx * (torque - 2.0 * self.mode_mass * q * wq * omega) / i_eff
                + flex_flag * yq * (modal / self.mode_mass + q * omega * omega)
                + a_conv
            )
            m_inv_eff = (
                1.0 / self.mass
                + rx * (rx + ry * s_i) / i_eff
                + flex_flag * yq * (yq - xq * s_i) / self.mode_mass
            )
            if m_inv_eff <= 1e-9:
                normal = 0.0
            else:
                normal = max(0.0, -a_free / m_inv_eff)
            if normal <= 1e-9 * p.preload_n:
                s_dot = -s_i / p.air_relax_s if u_board > 0.0 else 0.0
            s_dots[i] = s_dot
            ft = -normal * s_i
            fx += ft
            fy += normal
            torque += -ry * ft + rx * normal
            modal += xq * ft + yq * normal
        else:
            use_tanh = p.tanh_speed_m_s is not None
            use_visc = (p.sigma1_ns_m != 0.0) or (p.sigma2_ns_m != 0.0)
            for i in range(self.n_contacts):
                rx, ry, xq, yq, _ = self._point_scalar(
                    self.zetas[i], self.offsets[i], self.phis[i], self.slopes[i], s_th, c_th, q
                )
                gap = yc + ry
                pen = -gap if gap < 0.0 else 0.0
                v_slip = vx - ry * omega + xq * wq + u_board
                v_n = vy + rx * omega + yq * wq
                if pen <= 0.0:
                    if not use_tanh and p.normalized_bristle and u_board > 0.0:
                        s_dots[i] = -float(state[8 + i]) / p.air_relax_s
                    continue
                act = self._activity_scalar(pen)
                v_close = -v_n if v_n < 0.0 else 0.0
                normal = p.kn_n_m * pen + p.cn_ns_m * act * v_close
                if use_tanh:
                    ft = -normal * p.mu_k * tanh(v_slip / p.tanh_speed_m_s)
                elif p.normalized_bristle:
                    s_i = float(state[8 + i])
                    mu_v = self._mu_scalar(v_slip)
                    s_dot = act * (v_slip - abs(v_slip) * s_i / mu_v) / self.slip_len - (
                        (1.0 - act) * s_i / p.air_relax_s if u_board > 0.0 else 0.0
                    )
                    s_dots[i] = s_dot
                    if use_visc:
                        r_val = normal * (s_i + (p.sigma1_ns_m / p.sigma0_n_m) * s_dot) + act * p.sigma2_ns_m * v_slip
                    else:
                        r_val = normal * s_i
                    ft = -r_val
                else:
                    # Ablation branch: v3-style dimensional bristle state z
                    z_i = float(state[8 + i])
                    mu_v = self._mu_scalar(v_slip)
                    bristle = p.sigma0_n_m * z_i
                    active_b = normal > 1e-9 * p.preload_n
                    z_dot = (
                        v_slip - abs(v_slip) * bristle / max(normal * mu_v, 1e-12)
                        if active_b
                        else 0.0
                    )
                    s_dots[i] = z_dot
                    r_val = (bristle + p.sigma1_ns_m * z_dot + p.sigma2_ns_m * v_slip) if active_b else 0.0
                    ft = -r_val
                fx += ft
                fy += normal
                torque += -ry * ft + rx * normal
                modal += xq * ft + yq * normal

        if self.has_stage_inertia:
            j_h = np.array(
                [
                    [1.0, 0.0, -hy, hxq],
                    [0.0, 1.0, hx, hyq],
                    [0.0, 0.0, 1.0, self.slope_h],
                ],
                dtype=float,
            )
            c_h = np.array(
                [
                    -hx * omega * omega - 2.0 * hyq * omega * wq,
                    -hy * omega * omega + 2.0 * hxq * omega * wq,
                    0.0,
                ],
                dtype=float,
            )
            d_st = np.array([p.stage_mass_x_kg, p.stage_mass_y_kg, p.clamp_inertia_kg_m2], dtype=float)
            q_vec = np.array(
                [
                    fx,
                    fy - self.mass * p.gravity_m_s2,
                    torque - 2.0 * self.mode_mass * q * wq * omega,
                    modal + self.mode_mass * q * omega * omega,
                ],
                dtype=float,
            )
            m_base = np.diag([self.mass, self.mass, i_eff, self.mode_mass])
            m_tot = m_base + (j_h.T * d_st) @ j_h
            q_eff = q_vec - j_h.T @ (d_st * c_h)
            if p.flexible:
                acc = np.linalg.solve(m_tot, q_eff)
                ax, ay, alpha, aq = float(acc[0]), float(acc[1]), float(acc[2]), float(acc[3])
            else:
                acc3 = np.linalg.solve(m_tot[:3, :3], q_eff[:3])
                ax, ay, alpha, aq = float(acc3[0]), float(acc3[1]), float(acc3[2]), 0.0
        else:
            ax = fx / self.mass
            ay = fy / self.mass - p.gravity_m_s2
            alpha = (torque - 2.0 * self.mode_mass * q * wq * omega) / i_eff
            aq = (modal / self.mode_mass + q * omega * omega) if p.flexible else 0.0
        return (vx, vy, omega, wq, ax, ay, alpha, aq, *s_dots)

    def _point_arrays(self, zeta: float, offset: float, phi: float, b: float, state: np.ndarray):
        """Vectorized geometry/velocity over time columns of state (shape [N_s, N_t])."""
        angle = state[2]
        q = state[3]
        s_th, c_th = np.sin(angle), np.cos(angle)
        sa, ca = np.sin(q * b), np.cos(q * b)
        along = (zeta - 0.5) * self.L - offset * sa
        across = q * phi + offset * ca
        aq = -offset * ca * b
        bq = phi - offset * sa * b
        rx = along * s_th + across * c_th
        ry = -along * c_th + across * s_th
        xq = aq * s_th + bq * c_th
        yq = -aq * c_th + bq * s_th
        vx = state[4] - ry * state[6] + xq * state[7]
        vy = state[5] + rx * state[6] + yq * state[7]
        yqq = -(offset * sa * b * b) * c_th - (offset * ca * b * b) * s_th
        return rx, ry, xq, yq, yqq, vx, vy

    def sample_all(self, t: np.ndarray, state: np.ndarray) -> dict[str, np.ndarray]:
        """Vectorized observable, force, contact, energy, and deposition diagnostics."""
        p = self.p
        u_board = p.board_speed_m_s
        xc, yc, angle, q = state[0], state[1], state[2], state[3]
        vx, vy, omega, wq = state[4], state[5], state[6], state[7]
        nt = t.size
        nc = self.n_contacts

        hx, hy, hxq, hyq, _, hvx, hvy = self._point_arrays(self.zeta_h, 0.0, self.phi_h, self.slope_h, state)
        dx_g = xc + hx - self.support0[0]
        dy_g = yc + hy - self.support0[1]
        dth_g = angle + q * self.slope_h - self.support0[2]
        omega_g = omega + wq * self.slope_h
        fx_g = self.spring_preload[0] - p.kx_n_m * dx_g - p.cx_ns_m * hvx
        fy_g = self.spring_preload[1] - p.ky_n_m * dy_g - p.cy_ns_m * hvy
        tau_g = self.spring_preload[2] - p.kt_n_m_rad * dth_g - p.ct_nms_rad * omega_g

        gaps = np.empty((nc, nt), dtype=float)
        normals = np.zeros((nc, nt), dtype=float)
        resistances = np.zeros((nc, nt), dtype=float)
        v_slips = np.empty((nc, nt), dtype=float)
        board_x = np.empty((nc, nt), dtype=float)
        activities = np.zeros((nc, nt), dtype=float)
        m1_rates = np.zeros((nc, nt), dtype=float)
        m2_rates = np.zeros((nc, nt), dtype=float)
        bristle_energies = np.zeros(nt, dtype=float)
        damping_contact_power = np.zeros(nt, dtype=float)
        normal_pot_energy = np.zeros(nt, dtype=float)

        if p.rigid:
            i = self.lead_idx
            for k in range(nc):
                rx_k, ry_k, xq_k, _, _, vx_k, _ = self._point_arrays(
                    self.zetas[k], self.offsets[k], self.phis[k], self.slopes[k], state
                )
                gaps[k] = yc + ry_k
                v_slips[k] = vx_k + u_board
                board_x[k] = xc + rx_k + u_board * t

            rx, ry, xq, yq, yqq, vx_i, _ = self._point_arrays(
                self.zetas[i], self.offsets[i], self.phis[i], self.slopes[i], state
            )
            s_i = state[8 + i]
            v_i = v_slips[i]
            mu_v = self._mu_array(v_i)
            i_eff = self.inertia + self.mode_mass * q * q
            torque_g_only = -hy * fx_g + hx * fy_g + tau_g
            modal_g_only = hxq * fx_g + hyq * fy_g + self.slope_h * tau_g - self.kb * q - self.cb * wq
            flex_flag = 1.0 if p.flexible else 0.0
            a_conv = -ry * omega**2 + 2.0 * xq * omega * wq + yqq * wq**2
            a_free = (
                (fy_g - self.weight) / self.mass
                + rx * (torque_g_only - 2.0 * self.mode_mass * q * wq * omega) / i_eff
                + flex_flag * yq * (modal_g_only / self.mode_mass + q * omega**2)
                + a_conv
            )
            m_inv_eff = (
                1.0 / self.mass
                + rx * (rx + ry * s_i) / i_eff
                + flex_flag * yq * (yq - xq * s_i) / self.mode_mass
            )
            n_val = np.where(m_inv_eff > 1e-9, np.maximum(0.0, -a_free / np.maximum(m_inv_eff, 1e-12)), 0.0)
            normals[i] = n_val
            resistances[i] = n_val * s_i
            activities[i] = np.where(n_val > 1e-9 * p.preload_n, 1.0, 0.0)
            m1_rates[i] = n_val * np.abs(v_i)
            m2_rates[i] = np.where(
                activities[i] > 0.0,
                (resistances[i] ** 2) * np.abs(v_i) / np.maximum(n_val * mu_v, 1e-12),
                0.0,
            )
        else:
            use_tanh = p.tanh_speed_m_s is not None
            use_visc = (p.sigma1_ns_m != 0.0) or (p.sigma2_ns_m != 0.0)
            for i in range(nc):
                rx, ry, xq, yq, _, vx_i, vy_i = self._point_arrays(
                    self.zetas[i], self.offsets[i], self.phis[i], self.slopes[i], state
                )
                gap = yc + ry
                gaps[i] = gap
                pen = np.maximum(-gap, 0.0)
                act = self._activity_array(pen)
                activities[i] = act
                v_n = vy_i
                v_close = np.maximum(-v_n, 0.0)
                n_i = np.where(pen > 0.0, p.kn_n_m * pen + p.cn_ns_m * act * v_close, 0.0)
                normals[i] = n_i
                v_i = vx_i + u_board
                v_slips[i] = v_i
                board_x[i] = xc + rx + u_board * t
                normal_pot_energy += 0.5 * p.kn_n_m * pen**2
                damping_contact_power += np.where(pen > 0.0, p.cn_ns_m * act * v_close**2, 0.0)

                if use_tanh:
                    r_i = n_i * p.mu_k * np.tanh(v_i / p.tanh_speed_m_s)
                    resistances[i] = r_i
                    m1_rates[i] = n_i * np.abs(v_i)
                    m2_rates[i] = r_i * v_i
                elif p.normalized_bristle:
                    s_i = state[8 + i]
                    mu_v = self._mu_array(v_i)
                    s_dot = act * (v_i - np.abs(v_i) * s_i / mu_v) / self.slip_len - (
                        (1.0 - act) * s_i / p.air_relax_s if u_board > 0.0 else 0.0
                    )
                    if use_visc:
                        r_i = np.where(
                            pen > 0.0,
                            n_i * (s_i + (p.sigma1_ns_m / p.sigma0_n_m) * s_dot) + act * p.sigma2_ns_m * v_i,
                            0.0,
                        )
                        m2_rates[i] = np.where(pen > 0.0, r_i * v_i - n_i * self.slip_len * s_i * s_dot, 0.0)
                    else:
                        r_i = np.where(pen > 0.0, n_i * s_i, 0.0)
                        # Exact irreversible rate for dry LuGre: N * s^2 * |v| / mu(v)
                        m2_rates[i] = np.where(pen > 0.0, act * n_i * (s_i**2) * np.abs(v_i) / np.maximum(mu_v, 1e-12), 0.0)
                    resistances[i] = r_i
                    m1_rates[i] = n_i * np.abs(v_i)
                else:
                    z_i = state[8 + i]
                    mu_v = self._mu_array(v_i)
                    bristle = p.sigma0_n_m * z_i
                    active_b = n_i > 1e-9 * p.preload_n
                    z_dot = np.where(active_b, v_i - np.abs(v_i) * bristle / np.maximum(n_i * mu_v, 1e-12), 0.0)
                    r_i = np.where(active_b, bristle + p.sigma1_ns_m * z_dot + p.sigma2_ns_m * v_i, 0.0)
                    resistances[i] = r_i
                    m1_rates[i] = n_i * np.abs(v_i)
                    m2_rates[i] = np.where(active_b, r_i * v_i - bristle * z_dot, 0.0)
                    bristle_energies += 0.5 * p.sigma0_n_m * z_i**2

        # Mechanical energy (exact 4-DOF + optional moving stage inertia + grip springs + contact springs)
        t_kin = (
            0.5 * self.mass * (vx**2 + vy**2)
            + 0.5 * (self.inertia + self.mode_mass * q**2) * omega**2
            + (0.5 * self.mode_mass * wq**2 if p.flexible else 0.0)
        )
        if self.has_stage_inertia:
            t_kin += (
                0.5 * p.stage_mass_x_kg * hvx**2
                + 0.5 * p.stage_mass_y_kg * hvy**2
                + 0.5 * p.clamp_inertia_kg_m2 * omega_g**2
            )
        v_grav = self.weight * yc
        v_bend = 0.5 * self.kb * q**2 if p.flexible else 0.0
        v_grip = (
            0.5 * p.kx_n_m * dx_g**2 - self.spring_preload[0] * dx_g
            + 0.5 * p.ky_n_m * dy_g**2 - self.spring_preload[1] * dy_g
            + 0.5 * p.kt_n_m_rad * dth_g**2 - self.spring_preload[2] * dth_g
        )
        mech_e = t_kin + v_grav + v_bend + v_grip + normal_pot_energy

        # Tip reference (zeta=1, r=0) and leading point kinematics
        rx_tip, _, _, _, _, vx_tip, _ = self._point_arrays(1.0, 0.0, _shape(1.0), _slope(1.0, self.L), state)
        tip_x = xc + rx_tip
        tip_v_rel = vx_tip + u_board
        xi_tip = tip_x - tip_x[0] + u_board * t

        lead_board = board_x[self.lead_idx]
        xi_lead = lead_board - lead_board[0]

        n_tot = normals.sum(axis=0)
        n_side = normals[2:].sum(axis=0) if nc >= 3 else np.zeros(nt)
        r_tot = resistances.sum(axis=0)
        gap_min = gaps.min(axis=0)

        board_power = r_tot * u_board
        fric_power = (resistances * v_slips).sum(axis=0)
        grip_damp_power = p.cx_ns_m * hvx**2 + p.cy_ns_m * hvy**2 + p.ct_nms_rad * omega_g**2
        bend_damp_power = (self.cb * wq**2) if p.flexible else np.zeros(nt)
        damp_power = grip_damp_power + bend_damp_power + damping_contact_power

        return {
            "t": t,
            "gap_min": gap_min,
            "gaps": gaps,
            "normals": normals,
            "normal_tot": n_tot,
            "normal_side": n_side,
            "resistances": resistances,
            "resistance_tot": r_tot,
            "v_slips": v_slips,
            "lead_v_slip": v_slips[self.lead_idx],
            "tip_v_rel": tip_v_rel,
            "board_x": board_x,
            "xi_tip": xi_tip,
            "xi_lead": xi_lead,
            "activities": activities,
            "m1_rates": m1_rates,
            "m2_rates": m2_rates,
            "m1_rate_tot": m1_rates.sum(axis=0),
            "m2_rate_tot": m2_rates.sum(axis=0),
            "mech_e": mech_e,
            "bristle_energy": bristle_energies,
            "board_power": board_power,
            "fric_power": fric_power,
            "damp_power": damp_power,
            "grip_damp_power": grip_damp_power,
            "bend_damp_power": bend_damp_power,
            "contact_damp_power": damping_contact_power,
        }

    def interface_energy_budget(self, t: np.ndarray, state: np.ndarray) -> dict:
        """Compute 4-DOF mechanical and 4-term normalized-bristle interface energy budget."""
        p = self.p
        if p.rigid or (not p.normalized_bristle) or (p.tanh_speed_m_s is not None) or (p.sigma1_ns_m != 0.0) or (p.sigma2_ns_m != 0.0):
            raise ValueError("interface_energy_budget requires compliant dry normalized-bristle v4 model.")
        obs = self.sample_all(t, state)
        nc = self.n_contacts
        normals = obs["normals"]
        acts = obs["activities"]
        v_slips = obs["v_slips"]
        s_states = state[8 : 8 + nc]

        mu_mat = self._mu_array(v_slips)
        e_s_mat = 0.5 * normals * self.slip_len * (s_states ** 2)
        p_irr_slip_mat = acts * normals * (s_states ** 2) * np.abs(v_slips) / np.maximum(mu_mat, 1e-12)
        p_act_leak_mat = (1.0 - acts) * normals * s_states * v_slips
        if p.board_speed_m_s > 0.0:
            p_air_relax_mat = (1.0 - acts) * normals * self.slip_len * (s_states ** 2) / p.air_relax_s
        else:
            p_air_relax_mat = np.zeros_like(normals)

        n_dot_mat = np.gradient(normals, t, axis=1)
        p_load_coupling_mat = -0.5 * self.slip_len * (s_states ** 2) * n_dot_mat

        e_s = e_s_mat.sum(axis=0)
        p_irr_slip = p_irr_slip_mat.sum(axis=0)
        p_act_leak = p_act_leak_mat.sum(axis=0)
        p_air_relax = p_air_relax_mat.sum(axis=0)
        p_load_coupling = p_load_coupling_mat.sum(axis=0)

        w_board = float(np.trapezoid(obs["board_power"], t))
        w_fric = float(np.trapezoid(obs["fric_power"], t))
        w_damp = float(np.trapezoid(obs["damp_power"], t))
        w_damp_grip = float(np.trapezoid(obs["grip_damp_power"], t))
        w_damp_bend = float(np.trapezoid(obs["bend_damp_power"], t))
        w_damp_contact = float(np.trapezoid(obs["contact_damp_power"], t))
        de_mech = float(obs["mech_e"][-1] - obs["mech_e"][0])
        mech_scale = max(abs(w_board) + abs(w_fric) + abs(w_damp) + abs(de_mech), 1e-12)
        mech_closure_rel_err = abs(de_mech - (w_board - w_fric - w_damp)) / mech_scale

        de_s = float(e_s[-1] - e_s[0])
        w_irr_slip = float(np.trapezoid(p_irr_slip, t))
        w_act_leak = float(np.trapezoid(p_act_leak, t))
        w_air_relax = float(np.trapezoid(p_air_relax, t))
        # Midpoint Stieltjes quadrature captures piecewise-smooth kinks in N_i(t) accurately
        s2_mid = 0.5 * (s_states[:, :-1] ** 2 + s_states[:, 1:] ** 2)
        dn = np.diff(normals, axis=1)
        w_load_coupling = float(-0.5 * self.slip_len * np.sum(s2_mid * dn))

        iface_lhs = w_fric - de_s
        iface_rhs = w_irr_slip + w_act_leak + w_air_relax + w_load_coupling
        iface_scale = max(abs(w_fric) + abs(de_s) + abs(w_irr_slip) + abs(w_load_coupling), 1e-12)
        iface_closure_rel_err = abs(iface_lhs - iface_rhs) / iface_scale

        return {
            "obs": obs,
            "bristle_storage_j": e_s,
            "p_irr_slip": p_irr_slip,
            "p_act_leak": p_act_leak,
            "p_air_relax": p_air_relax,
            "p_load_coupling": p_load_coupling,
            "w_board_j": w_board,
            "w_fric_j": w_fric,
            "w_damp_j": w_damp,
            "w_damp_grip_j": w_damp_grip,
            "w_damp_bend_j": w_damp_bend,
            "w_damp_contact_j": w_damp_contact,
            "de_mech_j": de_mech,
            "mech_closure_rel_err": float(mech_closure_rel_err),
            "de_s_j": de_s,
            "w_irr_slip_j": w_irr_slip,
            "w_act_leak_j": w_act_leak,
            "w_air_relax_j": w_air_relax,
            "w_load_coupling_j": w_load_coupling,
            "w_iface_lhs_j": float(iface_lhs),
            "w_iface_rhs_j": float(iface_rhs),
            "iface_closure_rel_err": float(iface_closure_rel_err),
        }


def integrate_v4(
    model: V4Model,
    max_step: float = 20e-6,
    *,
    rtol: float = 1e-8,
    atol: float | np.ndarray | None = None,
    horizon: float = 0.012,
    stop_at_velocity_zero: bool = True,
    stop_at_force_zero: bool = True,
    stop_at_gap_opening: bool = True,
    method: str = "LSODA",
    initial_omega: float = 0.0,
    initial_state: np.ndarray | None = None,
    board_speed_fn: Callable[[float], float] | None = None,
):
    """Integrate the v4 model with clean event detection for velocity zero, unload, and gap opening."""
    p = model.p
    lead = model.lead_idx
    z_l, r_l, phi_l, b_l = model.zetas[lead], model.offsets[lead], model.phis[lead], model.slopes[lead]

    def first_stop(t_cur, state):
        _, ry, xq, _, _ = model._point_scalar(z_l, r_l, phi_l, b_l, sin(state[2]), cos(state[2]), state[3])
        u_cur = p.board_speed_m_s if board_speed_fn is None else float(board_speed_fn(t_cur))
        return state[4] - ry * state[6] + xq * state[7] + u_cur

    def force_loss(t_cur, state):
        u_cur = None if board_speed_fn is None else float(board_speed_fn(t_cur))
        rhs_vec = model.rhs(0.0, state, board_speed_override=u_cur)
        if p.rigid:
            s_i = state[8 + lead]
            ft_lead = -rhs_vec[4] * model.mass
            # Recover normal from fy balance cleanly
            s_th, c_th = sin(state[2]), cos(state[2])
            hx, hy, hxq, hyq, _ = model._point_scalar(
                model.zeta_h, 0.0, model.phi_h, model.slope_h, s_th, c_th, state[3]
            )
            hvy = state[5] + hx * state[6] + hyq * state[7]
            dy_g = state[1] + hy - model.support0[1]
            fy_g = model.spring_preload[1] - p.ky_n_m * dy_g - p.cy_ns_m * hvy
            return (rhs_vec[5] + p.gravity_m_s2) * model.mass - fy_g
        s_th, c_th = sin(state[2]), cos(state[2])
        n_tot = 0.0
        for i in range(model.n_contacts):
            rx, ry, _, yq, _ = model._point_scalar(
                model.zetas[i], model.offsets[i], model.phis[i], model.slopes[i], s_th, c_th, state[3]
            )
            pen = -(state[1] + ry)
            if pen > 0.0:
                act = model._activity_scalar(pen)
                v_n = state[5] + rx * state[6] + yq * state[7]
                n_tot += p.kn_n_m * pen + p.cn_ns_m * act * (-v_n if v_n < 0.0 else 0.0)
        return n_tot

    def gap_opening(_, state):
        s_th, c_th = sin(state[2]), cos(state[2])
        g_min = 1.0
        for i in range(model.n_contacts):
            _, ry, _, _, _ = model._point_scalar(
                model.zetas[i], model.offsets[i], model.phis[i], model.slopes[i], s_th, c_th, state[3]
            )
            g = state[1] + ry
            if g < g_min:
                g_min = g
        return -g_min

    events = []
    names = []
    first_stop.direction = -1
    first_stop.terminal = stop_at_velocity_zero
    events.append(first_stop)
    names.append("first_velocity_zero")

    if stop_at_force_zero:
        force_loss.direction = -1
        force_loss.terminal = True
        events.append(force_loss)
        names.append("normal_force_zero")
    if (not p.rigid) and stop_at_gap_opening:
        gap_opening.direction = -1
        gap_opening.terminal = True
        events.append(gap_opening)
        names.append("geometric_gap_opening")

    if initial_state is not None:
        initial = np.asarray(initial_state, dtype=float).copy()
        if initial.shape != model.initial.shape:
            raise ValueError(f"Expected initial_state shape {model.initial.shape}, got {initial.shape}")
    else:
        initial = model.initial.copy()
        initial[2] += p.theta_kick_rad
        initial[6] = initial_omega
    n_state = len(initial)
    if atol is None:
        atol_vec = np.full(n_state, rtol * 0.01)
        atol_vec[3] = min(atol_vec[3], 1e-11)
        atol_vec[8:] = min(float(atol_vec[8]), 1e-11)
    else:
        atol_vec = atol

    rhs_fn = (
        model.rhs
        if board_speed_fn is None
        else (lambda t_cur, st: model.rhs(t_cur, st, board_speed_override=float(board_speed_fn(t_cur))))
    )

    sol = solve_ivp(
        rhs_fn,
        (0.0, horizon),
        initial,
        method=method,
        events=events,
        dense_output=True,
        max_step=max_step,
        rtol=rtol,
        atol=atol_vec,
    )
    if not sol.success:
        # Automatic stiff fallback (Radau) for extreme stiff contact cases (e.g. kn=1e7)
        sol = solve_ivp(
            rhs_fn,
            (0.0, horizon),
            initial,
            method="Radau",
            events=events,
            dense_output=True,
            max_step=max_step,
            rtol=rtol,
            atol=atol_vec,
        )
        if not sol.success:
            raise RuntimeError(sol.message)

    event_times = {
        name: float(times[0]) if times.size else None for name, times in zip(names, sol.t_events)
    }
    end = "time_limit"
    for name in names:
        if name == "first_velocity_zero" and not stop_at_velocity_zero:
            continue
        if event_times[name] is not None:
            end = name
            break
    return sol, end, event_times


def multi_point_spatial_profiles(
    t: np.ndarray, obs: dict[str, np.ndarray], lead_idx: int = 0, nbins: int = 200
) -> tuple[np.ndarray, np.ndarray, np.ndarray, float, float]:
    """Bin M1 and M2 rates across active contact stations onto shared board coordinates."""
    dt = np.diff(t)
    m1_tot = float(np.trapezoid(obs["m1_rate_tot"], t))
    m2_tot = float(np.trapezoid(obs["m2_rate_tot"], t))

    bx = obs["board_x"]
    origin = float(bx[lead_idx, 0])
    m1_all = obs["m1_rates"]
    m2_all = obs["m2_rates"]
    interval_active = (
        (m1_all[:, :-1] != 0.0) | (m1_all[:, 1:] != 0.0)
        | (m2_all[:, :-1] != 0.0) | (m2_all[:, 1:] != 0.0)
    )
    if np.any(interval_active):
        x_pts = np.r_[bx[:, :-1][interval_active], bx[:, 1:][interval_active]]
        x_lo = float(x_pts.min())
        x_hi = float(x_pts.max())
    else:
        x_lo = float(bx[lead_idx].min())
        x_hi = float(bx[lead_idx].max())
    if x_hi <= x_lo:
        x_hi = x_lo + 1e-9
    edges = np.linspace(x_lo, x_hi, nbins + 1)
    widths = np.diff(edges)
    centres = 0.5 * (edges[:-1] + edges[1:]) - origin

    m1_dens = np.zeros(nbins, dtype=float)
    m2_dens = np.zeros(nbins, dtype=float)
    for k in range(bx.shape[0]):
        xk = bx[k]
        m1_k = m1_all[k]
        m2_k = m2_all[k]
        if np.all(m1_k == 0.0) and np.all(m2_k == 0.0):
            continue
        w1 = 0.5 * (m1_k[:-1] + m1_k[1:]) * dt
        w2 = 0.5 * (m2_k[:-1] + m2_k[1:]) * dt
        if np.all(np.diff(xk) > 0) and xk[0] <= edges[0] and xk[-1] >= edges[-1]:
            m1_dens += np.diff(np.interp(edges, xk, np.r_[0.0, w1.cumsum()])) / widths
            m2_dens += np.diff(np.interp(edges, xk, np.r_[0.0, w2.cumsum()])) / widths
        else:
            xmid = np.clip(0.5 * (xk[:-1] + xk[1:]), edges[0], edges[-1])
            m1_dens += np.histogram(xmid, edges, weights=w1)[0] / widths
            m2_dens += np.histogram(xmid, edges, weights=w2)[0] / widths

    return centres, m1_dens, m2_dens, m1_tot, m2_tot
