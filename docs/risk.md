# Phase 10 组合风险与权重优化

## 10A 收益矩阵和协方差

```python
from quant_engine.risk import estimate_risk
risk = estimate_risk(panel, as_of=day, window=60, minimum=40, half_life=20,
                     shrinkage=.1, periods=252)
print(risk.coverage, risk.effective_samples)
```

复用 MarketPanel 的分红拆股日收益，仅使用截至信号收盘的最近 window 个会话。
symbols 可指定候选顺序。先剔除当日不合格或观测不足的股票，再取其余股票共同有效的日期。
缺失不补零，共同样本不足则报错。历史只要求存在可计算的价格收益，允许入池前的价格。
默认等权，可设按交易会话衰减的半衰期。归一化权重 p 下，以 1−Σp² 修正加权协方差，
有效样本数为 1/Σp²。按 periods 年化后向对角矩阵收缩，0 保留样本协方差，1 消除相关项。
