# P2 冻结参数留出预测与可辨识性分析管线（合成数据端到端预演）· 2026-12-15

> [!IMPORTANT]
> **数据性质声明**：本目录全部结果由 [code/p2_holdout_pipeline.py](../../code/p2_holdout_pipeline.py) 使用含噪合成数据进行端到端预演与算法验收，**未包含 2026-11-13 之后的新物理实验室测量**。待实测 CSV 到位后，可直接执行 `--real-data-dir <dir>` 注入真实数据运行同一套冻结逻辑。

---

## 一、三场景含噪预演总览（验证分辨能力与诚实边界）

| 预演场景 | 真实 $(\mu_k, v_s, \text{沉积律})$ | 拟合 $\hat\mu_k$ / $\hat v_s$ (95% CI) | $\mathcal R_{5/50}^{\rm obs}$ vs $\mathcal R_{5/50}^{\rm M2}$ | 管线自动判定 | 留出稳态力 / 光强 MAPE |
|---|---|---|---|---|---|
| **M2 真值** | `0.51, 18.0 mm/s, M2` | `0.504` / `18.97 mm/s` | `1.343` vs `1.3425` | **`support_M2`** | `0.73%` / `2.41%` |
| **M1 真值** | `0.51, 18.0 mm/s, M1` | `0.509` / `17.88 mm/s` | `0.9867` vs `1.3203` | **`support_M1`** | `0.57%` / `2.87%` |
| **平坦 Stribeck 对照** | `0.51, 1.2 mm/s, M2` | `0.51069` / `0.84 mm/s` | `1.0225` vs `0.9862` | **`indistinguishable`** | `0.88%` / `1.98%` |

---

## 二、阶段 D 可辨识性审计与冻结参数整笔留出预测

1. **阶段 D 观测雅可比 SVD 审计（`M2_truth`）**：
   - 无量纲奇异值：`[2.20864, 1.22157, 0.97536, 0.2177, 0.0, 0.0]`（最小奇异值 $\sigma_6=0$ 严格暴露结构零空间）。
   - **独立可辨识**：`mu_k, v_s`（由 `hermite` 一致本构稳态力曲线约束）；
   - **仅乘积可辨识**：`beta * G_cam`（未标定绝对灰卡/粉尘质量前不可拆开）；
   - **线宽退化耦合**：`slip_len` 与 `sigma_opt` 在单痕宽度中强相关，必须通过独立光学 PSF 标定或 $s^2$ 起笔段拆解。

2. **冻结参数整笔虚线留出预测（Route B 圆锥粉笔 + 全套 PA12/SS 滑架 + `S02`）**：
   - **`holdout_dash_0p14_m10`**：实测周期 `12.732 ms` vs 预测 `12.746 ms`（误差 `0.11%`），零 $UT$ 先验盲测点距 `1.8 mm` vs 预测 `1.825 mm`（误差 `1.39%`，剖面 NRMSE `0.335`）；
   - **`holdout_dash_0p16_m5`**：实测周期 `11.329 ms` vs 预测 `11.814 ms`（误差 `4.28%`），盲测点距 `1.825 mm` vs 预测 `1.913 mm`（误差 `4.79%`，剖面 NRMSE `0.354`）；
   - **`holdout_highload_control_2p0N`**（高预载稳滑边界对照）：`status_note = non_oscillating_control_recorded`（如实记录非振荡对照，不丢弃异常工况）。

---

## 三、图表与真实数据切换命令

- [图1 M1/M2 三场景判别与阶段 D 奇异值谱](fig1_p2_m1_m2_and_identifiability.png)
- [图2 冻结参数虚线留出剖面预测对比](fig2_p2_holdout_dash_prediction.png)

```powershell
# 运行合成端到端预演
python -X utf8 -B code/p2_holdout_pipeline.py

# 注入实测数据目录（需含 calibration.csv 与 holdout.csv，字段同 E2E6 记录表模板）
python -X utf8 -B code/p2_holdout_pipeline.py --real-data-dir experiments/<E2E6_实测目录>
```
