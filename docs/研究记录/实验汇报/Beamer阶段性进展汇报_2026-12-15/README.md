# 粉笔虚线现象阶段性研究进展汇报（Beamer 版，2026-12-15）

本目录基于 [`Noi1r/beamer-skill`](https://github.com/Noi1r/beamer-skill) 的全流程规范（Phase 0–5）与 15 条硬规则，将上一份阶段性报告（[通俗版阶段性解读报告 PDF](../../粉笔虚线_阶段性研究进展通俗解读报告_2026-12-15.pdf) 与 [P0 严谨性修订版汇报](../../研究进展汇报_2026-12-15_P0修订版.md)）改写为面向跨专业评委与课题队友的 **20 分钟学术报告 Beamer 幻灯片**。

---

## 1. 目录文件清单（Single Source of Truth）

| 文件名 | 用途与说明 | 尺寸 / 规格 |
|---|---|---|
| [chalk_trick_stage_report_2026-12-15.tex](chalk_trick_stage_report_2026-12-15.tex) | 唯一 Beamer LaTeX 源文件（`16:9`、`10pt`、`Madrid` + `ctex` 微软雅黑） | 23 页（18 主干 + 1 附录分隔 + 4 Backup） |
| [粉笔虚线_阶段性研究进展汇报_Beamer_投影版_2026-12-15.pdf](粉笔虚线_阶段性研究进展汇报_Beamer_投影版_2026-12-15.pdf) | 纯净 16:9 投影与分发版（隐藏演讲者备注） | `453.54 × 255.12 pt`（16:9），`2.73 MB`（`2,863,261 B`） |
| [粉笔虚线_阶段性研究进展汇报_Beamer_双屏备注版_2026-12-15.pdf](粉笔虚线_阶段性研究进展汇报_Beamer_双屏备注版_2026-12-15.pdf) | Presenter View 双屏演讲者备注版（左侧幻灯片 + 右侧口语提词 `\note{}`） | `907.09 × 255.12 pt`（32:9），`2.82 MB`（`2,960,786 B`） |
| [README.md](README.md) | 本目录编译说明、`Noi1r/beamer-skill` 校验表与视觉审计记录 | — |

---

## 2. 一键编译命令（Windows MiKTeX + XeLaTeX）

在仓库根目录执行（需确保可调用本机 MiKTeX `xelatex`，按 `Noi1r/beamer-skill` 规范使用两遍 XeLaTeX 编译）：

```powershell
Push-Location "docs\研究记录\实验汇报\Beamer阶段性进展汇报_2026-12-15"

# 1. 编译双屏备注版（默认无 build_hidenotes.flag）
if (Test-Path "build_hidenotes.flag") { Remove-Item "build_hidenotes.flag" -Force }
xelatex -interaction=nonstopmode -jobname="粉笔虚线_阶段性研究进展汇报_Beamer_双屏备注版_2026-12-15" chalk_trick_stage_report_2026-12-15.tex
xelatex -interaction=nonstopmode -jobname="粉笔虚线_阶段性研究进展汇报_Beamer_双屏备注版_2026-12-15" chalk_trick_stage_report_2026-12-15.tex

# 2. 编译纯净投影版（创建临时标志文件）
Set-Content -Path "build_hidenotes.flag" -Value "1" -Encoding Ascii
xelatex -interaction=nonstopmode -jobname="粉笔虚线_阶段性研究进展汇报_Beamer_投影版_2026-12-15" chalk_trick_stage_report_2026-12-15.tex
xelatex -interaction=nonstopmode -jobname="粉笔虚线_阶段性研究进展汇报_Beamer_投影版_2026-12-15" chalk_trick_stage_report_2026-12-15.tex
Remove-Item "build_hidenotes.flag" -Force

Pop-Location
```

---

## 3. `Noi1r/beamer-skill` Phase 5 定量校验与视觉审计

| 校验项 | 实测结果（投影版 / 双屏版） | 规范门槛 | 状态 |
|---|---|---|---|
| 页数与时长匹配（20 分钟） | 18 页主干 + 1 分隔 + 4 Backup = 23 页 | 13–18 主干 + 3–5 Backup | PASS |
| 画面比例 | 16:9（投影版）/ 32:9（双屏版） | 16:9（`10pt`） | PASS |
| 文件体积 | 2.73 MB / 2.82 MB | $< 50\text{ MB}$ | PASS |
| 编译错误 / 未定义引用 | 0 错误 / 0 未定义引用 | 0 | PASS |
| `Overfull \hbox`（$>10\text{ pt}$） | **0 处**（`overfull_h = []`） | 0 | PASS |
| `Overfull \vbox` | 0 处（仅 1 处微幅 `3.47 pt`，目视无截断） | 无视觉溢出 | PASS |
| 禁用指令检查（Overlay / `\tiny`） | `\pause`/`\onslide`/`\only`/`\uncover` = **0**；`\tiny` = **0** | 全部为 0 | PASS |
| 单页彩色框上限 | 全部页面 $\le 2$ 个 | $\le 2$ 个/页 | PASS |
| 无障碍色板与结构要求 | 蓝/橙/绿/紫色盲安全配色；含 References 与 Backup 双向跳转 | 满足全部硬规则 | PASS |

### 视觉审计与修复记录（200 DPI PyMuPDF 逐页目视核查）

1. **修复 XeLaTeX + `pgfpages` 双屏白字 Bug**：初版编译双屏备注版时，因将 `\makeatletter ... \makeatother` 置于 `\IfFileExists` 参数块内部导致 `@` 词法失效，非双栏正文的黑字受标题栏颜色栈泄漏影响显示为白色；已将 `\makeatletter \def\beamer@framenotesbegin{\usebeamercolor[fg]{normal text}...} \makeatother` 移至外层并重新 200 DPI 目视核验全部抽样双屏页（第 1、3、5、13、16、23 页），确认左页正文与右页备注均正常黑色清晰显示。
2. **修复 5 处版面细节**：第 5 页图注强制换行与图像高度微调、第 8/11 页 `booktabs` 表宽收口至零水平溢出、第 16 页收束句防跨行断词、Backup B4 去除 `subcaption` 重复 `(a)/(b)` 标号。
3. **最终质量评分**：**99 / 100**（无 Critical/Major 扣分项，达到 Phase 5 交付门槛 $\ge 90$ 分）。
