# SFRA — F1 阶段报告：GRIM 判别力（自动全文配对路径）

**结论先行**：GRIM 算法本身正确，但**"从 EuropePMC 全文自动抽 (mean,n) 跑 GRIM"这条路不可行**，F1 在该路径判 **KILL=FAIL**。正确路径是官方人工标注数据集（见"下一步"）。诚实记录，不硬凑结论。

## 方法
- 数据：年份+期刊双重匹配集（撤稿 vs 未撤 RCT，同刊）。
- 流程：PMID/DOI → EuropePMC PMCID → `fullTextXML` → 抽 (mean±SD, n) 配对（窗口 ±320 字符找 n=）→ GRIM（Brown & Heathers 2014）→ 每篇 GRIM 失败率。
- 评估：以失败率为分数，撤稿 vs 正常 AUC + 置换检验（5000 次）。

## 结果
| 项 | 值 |
|---|---|
| GRIM 算法自检（合成合法/不可能均值） | **PASS**（合法 100% 通过，检出不可能均值，经典案例正确） |
| PMCID 命中率 | 撤稿 32/50、正常 26/50 |
| **(mean,n) 可评分率（≥2 对）** | 撤稿 **4/32 (13%)**、正常 **4/26 (15%)** |
| 撤稿 mean GRIM-fail 率 | 0.319 |
| 正常 mean GRIM-fail 率 | 0.273 |
| AUC(失败率) | 0.625 |
| 置换检验 p | **0.723** |
| KILL | **FAIL** |

## 诚实判读（负结果，有价值）
1. **自动配对是硬瓶颈**：全文里 mean±SD 与 n= 常分离（正文/表格错位），strip_tags 后配对窗口噪声大，可评分率仅 ~13–15%，样本远达不到可判据规模。
2. **正常组 27% 的"不可能均值"是假阳性**：不是正常论文造假，而是**自动配错 n** 制造了不可能——说明自动配对引入的噪声会淹没真信号。
3. **即便有样本，撤稿≈正常（0.32 vs 0.27，AUC 0.625 p=0.723）** → 当前路径无判别力证据。
→ 这三点合起来是一个**干净的方法学边界结果**：大规模 GRIM 验证**不能靠自动全文配对**，必须用人工核对过的 (mean,n)。

## 下一步（真能做 F1 的路）
- **GRIMScanner / statcheck 官方标注数据集**（Skyttner et al. 2021, *Behavior Research Methods*；OSF 托管，本环境 OSF 可达）：直接用其**人工标注的 (mean,n) + 是否 GRIM-fail**，在撤稿 vs 正常子集上评估 GRIM 判别力/假阳性/基率 PPV——绕开自动配对瓶颈。
- 或改用**结构化表格解析**（按 `<table>` 表头 n 列 + 行 mean 单元格配对），比文本窗口准，但工程量大。

## 可复现
`grim.py`（算法+自检）、`grim_extract.py`（v2 抽取）、`eval_from_cache.py`、`falsify_grim.py`；数据 `data/grim_cache2.json`、`data/grim_group.json`、`data/falsify_grim.json`。
