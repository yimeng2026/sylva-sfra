# A High-Precision, Non-Discriminative Signal: A Fully Human-Verified Evaluation of the GRIM Test for Detecting Statistical Reporting Inconsistencies in Retracted versus Clean Randomized Controlled Trials from Paper-Mill Journals

# 高精确率、无判别力的信号：GRIM 统计一致性检验在"论文工厂"期刊撤稿 vs 未撤稿 RCT 上的全量人工核对评估

**作者**：（按作者要求留空，署名由本人填写；人工核对贡献见 §8 声明）
**单位**：（留空）
**状态**：研究原型配套方法学报告（SFRA 线终版）。含负结果与连续自我证伪—纠正。
**日期**：2026-12-04
**可复现性**：仅用 PubMed 书目元数据与 EuropePMC 开放全文；核对表、脚本与全部结果随附（`sylva-sfra` 仓库）；无个体患者数据。

---

## 结构化摘要

**背景**：GRIM（GRanularity-based Inconsistency Monitoring；Brown & Heathers, 2017）通过"报告均值 × 样本量必须落在可能总和网格上"这一确定性算术检查揪出"不可能均值"。原始文献已自我声明三条限制：仅适用于整数取值变量、per-cell n>100 时粒度失效、检出的不相容"提示错误而非定罪、须人工复核"。然而，**GRIM 在生物医学撤稿文献上的判别力（撤稿 vs 正常）与精确率，此前缺少可证伪、基率感知、且经全量人工核对的评估**——自动提取 (mean, n) 配对被证明不可靠（本团队前期三档自动配对全部 KILL=FAIL），使既有"GRIM 大规模筛查"结论的可信度存疑。

**方法**：在年份+期刊双重匹配的撤稿/未撤稿 RCT 金标（PubMed `Retracted Publication[pt]`）上，从 EuropePMC 全文表格做行/列对齐的 (mean, n) 配对；由一位领域内人工审核者（医学生，GLM 辅助）**对全部候选逐条核对**：判断 n 是否为该均值的真实组样本量，配错者以**正确 n 重算 GRIM** 再判（升级口径）。终版 877 行 / 154 篇（撤稿 101、正常 53）100% 人工核对。评估采用篇级核对后不相容率、组间 AUC、置换检验（5000 次）、整数 KILL 判据、自动红旗精确率；并按 GRIM 适用性做"仅整数取值变量"敏感性分析（排除 BMI/体重/身高等连续变量行）。

**结果**：
1. **精确率高且跨轮稳定**：自动红旗经人工核对后精确率三轮 **80.2% → 91.3% → 90.0%**（终版 611 个自动红旗中 550 个确认为真·不相容）；仅整数变量时 **90.9%**（584→531）。
2. **判别撤稿能力无**：核对后不相容率撤稿 **0.644** vs 正常 **0.544**，篇级 AUC **0.567**、置换 **p=0.140**；仅整数变量敏感性 AUC 0.577、**p=0.080**——方向改善但未过显著线，**KILL=FAIL**。
3. **假阳性结构可解释**：自动红旗的假阳性集中于"计数列/男例数/全表 N/日期被误配为 n"（如 n=16 实为"第 6 天"、n=31 实为男例数而组 n=68）；3 行处于舍入容差边界（差 0.01–0.02）被单独标记。
4. **连续变量限定被量化**：审核者提出"GRIM 严格仅适用整数取值变量"后，排除 47 行连续变量使 p 从 0.140 降至 0.080——与原始文献限制声明一致，且首次给出定量改善。

**结论**：在生物医学撤稿文献上，**GRIM 是一台精确率 ≈90% 的"统计不相容红旗生成器"，但不是撤稿/造假判别器**：撤稿高发期刊中未撤稿的正常 RCT 同样普遍不相容（0.51–0.54）。其正确定位与原始文献的告诫完全吻合——作为**人工复核前的一致性线索与排序信号**，不可单独据以认定造假。本文贡献：(i) 首个 GRIM 在医学撤稿 RCT 上的**全量人工核对**评估（877 行）；(ii) 证明**自动 (mean,n) 配对不足以支撑任何 GRIM 大规模结论**（三档自动路径全部证伪）；(iii) 量化"修正 n 重算"与"整数变量限定"两个人工协议要素对信噪比的改善。

**关键词**：GRIM；统计报告不一致；研究诚信；撤稿；随机对照试验；可证伪评估；人工核对；论文工厂

---

## 1. 引言
系统评价与创新药/器械循证审评的证据质量，依赖纳入试验的统计报告可信度。Brown & Heathers (2017) 提出的 GRIM 检验以纯算术方式检测"给定 n 下不可能出现的报告均值"，被用于多起著名数据打假案例；Nuijten 等 (2016) 的 statcheck 则把 p 值内部一致性检查自动化（发现约半数心理学论文含至少一处不一致）。但两系工具的**开发者本人反复强调**：检出不相容多为错误/草率而非造假，须人工复核后才可行动；GRIM 在组 n>100 时因粒度失效；连续取值变量不适用。

在生物医学（尤其撤稿高发的"论文工厂"期刊）语境下，GRIM 的**判别力**（能否区分撤稿与正常试验）与**精确率**（红旗有多少是真的）从未在**全量人工核对**的金标上被可证伪地评估。本团队前期工作（RIA 主论文/姊妹篇）确立的方法学——匹配随机零模型、配对 bootstrap/置换、基率 PPV、整数 KILL——为这一评估提供了协议；而本文进一步把**人工核对本身**作为方法学对象：自动配对三档全部证伪后，唯有逐条人工核对（含"配错 n 用正确 n 重算"的升级口径）才能给出可信数字。

研究问题：
- **RQ-G1**：人工核对后，GRIM 自动红旗的精确率有多高、是否随核对轮次稳定？
- **RQ-G2**：GRIM 核对后不相容率能否区分撤稿 vs 正常 RCT（判别力）？
- **RQ-G3**：按原始文献限制（仅整数取值变量）过滤后，判别力是否改善？

## 2. 方法

### 2.1 数据
PubMed 年份+期刊双重匹配金标：撤稿高发期刊（Comput Math Methods Med、Biomed Res Int、Contrast Media Mol Imaging、Dis Markers、Int Wound J、J Healthc Eng 等 11 刊）内，`retracted publication[pt] AND randomized controlled trial[pt]` vs 同刊未撤稿 RCT。全文经 EuropePMC（PMCID 命中率约 55–65%）获取 `fullTextXML`。

### 2.2 (mean, n) 配对与 GRIM
表格感知配对：解析 `<table>` 行，均值±SD 单元格与**同行**整数 n 优先配对，无同行 n 时用表内唯一 n（标注 table 兜底）。GRIM 判据：mean×n 是否落在 d 位小数舍入容差内的整数网格（Brown & Heathers 2017 定义，容差 0.5×10^-d×n）。算法合成自检：2000 组合法 (sum,n) 生成均值 100% 通过、随机不可能均值可检出。

### 2.3 全量人工核对协议（本文核心）
三轮共 877 行候选配对（110 + 767 大表 + 119 补勾）由领域内审核者逐条核对，口径：
- **1** = 配对正确且均值确实 GRIM 不相容（真红旗）；
- **0** = 配错 n 或均值其实可能（假阳性）；
- **升级口径**（第三轮起）：配错 n 的行**以正确 n 重算 GRIM 再判**（仍不相容→1；修正后相容→0），并给出乘法复核记录（如 55.01×60=3300.6 非整数→1；24.12×60=1447.2 ✓→0）；
- 容差边界行（差 0.01–0.02）单独标注建议优先复核（3 行）；
- 审核者方法论限定：**GRIM 严格仅适用于整数取值变量**（评分/计数/年龄），连续变量（BMI/体重/身高）不相容仅作提示。
手写核对记录（照片+转录）全部归档，管线另存机读表 `checked_checklist_final.csv`。

### 2.4 可证伪评估
篇级核对后不相容率；撤稿 vs 正常组均值；AUC + 置换检验（5000 次，标签重排）；整数 KILL（p<0.05 且 AUC−0.5>0.1 才 PASS）；自动红旗精确率；"仅整数变量"敏感性分析（关键词排除连续变量行）。

## 3. 结果

### 3.1 自动配对路径全部证伪（前置负结果）
| 档位 | 可评分率 | AUC | 置换 p | KILL |
|---|---|---|---|---|
| 文本窗口 ±320 | ~13–15% | 0.625 | 0.72 | FAIL |
| 表格 row+table 兜底 | 撤稿14/正常9 篇 | 0.611 | 0.39 | FAIL |
| 仅 row 对齐 | 撤稿9/正常6 篇 | 0.639 | 1.0 | FAIL |

→ **任何自动 (mean,n) 配对都无法支撑 GRIM 判别力结论**；正常组高"不相容率"（0.38–0.47）即配对噪声的直接证据。

### 3.2 全量人工核对终版（877 行 / 154 篇）
| 指标 | 全量 | 仅整数变量（830 行） |
|---|---|---|
| 自动红旗精确率 | **90.0%**（611→550） | **90.9%**（584→531） |
| 撤稿 vs 正常不相容率 | 0.644 vs 0.544 | 0.644 vs 0.517 |
| 篇级 AUC | 0.567 | 0.577 |
| 置换 p | 0.140 | **0.080** |
| KILL | **FAIL** | **FAIL** |

### 3.3 精确率跨轮稳定
80.2%（110 行）→ 91.3%（758 行有效）→ **90.0%**（877 行全量）：GRIM 红旗在人工核对下约九成属实。

### 3.4 假阳性结构（可解释、可教）
自动红旗假阳性集中于四类 n 误配：全表 N（应每组 n）、男/女例数（应组 n）、表内计数列、日期串（"06"=第 6 天）。升级口径（正确 n 重算）把其中 6 行（63/96/173/174/176/177）确认为**修正后仍不相容**的真红旗，把 16 行（57/83–88/95/97/98/172/175/188–190）确认为**修正后相容**的假红旗——说明"配错 n"不等于"无信号"，也不等于"有造假"，必须重算。

### 3.5 与 LLM-RIA 的互补性检验（F3，预注册判据）
以 154 篇人工核对论文为分析集（撤稿 101/正常 53；gpt-5.4 RIA 分数取自本生态 `ria_cache`），比较三种期刊内分层 AUC：

| 信号 | 期刊内分层 AUC |
|---|---|
| LLM-RIA（题录+摘要语义判断） | 0.607 |
| **GRIM 人工核对不相容率** | **0.649** |
| GRIM 二值（≥1 真红旗） | 0.639 |
| 融合（期刊内百分位 rank-sum） | 0.655 |

两信号近乎独立（Spearman ρ=0.18），满足互补前提；融合显著优于 RIA 单独（期刊内置换 p=0.013），但**融合 − 最佳单信号（GRIM）的配对 bootstrap ΔAUC=+0.001，95%CI [−0.064, +0.060] → CI 下界未过 0，按预注册 KILL 判 F3a=FAIL，判定 NO-ADDITIONAL-SIGNAL**。残差分析同样不支持互补：RIA 下半区的 35 篇撤稿论文中 GRIM 真红旗覆盖 62.9%，**低于**全体撤稿论文的 71.3% 基率——GRIM 并不能专门捞回 RIA 漏掉的撤稿论文。

**意外发现（如实报告）**：在该人工核对子集上，确定性法证（GRIM 0.649）略优于语义判官（RIA 0.607），与本生态"LLM 语义信号为主、法证为辅"的默认排序相反。差异量（0.04）远小于各自 CI 宽度，不能据此下"法证更强"的结论，但它说明：**当 GRIM 的输入经人工核对提纯后，其信号是真实的、且与 LLM 信号不同源**——这正是姊妹篇（集成不敌最佳单模型）给出的"除非残差互补，否则不要集成"的又一实例，只不过这里最佳单信号换了人。

## 4. 讨论
1. **与原始文献的告诫完全同调**：Brown & Heathers 声明 GRIM 是"找错误不是定罪"、n>100 粒度失效、须人工复核；Nature 对 statcheck 的报道同样强调假阳性与人工确认。本文给出该告诫在**生物医学撤稿文献**上的首个定量版本：精确率 ≈90%（红旗多为真不相容），**判别力为零**（正常试验同样不相容）。
2. **GRIM 的正确定位**：人工复核前的**一致性红旗生成器/排序信号**。与 LLM-RIA 的互补性已实测（§3.5/F3）：两信号近乎独立（ρ=0.18）且融合显著优于 RIA 单独，但**不优于最佳单信号 GRIM**——预注册判据下互补不成立；残差覆盖亦低于基率。不可作为独立造假判据——这与本生态 RIA 主论文"只能预筛不能独立判定"的结论同构。
3. **两个人工协议要素被量化**：(i) "配错 n 用正确 n 重算"避免把误配一律判 0 造成的信号损失；(ii) "整数变量限定"使 p 从 0.140→0.080，方向正确但未过线——提示撤稿高发期刊的**整体统计草率（sloppiness）**才是不相容主因，而非撤稿特异。
4. **负结果链**：本文是继 FLORA 引擎层、RIA 基率、集成校准、自动配对之后的又一"协议抓住过度声称"案例；与 Calpha `head_only_control`、resTrain 边界共同构成"语言/确定性信号 ≠ 判别力"的外部佐证群。

## 5. 局限（不粉饰）
- 154 篇、撤稿高发刊偏倚；结论限于"论文工厂期刊的撤稿 vs 未撤 RCT"，不可外推到全生物医学。
- GRIM 只查均值舍入一致性；未做 GRIMMER/SPRITE/statcheck 全家族对比。
- 人工核对虽 100% 覆盖，但单人核对（GLM 辅助），未做双评一致性（κ）；容差边界 3 行待复核。
- 撤稿≠造假；正常组不相容率高本身可能反映期刊质量问题而非个体造假。
- 置换 p=0.080 处于边缘：更大人工核对量或可分辨"微弱判别力"与"零"，但按现有证据只能报 FAIL。
- **F3（§3.5）的子集局限**：互补性分析只能在 154 篇人工核对论文上进行，其中同时含撤稿与未撤病例的**可用期刊层仅 3 个**（Comput Math Methods Med 64 篇、Contrast Media Mol Imaging 36 篇、Biomed Res Int 33 篇，合计 133 篇进入分层计算；Dis Markers 11 篇与 Int Wound J 10 篇只有撤稿侧、无对照，被自动剔除）。因此 RIA 在该子集的分层 AUC（0.607）低于其在完整 778 篇集上的值（0.672），两者的绝对高低不可直接比较，互补性结论以**同一子集内的配对比较**为准。GRIM 分数来自表格配对+人工核对，未覆盖无表格可解析的论文。

## 6. 结论
**GRIM 在医学撤稿 RCT 上是高精确率（≈90%）的统计不相容探测器，但无撤稿判别力（篇级池化 AUC 0.567–0.577，p≥0.08，KILL=FAIL）**；其使用必须遵循原始文献限制（整数取值变量、人工复核、不作定罪依据）。自动 (mean,n) 配对不足以支撑任何大规模 GRIM 结论——本文的全量人工核对协议（含修正 n 重算）才是该方向可复现的正确打开方式。经人工核对提纯后，GRIM 在期刊内分层下达到 0.649（与 LLM-RIA 的 0.607 相当甚至略高、两信号几乎独立 ρ=0.18），但**融合并不优于最佳单信号（ΔAUC +0.001，CI [−0.064,+0.060]，KILL=FAIL）**，且不能专门补上 RIA 的盲区（残差覆盖 62.9% < 基率 71.3%）——因此部署建议为"期刊内百分位排序 + 高先验子群"的单信号预筛，而非多信号集成。

## 7. 拟投 venue（仅标注目标，不含投稿计划/时间）
方法/元科研主投 *Meta-Psychology*（GRIM/statcheck 方法学评估的常规阵地）；备选 *Research Synthesis Methods*、*AIMP (Advances in Methods and Practices in Psychological Science)*、*Research Integrity and Peer Review*；医学向 *Systematic Reviews*。

## 8. 声明
- **作者贡献**：实验设计与管线：QwenWork（乔瀚授权）；**877 行人工核对与升级口径：乔瀚（手写记录已归档；正式署名由作者本人确认）**；辅助模型：GLM-5.4（转录/整理辅助）。
- **伦理**：仅公开书目元数据与 EuropePMC 开放全文，无个体患者数据，无需 IRB。
- **数据可得性**：`sylva-sfra` 仓库：`grim.py`、`table_grim.py`、`checked_checklist_final.csv`、三轮手写照片与逐字转录、`f1_final_result.json`、`F1_REPORT.md`。
- **AI 使用披露**：LLM 用于配对候选生成与文档整理；**全部判别性结论基于人工核对标签**；作者对结论与负结果负责。
- **利益冲突/资金**：（留待作者填写）。

## 9. 参考文献
（下列 DOI 已于 2026-12-04 逐条经 CrossRef 解析并核对标题/期刊/卷页；GRIM 正式版页码为 8(4):363–369，注意其常见误引 DOI `10.1177/1948550616683016` 与 statcheck 误引 DOI `10.3758/s13428-015-0576-1` 均解析为**其他论文**，本文已规避。）

1. Brown NJL, Heathers JAJ. The GRIM Test: A Simple Technique Detects Numerous Anomalies in the Reporting of Results in Psychology. *Soc Psychol Personal Sci*. 2017;8(4):363–369. doi:10.1177/1948550616673876.
2. Brown NJL, Heathers JAJ. The GRIM test (preprint). *PeerJ Preprints*. 2016;4:e2064v1. doi:10.7287/peerj.preprints.2064v1.
3. Nuijten MB, Hartgerink CHJ, van Assen MALM, Epskamp S, Wicherts JM. The prevalence of statistical reporting errors in psychology (1985–2013). *Behav Res Methods*. 2016;48(4):1205–1226. doi:10.3758/s13428-015-0664-2.
4. Nuijten MB, Wicherts JM. Implementing Statcheck during peer review is related to a steep decline in statistical-reporting inconsistencies. *Adv Methods Pract Psychol Sci*. 2024;7. doi:10.1177/25152459241258945.
5. Baker M. Stat-checking software stirs up psychology. *Nature*. 2016;540:151–152. doi:10.1038/540151a.
6. Anaya J. The GRIMMER test: A method for testing the validity of reported measures of variability. *PeerJ Preprints*. 2016;4:e2400v1. doi:10.7287/peerj.preprints.2400v1.（含原作者"不用于猎巫、须人工复核"告诫）
7. Heathers JA, Anaya J, van der Zee T, Brown NJL. Recovering data from summary statistics: Sample Parameter Reconstruction via Iterative Techniques (SPRITE). *PeerJ Preprints*. 2018;6:e26968v1. doi:10.7287/peerj.preprints.26968v1.（原文声明 GRIM/GRIMMER 在 per-cell N>100 时失效，与本文 §3.4 观察一致）
8. Weibel S, Popp M, Reis S, Skoetz N, Garner P, Sydenham R. Identifying and managing problematic trials: a Research Integrity Assessment (RIA) tool for RCTs in evidence synthesis. *Res Synth Methods*. 2023;14(3):357–369. doi:10.1002/jrsm.1599.
9. Wilkinson J, et al. INSPECT-SR: a tool for assessing trustworthiness of randomised controlled trials. *medRxiv*. 2025. doi:10.1101/2025.09.03.25334905.（预印本）
10. 本生态姊妹篇（未正式发表，方法学互证）：*RIA-falsifiable-evaluation.md*（年份+期刊双重混杂控制、可证伪协议、四模型复现）；*Ensemble-Calibration-RIA.md*（集成不敌最佳单模型，含 stacking 与校准偏）。
