# SFRA — Statistical Forensics Reliability Audit（统计法证可靠性审计）

**状态**：新项目立项 v0.1 · 2026-12-04 · 纯本地可复现 · 零付费 GPU
**定位**：主论文 RIA 点名的缺口（"自动化 + 常规验证"）的**下一站**。不是再造一个造假检测器，而是用**可证伪协议**审计**已有确定性统计法证方法**到底有没有判别力、假阳性多高、能不能用。

## 为什么是这个项目
- 上一轮 CTIA 的"全文 CARMA flag"被**对照证伪为无判别力**（撤稿 38% vs 正常 50%）。教训：臆造的统计信号不算数。
- 学界已有**有文献的确定性法证**：**GRIM**（Sample Size Multiples，Brown & Heathers 2014）、**statcheck**（统计值内部一致性）、**SPRITE**（原始数据重构）。它们被用于揪造假的均值/统计量。
- 但**这些方法在真实撤稿 vs 正常对照上的判别力/假阳性，缺少统一、可证伪、基率感知的评估**——正是我们的护城河（falsify：匹配随机零模型 + 配对 bootstrap + BH + KILL + 基率 PPV）。

## 科学问题（预注册）
- **RQ-F1**：GRIM 在"已撤稿 RCT vs 同年同刊未撤 RCT"上，能否显著高于匹配随机零模型地标记出更多"不可能均值"？
- **RQ-F2**：GRIM 的**假阳性率**（正常论文被判不可能）有多高？真实低基率下 PPV 几何？
- **RQ-F3**：GRIM 与 LLM-RIA 信号是否**互补**（错误不相关 → 联合优于任一）？（呼应姊妹篇"集成不敌单模型，除非残差互补"）

## KILL 判据（整数，事先写死）
- 若 GRIM 在匹配随机零模型下 AUC 95%CI 下界 ≤ 0.5 → 判 **无判别力**，如实降级为"教学演示"，不宣称法证能力。
- 若正常组 GRIM 假阳性率 > 撤稿组标记率 → 判 **方向错误/不可用**。

## 数据
- 复用 RIA 线的**年份+期刊双重匹配**撤稿/正常 RCT 金标（PubMed `Retracted Publication[pt]`）。
- 数值来源：EuropePMC 全文（撤稿组 30/30 命中 PMCID、87% 可抽 mean±SD）；GRIM 需 (mean, n) 配对 → 本项目第一步做 **n 配对抽取**工程。

## 与国家工程对接（诚实、克制）
- 服务"重大疾病防治与创新药研发""高端医疗器械"的**上市后数据真实性/循证审评**；"健康中国"的证据质量。
- 边界：进入工程体系需前瞻性外部验证 + 监管协作，非本仓可独立完成。

## 拟投 venue（仅标注，不谈投稿流程）
方法学 *Research Synthesis Methods*；数据法证 *Meta-Psychology* / *Advances in Methods and Practices in Psychological Science*；医学 *JAMA Intern Med*(research letter 体量另议)。

## 当前进度
- v0.1：GRIM 算法实现 + 合成自检（合法/不可能均值）；真实 (mean,n) 配对判别力评估 = 下一步。
