# E6 盲测检峰验证与门槛敏感性审计 · 2026-12-15

本目录针对[阶段性研究报告严谨性评审与改进建议（第 11 项）](../../docs/研究记录/阶段性研究报告严谨性评审与改进建议_2026-12-14.md#11-排除相邻峰被算法合并的风险)完成 **P0-4** 专项整改：建立**完全不依赖力学预期周期 $U T$** 的空间盲测检峰模块 [code/peak_detection.py](../../code/peak_detection.py)，完成 512 组已知点距合成剖面盲测验证、只读复核 2026-11-13 真实 E6 三条笔画与两组 v4 归档合成剖面，并升级 [code/analyze_e6_pretest.py](../../code/analyze_e6_pretest.py) 与 [code/tools/analyze_v4_apparatus.py](../../code/tools/analyze_v4_apparatus.py) 的检峰接口（全程不覆写任何历史归档目录）。

## 一、核心方法与盲测规则

[code/peak_detection.py](../../code/peak_detection.py) 提供四个纯空间域函数：

1. `estimate_pitch_acf(x_mm, y)`：线性去趋势后计算归一化空间自相关（ACF），搜索首个主峰并作三点抛物线亚网格精修，给出盲测主波长 $\lambda_{\mathrm{ACF}}$（避免在双峰裂峰处误触亚周期副峰）。
2. `estimate_pitch_fft(x_mm, y)`：Hann 窗加权、零填充 FFT 功率谱主频识别，返回 $\lambda_{\mathrm{FFT}}$。
3. `detect_peaks_physical(x_mm, y, min_distance_mm, prominence_frac=0.15)`：基于物理尺度（mm）与实时标尺换算采样格距的寻峰器。
4. `blind_pitch_analysis(x_mm, y)`：先求 ACF 与 FFT 共识波长 $\lambda_{\mathrm{blind}}$，自适应设置物理最小峰距 `max(0.25, 0.50 * lambda_blind)` mm，输出峰值中位数与 IQR，在 `0.25–0.80 × lambda_blind` 五档尺度上检查门槛敏感性，并依据 $\hat{\lambda}_{\mathrm{peaks}} / \lambda_{\mathrm{ACF}} \notin [0.70, 1.45]$ 自动标记倍频风险（`period_doubling_flag`）。

## 二、已知点距合成基准测试（512 组盲测）

测试覆盖 8 档真实点距（`0.62, 1.00, 1.50, 1.82, 1.92, 2.37, 3.50, 4.70 mm`）、2 档像素尺度（`14.479 px/mm` 与 `30.0 px/mm`）与 8 类光学退化场景（`clean`、`blur_mild`、`blur_heavy`、`noise_medium`、`noise_heavy`、`exposure_shift`、`missing_15pct`、`double_peak`）：

| 检峰器 | 总试次数 | 平均漏峰率 (FN) | 平均误检率 (FP) | 点距平均相对误差 | 倍频次数 ($\hat{\lambda}/\lambda_{\mathrm{true}} > 1.75$) | `<2.42 mm @ 14.48 px/mm` 倍频率 |
|---|---:|---:|---:|---:|---:|---:|
| 旧固定 `35 px` 门槛 (`2.417 mm @ 14.48 px/mm`) | 512 | **29.90%** | 6.63% | **83.50%** | **238 / 512** | **90.63%** |
| 盲测共识（`blind_consensus`，零 $UT$ 先验） | 512 | **0.65%** | **5.67%** | **6.04%** | **4 / 512** | **0.52%** |

> 在当前装置预测点距区间（`< 2.42 mm`）及原 `14.479 px/mm` 尺度下，旧 `35 px` 门槛导致 **90.63%** 的试次发生点距倍频（平均误差 `174.0%`）；盲测共识将漏峰率由 `29.90%` 降至 `0.65%`，倍频率降至 `0.52%`。

## 三、2026-11-13 真实 E6 三条笔画与 v4 合成剖面只读复核

### 1. 真实 E6 三条笔画（`experiments/E6_20261113_profiles/stroke_profiles.csv`，normal 档）

| 笔画 | 原 `35 px + prom=300` | 盲测共识（`15%` 显著度） | ACF 波长 (mm) | FFT 波长 (mm) | `0.50–3.00 mm` 门槛扫描（`15%` 显著度） | 倍频告警 |
|---|---:|---:|---:|---:|---:|---|
| 笔画 1 | 21 峰 / `4.56 mm` | 21 峰 / `4.56 mm` | `4.49` | `4.64` | 全程稳定在 21 峰 / `4.56 mm` | `False` |
| 笔画 2 | 20 峰 / `4.63 mm` | 19 峰 / `4.90 mm` | `5.04` | `4.96` | 全程稳定在 19 峰 / `4.90 mm` | `False` |
| 笔画 3 | 18 峰 / `5.32 mm` | 17 峰 / `5.35 mm` | `5.45` | `5.39` | 全程稳定在 17 峰 / `5.35 mm` | `False` |

**复核结论**：真实手绘 E6 三条笔画在将最小峰距降至 `0.50 mm` 后仍与 ACF/FFT 波长吻合，`period_doubling_flag = False`，说明历史实测记录的 `4.56–5.32 mm` 峰距并非被 `35 px` 门槛人为翻倍所致；但该 `35 px`（`2.417 mm`）门槛绝对不能直接迁移至预测点距 `< 2.42 mm` 的机械装置实验。

### 2. v4 归档合成剖面无 $UT$ 先验盲测对照

| 归档合成剖面 | 盲测共识（零 $UT$ 先验） | 旧 `35 px @ 14.479 px/mm` | 结论 |
|---|---|---|---|
| [探索主工况](../../simulations/V4_COMSOL_stable_dashes_2026-12-03/stable_profile.csv) | **28 峰 / `1.920 mm`**（ACF `1.917`, FFT `1.916`） | 12 峰 / `3.840 mm`（`period_doubling=True`） | 盲测精确恢复真值 |
| [改进装置名义](../../simulations/V4_全量重算v3对照_2026-12-05/full_batch/s9_480ms_optical_nominal.csv) | **24 峰 / `2.370 mm`**（ACF `2.368`, FFT `2.366`） | 11 峰 / `4.740 mm`（`period_doubling=True`） | 盲测精确恢复真值 |

## 四、文件清单与复现命令

| 文件 | 说明 |
|---|---|
| [synthetic_benchmark.csv](synthetic_benchmark.csv) | 1,024 条合成盲测记录（512 组 `legacy_35px` vs `blind_consensus`） |
| [threshold_sensitivity.csv](threshold_sensitivity.csv) | 最小物理峰距（0.30–2.417 mm）× 显著度（5%–30%）敏感性矩阵 |
| [real_e6_reaudit.csv](real_e6_reaudit.csv) | 2026-11-13 E6 三条笔画只读盲测与全门槛扫描结果 |
| [v4_synthetic_blind_check.csv](v4_synthetic_blind_check.csv) | 两组 v4 归档合成剖面盲测恢复对照 |
| [summary.json](summary.json) | 汇总指标 JSON |
| [误差与漏检误检对比图](fig1_synthetic_error_fn_fp.png) | 8 档点距下的平均相对误差、漏峰率与误检率对比 |
| [门槛敏感性热图](fig2_threshold_sensitivity_heatmap.png) | `1.92 mm` 与 `2.37 mm` 合成剖面的测量倍比热图 |
| [真实E6与v4盲测复核图](fig3_real_e6_and_v4_blind_audit.png) | E6 三笔画门槛稳定性与 v4 合成剖面无先验恢复对比 |

复现命令（仓库根目录）：
```powershell
python -X utf8 -B code/validate_e6_peak_detection.py
```
