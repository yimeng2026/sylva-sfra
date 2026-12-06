# MCIA ↔ SFRA 跨层方法学互证

`sylva-sfra` 用**可证伪协议**审计确定性统计法证（GRIM/statcheck）在真实撤稿 vs 正常 RCT 上
**到底有没有判别力、假阳多高、能不能用**（RQ-F1/F2/F3，KILL：匹配随机零模型 + 配对 bootstrap + BH + 基率 PPV）。

姊妹仓 `sylva-ctia` 已并入 **MCIA（营销主张/器械层）**，`evidence-schema` main 有 5 例 registry。
三者共享**同一方法论内核**，本文说明为何它们是"合流"而非"重复"。

## 同内核，不同层

| 内核纪律 | SFRA（统计法证层） | CTIA（试验层） | MCIA（主张层） |
|---|---|---|---|
| 匹配随机零模型 | GRIM flag vs 随机基线 | CARMA/RIA 融合信号 vs 随机 | 宣称 vs 一手锚点/基率 |
| KILL 预注册 | AUC95%下界≤0.5→降级"无判别力" | 阈值/PPV 预算 | **必然失败句**：无注册证/RCT→不成立 |
| 基率感知 PPV | 正常组假阳率 | within-journal AUC=0.672,p=0.0003 | ">99%/"90%治愈"丢基率即判 OVERCLAIM |
| 自我否证 | 方向错误→不可用 | 全文 CARMA flag 无判别力(如实标注) | 真产品被**放行**、只抓越界 |

## 关键互补（MCIA 对 SFRA 的外部效度贡献）
- SFRA 的教训"**臆造的统计信号不算数**"（CTIA 全文 CARMA flag 被判无判别力）→ MCIA 直接对"营销数字"作同类否证：把研究阶段机制（如 NK"广谱抗肿瘤"）偷换成收费临床疗效 = Indicator→Metric 越界，正是 SFRA 反对的"无基线信号"。
- MCIA 五例是 SFRA 纪律**走出试验/统计、进入监管-营销语境**的**外部worked example**：同一 KILL/基率/锚点逻辑，换到"产品是否获批 + 宣称是否越界"仍成立 → 支持方法论的**可迁移性**（而非过拟合到统计法证）。

## 边界（诚实）
- MCIA 判**结构锚点 + 概念越界**，不做产品安全有效性的临床评价，不替代同行评审/前瞻验证。
- "违规"定性以监管文件为准（仅 CAR-T 获批；818 号令；2015 取消三类准入），个案司法/行政以官方通报为准。
- registry 脊柱：`yimeng2026/evidence-schema` main（`registry/device109-skeleton.json` + docs 16–21）；本仓仅跨层互证。
