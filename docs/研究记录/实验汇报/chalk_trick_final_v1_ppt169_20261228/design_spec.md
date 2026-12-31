# chalk_trick_final_v1 - Design Spec

> Human-readable design narrative — rationale, audience, style, color choices, content outline. Read once by downstream roles for context.
>
> Machine-readable execution contract: `spec_lock.md` (color / typography / icon / image short form). Executor re-reads `spec_lock.md` before every SVG page to resist context-compression drift. Keep both in sync; on divergence, `spec_lock.md` wins.

## I. Project Information

| Item | Value |
| ---- | ----- |
| **Project Name** | chalk_trick_final_v1 |
| **Canvas Format** | PPT 16:9 (1280×720) |
| **Page Count** | 26（v1.7 按 2 条批注维持 26 页：P02 按 1895–2024 时间与逻辑顺序重排文献脉络并补齐时间轴与 Z 形流向箭头，P03 放大全页卡片与核心空白字号；v1.6 由 22 页扩至 26 页） |
| **Design Style** | `custom`（严谨学术，并生动展示研究过程） + `brutalist`（粗野主义报刊网格、硬直角、重分割线） |
| **Target Audience** | IYPT/CUPT 评委专家、物理竞赛指导教师与课题组评审（学术答辩，严格区分已验证结果与待补实验留空） |
| **Use Case** | 最终汇报初版 PPTX（12 分钟标准答辩；第 5–7 部分未完成物理实验与待补数值计算严格留空并标注验收门槛） |
| **Created Date** | 2026-12-28（v1.1 修订：2026-12-29） |
| **Source Structure** | 用户自主编写大纲 [粉笔虚线_最终汇报报告大纲_2026-12-28.md](../粉笔虚线_最终汇报报告大纲_2026-12-28.md)（已复制至 `sources/`），完整保留 8 章逻辑顺序与四条严谨性口径 |

---

## II. Canvas Specification

| Property | Value |
| -------- | ----- |
| **Format** | PPT 16:9 |
| **Dimensions** | 1280×720 |
| **viewBox** | `0 0 1280 720` |
| **Margins** | Left/Right `36px`, Top masthead `0–46px`, Bottom footer `690–720px` |
| **Content Area** | `x=36..1244`（宽 `1208px`），`y=54..682`（高 `628px`）；封面 `P01` 独占全画布海报式报刊网格 |

---

## III. Visual Theme

### Theme Style

- **Mode**: `custom` — 严谨学术，并生动展示研究过程：严格沿用用户大纲的 8 章顺序与四条严谨性底线，以科研侦探式推进串联问题提出→初测陷阱→四代模型迭代→P0/P1/P2 严谨审计与 `0.75 g` 红线反转→低成本硬件排雷→诚实留空待补实验与计算，每页采用断言式结论标题 + 量化证据，绝不编造未完成实验数据。
- **Visual style**: `brutalist` — 报刊式高密度编辑网格，全部容器 `rx="0"` 锐利硬直角，采用 `2px–3px` `#16325C` 报头粗线与分栏线表达层级，严格扁平（零阴影、零渐变），以稀缺朱红 `#C0392B` 印章与框线标注最关键反转/红线/待补警示，数据标签与参数编号统一使用等宽字体 `Consolas`。
- **Theme**: Light theme（白底 `#FFFFFF` + 浅蓝灰报刊栏块 `#EEF3FA` / `#E2E9F3`）
- **Tone**: 严谨、硬核、坦诚、有叙事张力（学术答辩 + 科研实录质感）

### Color Scheme

> v1.3 按用户批注彻底去除深黑（`#1F2933`）与高饱和深蓝（`#146E9E`）色块，改为清爽浅钢蓝学术风（主色 `#2E6B8A`、正文深石板灰 `#3D4B57`、浅底 `#EEF4F7 / #E4EDF2`、保持陶土橙 `#C05227` 与灰青绿 `#2A8278` 语义点缀），并移除 `P01` 封面装饰短条、`λ` 标号及顶底厚横条。

| Role | HEX | Purpose |
| ---- | --- | ------- |
| **Background (`bg`)** | `#FFFFFF` | 主画布底色、数据图与公式衬底 |
| **Secondary bg (`secondary_bg`)** | `#EEF4F7` | 浅钢蓝雾底：无框信息栏、表格斑马纹 |
| **Block shade (`block_shade`)** | `#E4EDF2` | 轻量卡片表头底、对照底块 |
| **Primary (`primary`)** | `#2E6B8A` | 清爽浅钢蓝：标题、装饰条、徽章、线框与结构分割 |
| **Accent (`accent`)** | `#C05227` | 陶土橙红：红线、硬件陷阱、SVD 零空间、`[待补实验]` 标识 |
| **Secondary accent (`secondary_accent`)** | `#2E6B8A` | 清爽浅钢蓝（与主色统一，减少色彩割裂） |
| **Body text (`text`)** | `#3D4B57` | 深石板灰：正文主文字（零纯黑） |
| **Secondary text (`text_secondary`)** | `#5C6F7E` | 图注、表注、次级说明（对齐图表 `C_SLATE`） |
| **Muted text (`text_muted`)** | `#7A8B99` | 页脚、编号、来源出处、占位提示（对齐图表 `C_GRAY_MID`） |
| **Border/divider (`border`)** | `#CFD8DF` | 中性极细边框（对齐图表 `C_LEG_EDGE`） |
| **Grid hairline (`grid`)** | `#DDE4EA` | 表格内部细网格线、极浅图像框线（对齐图表 `C_GRID`） |
| **Success (`success`)** | `#2A8278` | 灰青绿：`[已完成]` 印章、回归 `[PASS]` 状态（对齐图表 `C_TEAL`） |
| **Warning bg (`warning_bg`)** | `#F9EFEA` | 浅陶土底衬（警示与红线块，极低面积使用） |
| **Pending bg (`pending_bg`)** | `#F7F9FA` | `[待补实验]` / `[待补计算]` 虚线占位槽位底色 |

---

## IV. Typography System

### Font Plan

**Typography direction**: 无衬线投影清晰组合（同族字重强对比） + 等宽技术数据（brutalist 报纸数据感；全栈均为 Windows/PPT 预装安全字体，无需嵌入或安装）

| Role | Chinese | English | Fallback tail |
| ---- | ------- | ------- | ------------- |
| **Title** | `"Microsoft YaHei"` | `Arial` | `sans-serif` |
| **Body** | `"Microsoft YaHei", "PingFang SC"` | `Arial` | `sans-serif` |
| **Emphasis** | `"Microsoft YaHei"` | `Arial` | `sans-serif` |
| **Code** | — | `Consolas, "Courier New"` | `monospace` |

**Per-role font stacks**:

- Title / Body / Emphasis (`font_family`): `Arial, "Microsoft YaHei", "PingFang SC", sans-serif`
- Code / Parameters / IDs (`code_family`): `Consolas, "Courier New", monospace`

### Font Size Hierarchy

**Baseline**: Body font size = `18px`（高密度学术答辩基准；全稿字号严格落在 `0.5×–5×` 即 `9px–90px` 包络内）

| Purpose | Ratio to body | px | Weight |
| ------- | ------------- | -- | ------ |
| Hero number (`0.75 g`, `51`, etc.) | 4.0× | `72px` | Bold |
| Cover title | 3.1× | `56px` | Bold |
| Page title (assertion headline) | 1.56× | `28px` | Bold |
| Subtitle / panel header | 1.22× | `22px` | Bold |
| **Body content** | **1.0×** | **`18px`** | Regular / Bold |
| Table / compact caption / annotation | 0.78× | `14px` | Regular |
| Footer / stamp / page number | 0.61× | `11px` | Regular / Bold |

### Formula Rendering Policy

- **Policy**: `mixed`（用户确认）。复杂显示方程（四项接口功率恒等式、刷毛储能与变载耦合、M1/M2 沉积率对比、式 7 力矩锁定律、`λ=U·T` 与 `R_5/50` 判别比、SVD 零空间）由 `latex_render.py` 渲染为高清透明 PNG 资产放入 `images/`；正文中的简单物理量采用规范 Unicode 下标/上标（如 `kₓ`、`N₀`、`θ₀`、`10⁻⁸`），规避裸 ASCII `_`/`^` 和审计禁用符号。

---

## V. Layout Principles

### Page Structure (Content Slides P02–P20)

- **Top Masthead (`y=0..46`)**: 顶部 `3px #16325C` 横线；左侧为章节编号块（反白深蓝块 + 等宽章节码）与章节中文名；右侧为状态印章（`[已完成]` / `[探索初测]` / `[待补实验]` / `[待补计算]`）及方框页码 `NN / 20`；底部 `2px #16325C` 实线收口。
- **Title Strip (`y=54..102`)**: 左对齐断言式核心标题（`26–28px` 粗体），下方配 `1px #CBD5E1` 或 `1.5px #16325C` 细线与简短单行副标题/证据锚点。
- **Content Area (`x=36..1244, y=108..680`)**: 采用非对称报刊多栏网格（如 `420/768`、`730/458`、`380/808`、`2×2` 不等宽矩阵等），故意打破每页一致的对称卡片模板。
- **Footer (`y=690..720`)**: 顶部 `1px #16325C` 细线；左侧 `粉笔虚线（Chalk Trick）最终汇报初版 · develop @ 96d2d3e`，右侧为本页源码/仿真出处或严谨性提示。

### Spacing Specification

**Universal**:
- Safe margin from canvas edge: `36px`（左/右）
- Content block gutter: `16–20px`
- Icon-text gap: `8–12px`

**Brutalist Ruled Containers (NO rounded cards)**:
- Corner radius: `rx="0"`（全稿硬直角）
- Border weight: 主框架 `1.5px–2px #16325C`；次级分割 `1px #CBD5E1`；警示/重点 `2px #C0392B`
- Internal cell padding: `12–18px`
- Pending slot style: `fill="#F8FAFC" stroke="#C0392B" stroke-width="1.5" stroke-dasharray="6,4"` + 居中 monospace `[待填：...]` 验收门槛提示
- Elevation: 严格扁平，零阴影、零渐变

---

## VI. Icon Usage Specification

### Source

- **Built-in icon library**: `tabler-outline`（线性描边，`stroke-width="2"` 全稿统一；绝不混用其他图标库）
- **Usage method**: `<use data-icon="tabler-outline/<name>" x="..." y="..." width="..." height="..." fill="#HEX" stroke-width="2"/>`

### Approved Icon Inventory

| Concept | Icon Path | Used On |
| ------- | --------- | ------- |
| 命题/目标 | `tabler-outline/target` | P02, P20 |
| 启发/关键发现 | `tabler-outline/bulb` | P06, P10 |
| 实验/待测 | `tabler-outline/flask` | P14, P15, P17 |
| 审计/显微观察 | `tabler-outline/microscope` | P03, P08 |
| 数学/理论 | `tabler-outline/math-function` | P04, P05 |
| 动力学/波形 | `tabler-outline/activity` | P05, P09 |
| 数据/柱状图 | `tabler-outline/chart-bar` | P09 |
| 曲线/趋势 | `tabler-outline/chart-line` | P08, P16 |
| 警示/陷阱/红线 | `tabler-outline/alert-triangle` | P03, P10, P12, P18 |
| 已完成/通过 | `tabler-outline/circle-check` | P07, P18, P20 |
| 节奏/时序 | `tabler-outline/clock` | P01, P20 |
| 装置/加工 | `tabler-outline/tool` | P11 |
| 工程参数 | `tabler-outline/settings` | P11 |
| 采集/MCU | `tabler-outline/cpu` | P12 |
| 高速相机 | `tabler-outline/camera` | P12, P15 |
| 声学脉冲 | `tabler-outline/volume` | P03, P15 |
| 谐波/频率 | `tabler-outline/wave-sine` | P12 |
| 盲测检索 | `tabler-outline/search` | P13 |
| 回归保护 | `tabler-outline/shield-check` | P07 |
| 冻结/锁止 | `tabler-outline/lock` | P13, P16 |
| 模型层叠 | `tabler-outline/layers-intersect` | P04 |
| 分岔/分支 | `tabler-outline/git-branch` | P08 |
| 方向/路线 | `tabler-outline/compass` | P10 |
| 尺标/尺寸 | `tabler-outline/ruler-measure` | P03, P14 |
| 力学平衡 | `tabler-outline/scale` | P06, P18 |
| 答辩问答 | `tabler-outline/help-circle` | P19 |
| 验收清单 | `tabler-outline/checklist` | P20 |
| 脉冲/高速 | `tabler-outline/bolt` | P12 |
| 可辨识性/盲视 | `tabler-outline/eye` | P06, P13 |
| 仪表/刚度 | `tabler-outline/gauge` | P07, P14 |

---

## VII. Visualization Reference List

Catalog read: 71 templates

| Page | Template | Path | Summary-quote (verbatim from `charts_index.json`) | Usage |
| ---- | -------- | ---- | ------------------------------------------------- | ----- |
| P05 | pipeline_with_stages | `templates/charts/pipeline_with_stages.svg` | "Pick for 3-5 horizontal pipeline stages, each = title + 1-line description + output artifact, connected by arrows (data pipelines, ETL, build pipelines)." | 5 阶段全链路物理因果链（驱动→接触→沉积→成像→盲测反演），每阶段含明确输出物 |
| P11 | kpi_cards | `templates/charts/kpi_cards.svg` | "Pick for 4-8 standalone numeric metrics shown as overview cards (2x2 or 1x4) — exec summary opener, dashboard headline, quarterly recap, results-at-a-glance." | 跨求解器与自动化回归 4 项硬核校验指标（8.82×10⁻⁸ / 4.737 ms / ≤5.66×10⁻⁵ / 51 PASS） |
| P15 | horizontal_bar_chart | `templates/charts/horizontal_bar_chart.svg` | "Pick for ranking 5-12 items, especially with long labels." | S0 顺序差分消融拆解条形图（有限半径八点 73.5% / 归一化刷毛 16.7% / 弯曲模态 9.8%），含 `<!-- chart-plot-area: ... -->` |
| P20 | basic_table | `templates/charts/basic_table.svg` | "Pick for plain tabular text/number grid, 3-8 columns." | E3 标称 vs 实测待填表 + M1/M2 判别待填表 |
| P22 | basic_table | `templates/charts/basic_table.svg` | "Pick for plain tabular text/number grid, 3-8 columns." | 整笔留出预测误差与非振荡对照待填表 |
| P23 | basic_table | `templates/charts/basic_table.svg` | "Pick for plain tabular text/number grid, 3-8 columns." | 多材料/多表面普遍性验证待填矩阵 |
| P24 | basic_table | `templates/charts/basic_table.svg` | "Pick for plain tabular text/number grid, 3-8 columns." | 系统误差与不确定度来源汇总表 |
| P25 | labeled_card | `templates/charts/labeled_card.svg` | "Pick for 3-4 parallel aspects of one subject with per-aspect titles + short body (self-introduction, four-pillar overview, capability quadrant)." | Q1–Q8 答辩高频尖锐问题双栏四行快查矩阵 |
| P26 | project_schedule_table | `templates/charts/project_schedule_table.svg` | "Pick for table-style task tracker (task / owner / status / timeline)." | E-01~E-08 待补实验与 S-01~S-06 待补计算追踪总表 |

**Runners-up considered**:

- `process_flow` | rejected for P02: 各环节均有明确物理/观测输出产物（如 `N_i, s_i`、`I(ξ)`、`λ`），`pipeline_with_stages` 能显式呈现输出物槽位。
- `bar_chart` | rejected for P09: 消融项中文标签较长且顺序差分路径说明紧贴数值，`horizontal_bar_chart` 排版更紧凑清晰（注：此处虽仅 3 项，仍借用水平条形结构并标注顺序差分警告）。
- `gantt_chart` | rejected for P20: `E-01~E-08` 与 `S-01~S-06` 依赖前置采购与实测结果，尚无确定日历工期，`project_schedule_table` 更诚实。

---

## VIII. Image Resource List

> 所有 16 幅科研实图均为仓库已有验证资产（`Acquire Via: user, Status: Existing`），6 幅公式 PNG 由 `latex_render.py`（CodeCogs）透明背景渲染（`Acquire Via: formula, Status: Rendered`）。全部标记 `no-crop`，在 SVG 中严格按实测宽高比 `preserveAspectRatio="xMidYMid meet"` 放置。本方案无任何 AI 生成或网络抓取图像。

| Filename | Dimensions | Ratio | Purpose | Type | Layout pattern | Acquire Via | Status | Reference |
| -------- | ---------- | ----- | ------- | ---- | -------------- | ----------- | ------ | --------- |
| `exp_audio_marks.png` | 2560x1280 | 2.00 | P03 手绘配对录音与亮度分布 | Plot | #50 Tiled grid (2×2, 2×3, 3×3) with equal cells + #70 Image with thin colored matte frame | user | Existing | `experiments/E5E6_20261029_audio_marks/comparison.png` |
| `exp_e6_profiles.png` | 1920x1280 | 1.50 | P03 E6 三笔画跨曝光剖面 | Plot | #50 Tiled grid (2×2, 2×3, 3×3) with equal cells + #70 Image with thin colored matte frame | user | Existing | `experiments/E6_20261113_profiles/stroke_profiles.png` |
| `fig_v3_force.png` | 2592x1458 | 1.78 | P04 粉笔受力分析与偏心夹持 | Diagram | #3 Right-third image + left text body + #70 Image with thin colored matte frame | user | Existing | `figures/结果图/v3_粉笔受力分析_2026-12-01.png` |
| `fig_p0_energy.png` | 2376x936 | 2.54 | P05 v4 四项接口功率能量收支 | Plot | #6 Bottom-band image + top title + middle text + #70 Image with thin colored matte frame | user | Existing | `simulations/V4_P0_能量收支与接触摩擦审计_2026-12-15/fig2_v4_energy_dissipation_budget.png` |
| `fig_p0_m1m2.png` | 2340x900 | 2.60 | P06 M1 vs M2 合成虚线简并对照 | Plot | #6 Bottom-band image + top title + middle text + #70 Image with thin colored matte frame | user | Existing | `simulations/V4_P0_能量收支与接触摩擦审计_2026-12-15/fig3_m1_vs_m2_and_constitutive_dashes.png` |
| `fig_p0_basin.png` | 2376x1692 | 1.40 | P08 保接触二维起振吸引域 | Plot | #48 Side-by-side comparison (before/after, A/B, then/now) + #46 Background image + bordered "lens" rectangle highlighting a sub-region | user | Existing | `simulations/V4_P0_起振吸引域与分岔审计_2026-12-15/fig1_basin_of_attraction.png` |
| `fig_p0_hysteresis.png` | 2376x900 | 2.64 | P08 升降速滞回双稳共存带 | Plot | #48 Side-by-side comparison (before/after, A/B, then/now) + #46 Background image + bordered "lens" rectangle highlighting a sub-region | user | Existing | `simulations/V4_P0_起振吸引域与分岔审计_2026-12-15/fig2_hysteresis_continuation.png` |
| `fig_p0_friction.png` | 2304x936 | 2.46 | P09 rational 接触平滑摩擦倒挂 | Plot | #53 Vertical image stack + #70 Image with thin colored matte frame | user | Existing | `simulations/V4_P0_能量收支与接触摩擦审计_2026-12-15/fig1_effective_friction_constitutive.png` |
| `fig_v4_s0.png` | 2070x1368 | 1.51 | P09 S0 单痕基准 v4 vs v3 | Plot | #53 Vertical image stack + #70 Image with thin colored matte frame | user | Existing | `simulations/V4_全量重算v3对照_2026-12-05/figures/fig01_s0_benchmark_v4_vs_v3.png` |
| `fig_p1_mass.png` | 2480x736 | 3.37 | P10 0.75 g 随动质量红线阈值 | Plot | #6 Bottom-band image + top title + middle text + #70 Image with thin colored matte frame | user | Existing | `simulations/V4_P1_机构质量几何与联合工作窗_2026-12-15/fig1_stage_mass_impact_and_thresholds.png` |
| `fig_p1_window.png` | 2016x768 | 2.62 | P10 路线 B 三维联合工作窗 | Plot | #6 Bottom-band image + top title + middle text + #70 Image with thin colored matte frame | user | Existing | `simulations/V4_P1_机构质量几何与联合工作窗_2026-12-15/fig3_joint_3d_operating_window.png` |
| `cad_v4r4_overview.png` | 3200x1520 | 2.11 | P17 v4r4 工艺分色总览渲染 | Diagram | #41 Background image + measurement lines and module tags (engineering overlay) + #70 Image with thin colored matte frame | user | Existing | `assets/实验装置/chalk-apparatus-v4r4/views/01_v4r4_process_color_overview.png` |
| `cad_v4r4_planA_multiview.png` | 2880x1800 | 1.60 | P08 最新版装置（v4r4 + 方案 A 3DP S02/S04 + S06）四视角组合总览 | Diagram | #50 Tiled 2×2 multi-view CAD render + right specification cards | user | Generated-from-CAD | `code/tools/render_ppt_apparatus_multiview.py` |
| `cad_plan_b.png` | 3100x1680 | 1.85 | P11 Plan B 实作工作流与三直发包 | Diagram | #48 Side-by-side comparison (before/after, A/B, then/now) + #70 Image with thin colored matte frame | user | Existing | `assets/实验装置/chalk-apparatus-v4r4/plan_b/views_plan_b_02_workflow_and_packages.png` |
| `fig_p1_daq.png` | 1952x768 | 2.54 | P12 传感器共振与采样率漏脉审计 | Plot | #46 Background image + bordered "lens" rectangle highlighting a sub-region + #5 Top-band image + bottom multi-column text | user | Existing | `simulations/V4_P1_采集链带宽与同步相位审计_2026-12-15/fig1_sensor_resonance_and_sampling.png` |
| `exp_e6_peak_val.png` | 2610x827 | 3.16 | P13 512 组盲测漏峰与倍频率对比 | Plot | #53 Vertical image stack + #70 Image with thin colored matte frame | user | Existing | `experiments/E6_20261215_peak_validation/fig1_synthetic_error_fn_fp.png` |
| `exp_p2_rehearsal.png` | 1984x736 | 2.70 | P13 P2 合成考卷判别与 SVD 预演 | Plot | #53 Vertical image stack + #70 Image with thin colored matte frame | user | Existing | `experiments/P2_20261215_holdout_pipeline_rehearsal/fig1_p2_m1_m2_and_identifiability.png` |
| `formula_001.png` | 1292x82 | 15.76 | P05 四项接口功率恒等式 | Latex Formula | formula-block | formula | Rendered | `P_{fric} - \dot{E}_s = P_{irr,slip} + P_{act,leak} + P_{air,relax} + P_{load,coupling}` |
| `formula_002.png` | 1208x155 | 7.79 | P05 刷毛储能与变载耦合项 | Latex Formula | formula-block | formula | Rendered | `E_s = \sum_i \frac{1}{2} N_i \ell_b s_i^2, P_{load,coupling} = -\sum_i \frac{1}{2}\ell_b s_i^2 \dot{N}_i` |
| `formula_003.png` | 1104x69 | 16.00 | P06 M1 与 M2 瞬时沉积率对照 | Latex Formula | formula-block | formula | Rendered | `M1: \dot{m}_d = \kappa N|v| vs. M2: \dot{m}_d = \beta P_{irr}` |
| `formula_004.png` | 965x148 | 6.52 | P06 v3 式 7 力矩锁定律 | Latex Formula | formula-block | formula | Rendered | `I_0 = \beta N_0 \mu(U) = \beta (N_0 - \frac{b}{L}mg)\tan\theta_0` |
| `formula_005.png` | 922x146 | 6.32 | P15 周期映射与 5/50 判别比 | Latex Formula | formula-block | formula | Rendered | `\lambda = U \cdot T_{osc}, \mathcal{R}_{5/50} = I(5 mm/s)/I(50 mm/s)` |
| `formula_006.png` | 905x71 | 12.75 | P13 观测雅可比 SVD 零空间 | Latex Formula | formula-block | formula | Rendered | `SVD Nullspace: \beta \cdot G_{cam}, \ell_{slip} / \sigma_{opt}` |

---

## IX. Content Outline (26 Slides · v1.7 Revision, 12 min IYPT/CUPT Defense)

> v1.7 修订（2026-12-31）落实用户在 v1.6 浏览器审阅中保存的 2 条批注：
> - `P02` 研究背景与文献脉络：新增顶部 `1895–2024` 四阶段时间轴条、重排问题由来顺序（课堂演示 → 赛题定义），将 4 张文献卡严格按时间与逻辑演进（`1895–1966` → `1973–1999` → `2002–2016` → `2023–2024`）重排并配 Z 形流向箭头，页脚来源改为 `docs/文献综述（粉笔虚线现象文献综述）§1–8`（规避下划线触发公式审计）；
> - `P03` 已有研究张力与核心空白：三张力卡片统一拓宽拉高（`392×392`），标题 `16→18px`、子块标签 `11→13px`、正文与缺口 `13→16px`、底部能力条与标签同步放大，页脚来源改为 `docs/文献综述（粉笔虚线现象文献综述）§4–8`；
> - `P01` 日期与版本徽章更新为 `2026-12-31` / `V1.7`，`P04–P26` 页脚同步升至 `v1.7`。

> v1.6 修订（2026-12-29）落实用户在 v1.5 浏览器审阅中保存的 4 页共 11 条批注及 2 项确认：
> - 原 P02 拆分为 4 页：`P02` 研究背景与文献脉络、`P03` 已有研究张力与核心空白、`P04` 本研究思路与四项任务、`P05` 五层物理量因果链；
> - 原 P03 → `P06` 手绘复现现象预实验：改主标题、删副标题与底部 4 卡片、大幅放大双图，底部改为「侧向偏移/不规则 → 限制横向自由度并采用受控刚性滑台」设计逻辑块；
> - 原 P04 → `P07` v4 四自由度动力学模型（仅保留 v4 详述并改标题）+ 新建 `P08` 最新版实验装置多视角总览（`v4r4 Plan B + 方案 A 3DP PETG S02/S04 + SUS301 S06`，4 视角）；
> - 原 P05 → `P09` v4 动力学与四项能量闭合：删 `fig_p0_energy.png`、为 `EQ 1` 添加 6 项物理量标识、放大 `EQ 2`、补充「为何活性泄漏不如变载耦合重要」；
> - 原 P06–P22 顺延为 `P10–P26`，同步更新页码、P25 Q&A 跳转页码、P26 待补任务回填页码与封面 `V1.6` 议程。

### Cover
#### Slide 01 - 封面｜粉笔虚线（Chalk Trick）最终汇报修订版（v1.6）
- **Rhythm**: `anchor`
- **Title**: 粉笔虚线现象 / 探究满足此现象的物理参数
- **Content**: 版本徽章 `V1.6`；右栏 `12 MIN AGENDA · 26 SLIDES` 同步映射 P02–P26。

### Part 1: 题目背景、文献空白、研究思路与预实验（P02–P06）
- **P02** `研究背景与文献脉络`（`已完成`）：官方命题 + 4 大文献脉络（Rabinowicz / 动态摩擦 / Painlevé-sprag-slip / IPT 2023 & 类比）
- **P03** `已有研究张力与核心空白`（`已完成`）：3 组核心张力并排对照 + 底部核心研究空白块
- **P04** `本研究思路与四项任务`（`已完成`）：分环节解耦策略 + T1–T4 递进任务卡 + 4 步推进路线
- **P05** `五层物理量因果链`（`已完成`, `pipeline_with_stages`）：驱动 → 接触摩擦 → 沉积候选 → 足迹成像 → 零先验盲测与留出
- **P06** `手绘复现现象预实验`（`探索初测`）：无副标题、无底 4 卡、放大双图 + 侧偏/不规则 → 限制横向自由度与受控刚性滑台逻辑块

### Part 2: 理论建模、最新版装置与能量闭合（P07–P10）
- **P07** `v4 四自由度动力学模型`（`已完成`）：仅保留 v4 四模块详述 + 广义坐标速查 + 三类边界事件区分
- **P08** `最新版实验装置多视角总览`（`已完成`）：`cad_v4r4_planA_multiview.png` 4 视角组合 + 方案 A 3DP 参数/阻尼闭环卡片
- **P09** `v4 动力学与四项能量闭合`（`已完成`）：删旧图、EQ1 逐项标识、EQ2 放大、双本构功去向对照与「变载耦合 vs 活性泄漏」论证
- **P10** `M1 与 M2 沉积律与简并发现`（原 P06）

### Part 3–10（原 P07–P22 顺延为 P11–P26，内容沿用 v1.5，页码/引用已同步）

#### (Archived v1.1–v1.5 outline retained below for traceability)

### Part 1: 题目陈述、文献张力与探索性观测
#### Slide 02 - 题目命题与全链路因果框架
- **Rhythm**: `dense`
- **Status**: `[已完成]`
- **Visualization**: `pipeline_with_stages`
- **Title**: 四大命题指向同一核心：建立力学—沉积—成像—反演全链路
- **Core message**: 文献虽覆盖定性黏滑与 sprag-slip，但尚缺把多自由度动力学、动态摩擦耗散、有限足迹成像与同步留出预测打通的定量研究。
- **Content**: 四大递进任务（复现窗口 / 点序列机理 / 可辨识参数 / 普遍性与反演）；四条学术脉络（Rabinowicz 1956 · IPT 2023 · Dieterich/Ruina & LuGre · Leine 2002 / Champneys 2016）；5 阶段管道图（各带输出产物）。

#### Slide 03 - 早期探索性观测与测量陷阱暴露
- **Rhythm**: `dense`
- **Status**: `[探索初测]`
- **Title**: 早期初测引出数量级线索，更率先暴露四类致命测量陷阱
- **Core message**: 手绘初测绝不可替代受控同步实验，但其揭示的锥形几何、亮度饱和、宽度耦合与阈值漂移直接决定了后续仪器设计。
- **Content**: 左栏紧凑档案（E1 口述初测 `60.0 cm / 33.9–34.0 cm`，`μₛ` 夹逼 `0.6848–0.6878`；圆锥台粉笔 `10.845 / 8.185 / 78.54 mm`；10-29 录音 `50.6 / 102.6 Hz` 与饱和 `31%–36%`；E6 三笔画 `4.56/4.63/5.32 mm` 且阈值敏感 `2.43 px` / 基线 `4.24 px` > 跨曝光 `0.42 px`）；右栏嵌 `exp_audio_marks.png` 与 `exp_e6_profiles.png` + 底部虚线槽 `[待填：图 1.1 受控装置实拍虚线 + 960 fps + 48 kHz 三联图]`。

### Part 2: 理论建模（v1→v4、接触能量闭合、M1/M2）
#### Slide 04 - 模型逐代演进（v1 → v4）与物理动机
- **Rhythm**: `dense`
- **Status**: `[已完成]`
- **Visualization**: `comparison_table`
- **Title**: 每一代盲区推动一次建模升级：v4 首次闭合多周期离板—再接触
- **Core message**: 从固定铰轴刚体杆演进至 4-DOF 弯曲 + 有限半径八点单边接触 + 归一化刷毛 + 真实随动质量，每次升代均回应明确物理缺口。
- **Content**: 左侧 `v1→v4` 演进对照表（自由度/摩擦框架、核心突破、暴露盲区）；右侧嵌 `fig_v3_force.png` 受力与偏心夹持几何示意图；标注 3 类边界事件区别（`N=0` 法向卸载、`δ<0` 几何开缝、`v=0` 回划停滑）。

#### Slide 05 - v4 动力学与四项接口功率能量闭合
- **Rhythm**: `dense`
- **Status**: `[已完成]`
- **Title**: 变载耦合项使能量收支全闭合至 10⁻⁵ 量级，揭开刷毛储能真相
- **Core message**: 归一化刷毛储能依赖法向载荷 `N_i`，严格推导的四项接口功率恒等式在五类工况下实现机械能与接口能双重闭合。
- **Content**: 顶部并排公式块 `formula_001.png` + `formula_002.png`；中部四项拆解定量条（名义 `rational` 单周期 `W_fric = 0.3853 mJ`：滑移磨耗 `81.4%`、变载耦合 `+10.3% (0.0396 mJ)`、活性泄漏 `7.1%`、离板弛豫 `1.2%`；`hermite/step` 下变载耦合仍占 `9.2%`）；底部嵌 `fig_p0_energy.png`；侧注误差上界 `<= 2.7×10⁻⁵` 与 `<= 1.2×10⁻⁵`。

#### Slide 06 - 沉积律候选（M1 vs M2）与“单靠照片简并”负结果
- **Rhythm**: `dense`
- **Status**: `[已完成]`
- **Title**: 关键负结果：单凭虚线照片无法区分 M1 与 M2，必须靠扫速测力破简并
- **Core message**: 同一动力学轨迹下 M1（载荷—滑移）与 M2（不可逆耗散）合成虚线点距完全一致、剖面差仅 `3.53%–4.06%`。
- **Content**: 上部公式块 `formula_003.png` 与 `formula_004.png`（式 7 力矩锁定律）+ M1 vs M2 判别对照要点（`5 vs 50 mm/s`、起笔 `s²` 爬坡、归一化刷毛下式 10 移相结构性归零）；下部嵌 `fig_p0_m1m2.png` + 朱红警示条（待补理论扩展槽位 `[待填：若实测发现老化/记忆/抹粉则重推能量闭合]`）。

### Part 3: 数值仿真核心发现、严谨性自检与工程反转
#### Slide 07 - 跨求解器互证与 51 项回归防线
- **Rhythm**: `dense`
- **Status**: `[已完成]`
- **Visualization**: `kpi_cards`
- **Title**: 跨求解器与多语言一致验证代码可信，但绝不冒充实物预测精度
- **Core message**: Python 与 COMSOL 6.4 对同一低阶方程达成 `8.82×10⁻⁸` 一致性，51 项回归守住全仓复现底线，但严格划定证据边界。
- **Content**: 顶部 4 大 KPI 块（`4.737 ms` 名义周期、`8.82×10⁻⁸` Python vs COMSOL、`<=5.66×10⁻⁵` C++ vs Python 6 工况、`51 / 51 PASS` 自动化回归）；下部左栏严谨性四条红线（承接 12-14 15 项评审闭环）+ 右栏 `v4 vs v3` 1,074 例批对照（均首停 `516` 对，跨度比中位数 `0.608×`，IQR `0.444–0.687`；`42` 格转出原 392 格不可行区；控变长度 `80 mm: 4.377/4.329 ms` vs `60 mm: 3.799/3.730 ms`）。

#### Slide 08 - 非线性审计：保接触起振吸引域与滞回双稳共存
- **Rhythm**: `dense`
- **Status**: `[已完成]`
- **Title**: 保接触微扰仍可 45% 起振，正式撤除“亚临界 Hopf 分岔”表述
- **Core message**: 原 `+5.0 mrad` 实为 `+119.17 μm` 初始抬离；严格保接触网格仍 `281/625` 起振，形成 `0.21–0.65 m/s` 双稳滞回带而无局部 Hopf 穿越。
- **Content**: 左栏 `fig_p0_basin.png`（带 `#46` 朱红焦点框标注保接触起振边界）；右栏上 `fig_p0_hysteresis.png` + 右栏下核心审计数据条（冷启动/升速 `14/14` 稳滑；保接触 `g₀=-3.46 μm` 阈值 `+8.488 mrad` 或 `+0.1275 m/s`；Floquet `0.50 m/s: 0.9100`、`0.29 m/s: 1.0623`；`rational` 全速域实部 `<= -3.837 s⁻¹`）+ `[待补计算]` 路线 B 吸引域槽位。

#### Slide 09 - 接触平滑排雷与 S0 顺序差分消融
- **Rhythm**: `dense`
- **Status**: `[已完成]`
- **Visualization**: `horizontal_bar_chart`
- **Title**: 虚线不是数值平滑假象；S0 消融揭示弯曲模态并非必要条件
- **Core message**: 拆掉 `rational` 平滑后周期跳跃仍稳健保持（`4.737 → 4.756 ms`），而锁弯对照仍维持周期跳跃（`3.821` vs `3.918 ms`）。
- **Content**: 左栏 `horizontal_bar_chart` 精确绘制 S0 首停提前 `-47.9%`（`2.3636 → 1.2315 ms`）的顺序差分拆解（有限半径八点 `73.5%` / 归一化刷毛 `16.7%` / 弯曲模态 `9.8%`，标注“依赖顺序差分路径”）+ 待补计算槽 `[待填：多档 kₙ 析因消融与定 L 纯 E 扫描]`；右栏上下叠置 `fig_p0_friction.png`（`1.269 → 0.390` 倒挂警示）与 `fig_v4_s0.png`。

#### Slide 10 - 工程大反转：0.75 g 红线摧毁路线 A，促成路线 B 逆转
- **Rhythm**: `breathing`
- **Status**: `[已完成]`
- **Title**: 一条 0.75 g 随动质量红线，彻底改写了整个实验路线
- **Core message**: 真实滑架超标逾 20 倍且重配 `0/192` 命中，低速负倾角路线 B + 高刚度 Y 片簧 + 圆锥粉笔在实体质量下重夺 `52/600` 规整虚线窗口。
- **Content**: 顶部震撼粗野主义巨型朱红数 `0.75 g` + 简洁对比 narrative（路线 A 211 Hz 容限 `0.75 g / 0.15×10⁻⁶ kg·m²` vs 实重 `67–142 g / 3.295×10⁻⁶` 命中 `0/192` → 反转路线 B `0.14 m/s, -5°, 0.35 N` + `S02` 降沉 `1.22 → 0.24–0.27 mm` + `G2a` 刚度 `8.44×` 打出 `~2.08–2.18 mm` 虚线、空白 `81.3%–83.1%`；诚实标注 Plan B `-10°` `CV=0.0889, status=3`）；底部并排 `fig_p1_mass.png` 与 `fig_p1_window.png`。

### Part 4: 受控实验装置、采集链排雷与客观数据处理
#### Slide 11 - 双模式可换刚度装置（v4r4 → Plan B 百元直发落地）
- **Rhythm**: `dense`
- **Status**: `[已完成]`
- **Title**: 从 12 项 DFM 缺陷清零到 ¥118–187 Plan B 直发落地
- **Core message**: 三轴解耦片簧 + 恒 0° 调角夹头 + 快插锁止双模式设计完成 COMSOL 6.4 校准与严格 R12 DXF 直发包，将定制件成本压降逾九成。
- **Content**: 上部 `cad_v4r4_overview.png`（叠加 `#41` 工程标注引线：14 颗极细外径热熔铜螺母、`SUS301-EH` 校准 `-0.18% ~ -0.02%`、8 处 `CRITICAL` 清零）；下部左 `cad_plan_b.png` + 右侧成本对照与待填实物槽（原五工艺中值 `¥1,839` → Plan B `¥118–187`，零钢板手工打孔，保留 `S06` `0.055391 N·m/rad`；虚线槽 `[待填：图 4.1 实物样机总装照与称重表]`）。

#### Slide 12 - 采集链三大硬件隐雷定量审计与分层规程
- **Rhythm**: `dense`
- **Status**: `[已完成]`
- **Title**: 采集链三类硬件失真辨识与分层选型规程
- **Core message**: `HX711` 漏脉 `94.7%`、`10 N` 平行梁自振 `~83–92 Hz` 反相衰减、时延 `0.225 ms` 算反环路功；主推刚性旁路 + 960 fps + 48 kHz 分层采集。
- **Content**: 上部 `fig_p1_daq.png`（`#46` 朱红焦点框标注共振谷区）；下部 3 栏硬线对照（隐雷 1 采样率陷阱 → 换 `ADS1256` 200–1000 S/s；隐雷 2 传感器共振 `0.234× / -178.8°` → 档位 2 用 `P10B` 旁路 `274/1401 Hz`；隐雷 3 同步时延 `0.025 ms` 误差 >10% → 档位 3 才硬同步）+ 底部窄条 `[待填：daq-chain-audit 到货本底与敲击固有频率]`。

#### Slide 13 - 零先验盲测检峰与 P2 冻结参数裁判管线
- **Rhythm**: `dense`
- **Status**: `[已完成]`
- **Title**: 盲测检峰将倍频误判压降两个量级，冻结管线提前锁住简并盲区
- **Core message**: ACF+FFT 共识估波长消除 `UT` 先验作弊嫌疑，三套合成考卷验证闭卷裁判逻辑并提前暴露两对 SVD 零空间。
- **Content**: 左栏 `exp_e6_peak_val.png` 与 `exp_p2_rehearsal.png` 竖向堆叠；右栏硬数据卡片（512 组退化盲测：漏峰 `29.90% → 0.65%`、密点倍频 `90.63% → 0.52%`；11-13 手绘三笔画无隐藏倍频 `4.56/4.90/5.35 mm`；恢复 v4 合成 `1.920/2.370 mm`；P2 合成考卷稳滑拟合 `0.57%–0.88%`、留出误差 `0.11%–4.79%`）+ 醒目红色公式块 `formula_006.png`。

### Part 5: 基础标定与 M1/M2 判别实测（留空）
#### Slide 14 - 阶段 A–B：装置标定、摩擦本构与 M1/M2 实测判别
- **Rhythm**: `dense`
- **Status**: `[待补实验]`
- **Visualization**: `basic_table`
- **Title**: 阶段 A–B 基础标定与沉积机制判别框架（严格留空待实测）
- **Core message**: 绝不混入合成预演充当实测；所有 E3/E1/E2/E6-B 槽位均已明确标称参考值、测量方法与判别验收门槛。
- **Content**: 左栏 E3 标定表（`kₓ=144.29`, `kᵧ=4728.0`, `kθ=0.05539`, `ζ`, `mₓ/mᵧ=63.78/115.53 g`, `I_clamp=6.900e-6`, 粉笔 `E`，实测列全部 `[待填]`）；右栏上 M1 vs M2 判别表（`R_5/50`：M1 `~1.0` vs M2 `[待填]`）+ 右栏下两个朱红虚线图槽 `[待填：图 5.1/5.2 E1 老化与 E2 扫速曲线]`、`[待填：图 5.3 E2+E6-B 5 vs 50 mm/s 实测对照]`。

### Part 6: 受控虚线、相图、滞回与留出预测（留空）
#### Slide 15 - 路线 B 主窗口受控虚线复现与三类边界事件判别
- **Rhythm**: `dense`
- **Status**: `[待补实验]`
- **Title**: 主窗口受控复现槽位：用 960 fps 与声学直接定位三类边界事件
- **Core message**: 在 `G2a @ -5°, 0.35 N, 0.14 m/s` 基准工况下，通过光学盲测、侧视轨迹与声学对齐正面回应纯黏滑 vs sprag-slip 争议。
- **Content**: 顶部公式块 `formula_005.png`（`λ = U·T_osc` 与 `R_5/50`）；三大虚线占位区：`[待填：图 6.1 高清虚线实拍 + 盲测强度剖面]`、`[待填：图 6.2 960 fps 笔尖轨迹 + 48 kHz 声脉冲对齐时序]`、`[待填：表 6.1 逐周期停滑 (v=0) / 卸载 (N=0) / 开缝 (δ<0) 相位定位]`。

#### Slide 16 - 参数扫描、联合相图、滞回与冻结参数留出预测
- **Rhythm**: `dense`
- **Status**: `[待补实验]`
- **Visualization**: `basic_table`
- **Title**: 整笔留出闭卷检验槽位：先冻结参数，再公开全部对照与偏离工况
- **Core message**: 按整条笔画或实验日划分标定组与留出组，严禁逐条调参，并完整保留高载稳滑对照与模型偏离算例。
- **Content**: 上部 3 个并排虚线图槽（`[待填：图 6.3 单因素扫描叠实测回代理论曲线]`、`[待填：图 6.4 最终 (U,θ₀,N₀) 联合相图]`、`[待填：图 6.5 升降速滞回与主动起振阈值]`）；下部冻结留出结果待填表（留出组 1/2、高载稳滑对照、失效偏离工况）+ `[待填：图 6.6 实测 SVD 谱 & 选做档位 3 说明]`。

### Part 7: 普遍性拓展与痕迹盲反演（留空）
#### Slide 17 - 跨材料普遍性拓展与未知试次痕迹盲反演
- **Rhythm**: `dense`
- **Status**: `[待补实验]`
- **Visualization**: `basic_table`
- **Title**: 普遍性与反演框架槽位：检验无量纲相图迁移性与不适定边界
- **Core message**: 至少扩展 3 组书写材料/表面组合与 3 组盲反演未知试次，坦诚标出调制/混沌区的反演失效边界。
- **Content**: 上部普遍性矩阵待填表（碳酸钙无尘粉笔/黑板漆、普通石膏粉笔/黑板漆、蜡笔或炭笔等/磨砂玻璃或金属木板等）；下部左虚线槽 `[待填：图 7.1 盲反演预测 vs 真值散点与误差分解]` + 右虚线槽 `[待填：表 7.2 仅输入笔痕反推 U、T 与参数组合及失效边界]`。

### Part 8: 不确定度、结论边界与参考文献
#### Slide 18 - 系统不确定度汇总与最终结论边界
- **Rhythm**: `dense`
- **Status**: `[已完成]`
- **Visualization**: `basic_table`
- **Title**: 四条已确立结论构筑坚固底座，四项实测结论待阶段 B–E 落地
- **Core message**: 将已完成理论/仿真/工程证据与待实测结论严格切分，量化误差来源并明确未覆盖边界。
- **Content**: 左侧系统不确定度来源 5 行表（片簧公差与装配、粉笔磨损、温湿度与粉尘、尺标与镜头畸变、接触刚度与阻尼假设；实测量化列标 `[待填]`）；右侧上下两块：上 `[已完成]` 四大核心结论（v4 闭合 / 双稳去 Hopf / 0.75 g 反转与 Plan B / 零先验盲测与 51 PASS），下 `[待补实验]` 四项落地空位与核心文献/脚本索引。

### Part 9 & 10: 答辩 Q&A 预案与待补任务总表
#### Slide 19 - 答辩高频 Q&A 预案矩阵（Q1–Q8）
- **Rhythm**: `dense`
- **Status**: `[已完成]`
- **Visualization**: `labeled_card`
- **Title**: 预判评委 8 项高频尖锐追问，每题均配一句话硬核答复与证据锚点
- **Core message**: 提前备好从模型必要性、纯黏滑/sprag-slip、平滑假象、路线反转到 blind peak 与 SVD 零空间的直接证据口径。
- **Content**: 2 列 × 4 行硬直角编号块（Q1 不用 1D 模型原因；Q2 纯黏滑 vs 离面；Q3 弯曲非必要；Q4 非平滑假象；Q5 改道 B 原因；Q6 零先验数点；Q7 照片不能判 M1/M2；Q8 两对 SVD 零空间）。

#### Slide 20 - 待补任务总路线图与结题收尾
- **Rhythm**: `anchor`
- **Status**: `[待补计算]`
- **Visualization**: `project_schedule_table`
- **Title**: 14 项结构化填空任务清单已闭环排序，欢迎各位评委批评指正
- **Core message**: 8 项物理实验（`E-01~E-08`）与 6 项数值计算（`S-01~S-06`）已按前置依赖编排就绪，其中 `S-01~S-03` 可在等待到货期间先行计算。
- **Content**: 左侧 `E-01~E-08` 待补物理实验追踪表 + 右侧上 `S-01~S-06` 待补计算表（高亮 `S-01~S-03` 可先行）+ 右侧下简洁结束致谢与仓库可复现核心脚本栏（`V4Model`、`peak-detection`、`daq-chain-audit`、`analyze-e2e6-sync`、`p2-holdout-pipeline`、`check-regression`）。

---

## X. Speaker Notes Requirements

- **Master file**: `notes/total.md`（每页标题严格为 `# <SVG文件名主干>`，页间 `---` 分隔）
- **Split files**: `notes/<NN>_<page_name>.md`（由 `total_md_split.py` 自动切分，不含 `#` 标题行）
- **Style**: 纯口语自然中文（适合直接朗读或 TTS），每页 2–5 句，不含任何 `[过渡]` / `[停顿]` / `时长：` 等元标记，严格区分“程序实现验证”与“实物精度”，坦诚交代待补实验与待补计算空位。
- **Total duration**: 约 `12 min`（IYPT/CUPT 标准答辩节奏）

---

## XI. Technical Constraints Reminder

1. `viewBox="0 0 1280 720"`，`width="1280" height="720"`，背景用 `<rect>`
2. 换行用 `<tspan x="..." dy="...">`，严禁 `<foreignObject>`、`mask`、`<style>`、`class`、`textPath`、`animate*`、`script`、`<symbol>+<use>`
3. 透明度仅用 `fill-opacity` / `stroke-opacity`，严禁 `rgba()` 与 `<g opacity="...">`
4. 符号用原始 Unicode（`—` `–` `→` `×` `·` `μₛ` `kₓ`），仅转义 XML 保留字符 `&amp; &lt; &gt; &quot; &apos;`，严禁 HTML 命名实体
5. `<text>` 内严禁出现触发 `formula_audit.py` 的裸 `_`/`^`、`β/ϵ/ε/∞/∑/∫/≈/≤/≥/≠/∈`、`sin(`/ `cos(`/ `√` / `\frac`
6. 所有 `<use data-icon="tabler-outline/...">` 均须带 `fill="#HEX" stroke-width="2"`
7. 所有 `no-crop` 图与公式 PNG 均须按原宽高比放置并带 `preserveAspectRatio="xMidYMid meet"`
8. 数值图 `P09` 须含 `<!-- chart-plot-area: x_min,y_min,x_max,y_max -->`
9. 全部 20 页 SVG 由主 Agent 逐页手写生成，严禁脚本批量生成，严禁委派子 Agent
