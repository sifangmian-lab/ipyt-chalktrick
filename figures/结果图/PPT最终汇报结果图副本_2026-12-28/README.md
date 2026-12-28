# 最终汇报 PPT 结果图副本（2026-12-28）

本目录为 20 页最终汇报初版 PPT 的**独立结果图副本**，按幻灯片页码顺序（`P03`–`P13`）从仓库各权威输出目录无损复制（`shutil.copy2`），与原文件及 PPT 工程 `images/` 目录逐字节 SHA-256 一致，便于直接浏览、调用与后续排版修改。

## 来源基线

- **分支与提交基线**：`develop @ 94af4a9`
- **对应 PPTX**：[粉笔虚线_最终汇报初版_PPTMaster_2026-12-28.pptx](../../../docs/研究记录/实验汇报/粉笔虚线_最终汇报初版_PPTMaster_2026-12-28.pptx)
- **对应设计规格**：[design_spec.md](../../../docs/研究记录/实验汇报/chalk_trick_final_v1_ppt169_20261228/design_spec.md)

## 16 张结果图对照表

| 序号 | PPT 页码 | 本目录副本 | 图题说明 | 像素尺寸 | 原仓库权威路径 | PPT 工程内原资产名 |
|---:|:---:|---|---|---:|---|---|
| 01 | P03 | [01_P03_手绘配对录音与亮度分布_exp_audio_marks.png](01_P03_手绘配对录音与亮度分布_exp_audio_marks.png) | 手绘配对录音与亮度分布 | `2560×1280` | [comparison.png](../../../experiments/E5E6_20261029_audio_marks/comparison.png) | `exp_audio_marks.png` |
| 02 | P03 | [02_P03_E6三笔画跨曝光剖面_exp_e6_profiles.png](02_P03_E6三笔画跨曝光剖面_exp_e6_profiles.png) | E6 三笔画跨曝光剖面 | `1920×1280` | [stroke_profiles.png](../../../experiments/E6_20261113_profiles/stroke_profiles.png) | `exp_e6_profiles.png` |
| 03 | P04 | [03_P04_粉笔受力分析与偏心夹持_fig_v3_force.png](03_P04_粉笔受力分析与偏心夹持_fig_v3_force.png) | 粉笔受力分析与偏心夹持 | `2592×1458` | [v3_粉笔受力分析_2026-12-01.png](../v3_粉笔受力分析_2026-12-01.png) | `fig_v3_force.png` |
| 04 | P05 | [04_P05_v4四项接口功率能量收支_fig_p0_energy.png](04_P05_v4四项接口功率能量收支_fig_p0_energy.png) | v4 四项接口功率能量收支 | `2376×936` | [fig2_v4_energy_dissipation_budget.png](../../../simulations/V4_P0_能量收支与接触摩擦审计_2026-12-15/fig2_v4_energy_dissipation_budget.png) | `fig_p0_energy.png` |
| 05 | P06 | [05_P06_M1与M2合成虚线简并对照_fig_p0_m1m2.png](05_P06_M1与M2合成虚线简并对照_fig_p0_m1m2.png) | M1 vs M2 合成虚线简并对照 | `2340×900` | [fig3_m1_vs_m2_and_constitutive_dashes.png](../../../simulations/V4_P0_能量收支与接触摩擦审计_2026-12-15/fig3_m1_vs_m2_and_constitutive_dashes.png) | `fig_p0_m1m2.png` |
| 06 | P08 | [06_P08_保接触二维起振吸引域_fig_p0_basin.png](06_P08_保接触二维起振吸引域_fig_p0_basin.png) | 保接触二维起振吸引域 | `2376×1692` | [fig1_basin_of_attraction.png](../../../simulations/V4_P0_起振吸引域与分岔审计_2026-12-15/fig1_basin_of_attraction.png) | `fig_p0_basin.png` |
| 07 | P08 | [07_P08_升降速滞回双稳共存带_fig_p0_hysteresis.png](07_P08_升降速滞回双稳共存带_fig_p0_hysteresis.png) | 升降速滞回双稳共存带 | `2376×900` | [fig2_hysteresis_continuation.png](../../../simulations/V4_P0_起振吸引域与分岔审计_2026-12-15/fig2_hysteresis_continuation.png) | `fig_p0_hysteresis.png` |
| 08 | P09 | [08_P09_rational接触平滑摩擦倒挂_fig_p0_friction.png](08_P09_rational接触平滑摩擦倒挂_fig_p0_friction.png) | rational 接触平滑摩擦倒挂 | `2304×936` | [fig1_effective_friction_constitutive.png](../../../simulations/V4_P0_能量收支与接触摩擦审计_2026-12-15/fig1_effective_friction_constitutive.png) | `fig_p0_friction.png` |
| 09 | P09 | [09_P09_S0单痕基准v4与v3对照_fig_v4_s0.png](09_P09_S0单痕基准v4与v3对照_fig_v4_s0.png) | S0 单痕基准 v4 vs v3 | `2070×1368` | [fig01_s0_benchmark_v4_vs_v3.png](../../../simulations/V4_全量重算v3对照_2026-12-05/figures/fig01_s0_benchmark_v4_vs_v3.png) | `fig_v4_s0.png` |
| 10 | P10 | [10_P10_0.75g随动质量红线阈值_fig_p1_mass.png](10_P10_0.75g随动质量红线阈值_fig_p1_mass.png) | 0.75 g 随动质量红线阈值 | `2480×736` | [fig1_stage_mass_impact_and_thresholds.png](../../../simulations/V4_P1_机构质量几何与联合工作窗_2026-12-15/fig1_stage_mass_impact_and_thresholds.png) | `fig_p1_mass.png` |
| 11 | P10 | [11_P10_路线B三维联合工作窗_fig_p1_window.png](11_P10_路线B三维联合工作窗_fig_p1_window.png) | 路线 B 三维联合工作窗 | `2016×768` | [fig3_joint_3d_operating_window.png](../../../simulations/V4_P1_机构质量几何与联合工作窗_2026-12-15/fig3_joint_3d_operating_window.png) | `fig_p1_window.png` |
| 12 | P11 | [12_P11_v4r4工艺分色总览渲染_cad_v4r4_overview.png](12_P11_v4r4工艺分色总览渲染_cad_v4r4_overview.png) | v4r4 工艺分色总览渲染 | `3200×1520` | [01_v4r4_process_color_overview.png](../../../assets/实验装置/chalk-apparatus-v4r4/views/01_v4r4_process_color_overview.png) | `cad_v4r4_overview.png` |
| 13 | P11 | [13_P11_PlanB实作工作流与三直发包_cad_plan_b.png](13_P11_PlanB实作工作流与三直发包_cad_plan_b.png) | Plan B 实作工作流与三直发包 | `3100×1680` | [views_plan_b_02_workflow_and_packages.png](../../../assets/实验装置/chalk-apparatus-v4r4/plan_b/views_plan_b_02_workflow_and_packages.png) | `cad_plan_b.png` |
| 14 | P12 | [14_P12_传感器共振与采样率漏脉审计_fig_p1_daq.png](14_P12_传感器共振与采样率漏脉审计_fig_p1_daq.png) | 传感器共振与采样率漏脉审计 | `1952×768` | [fig1_sensor_resonance_and_sampling.png](../../../simulations/V4_P1_采集链带宽与同步相位审计_2026-12-15/fig1_sensor_resonance_and_sampling.png) | `fig_p1_daq.png` |
| 15 | P13 | [15_P13_512组盲测漏峰与倍频率对比_exp_e6_peak_val.png](15_P13_512组盲测漏峰与倍频率对比_exp_e6_peak_val.png) | 512 组盲测漏峰与倍频率对比 | `2610×827` | [fig1_synthetic_error_fn_fp.png](../../../experiments/E6_20261215_peak_validation/fig1_synthetic_error_fn_fp.png) | `exp_e6_peak_val.png` |
| 16 | P13 | [16_P13_P2合成考卷判别与SVD预演_exp_p2_rehearsal.png](16_P13_P2合成考卷判别与SVD预演_exp_p2_rehearsal.png) | P2 合成考卷判别与 SVD 预演 | `1984×736` | [fig1_p2_m1_m2_and_identifiability.png](../../../experiments/P2_20261215_holdout_pipeline_rehearsal/fig1_p2_m1_m2_and_identifiability.png) | `exp_p2_rehearsal.png` |

## 说明与未收录项

- **透明 LaTeX 公式 PNG（未混入本副本）**：PPT 使用的 6 幅透明背景显示方程 PNG（`formula_001.png`–`formula_006.png`）仍保留在 [chalk_trick_final_v1_ppt169_20261228/images/](../../../docs/研究记录/实验汇报/chalk_trick_final_v1_ppt169_20261228/images/)，本文件夹仅收录科研与工程结果图以保持目录纯净。
- **待补实验与计算槽位**：当前 `P14`–`P17` 对应的待补实验（`E-01`–`E-08`）与待补计算（`S-01`–`S-06`）尚未出图，后续完成后请另建带日期目录归档或通过新增提交记录。
- **只读副本说明**：本目录为结果图副本，不替代各原始仿真/实验目录中的权威文件；修改副本不会影响原始归档或已导出 PPTX。
