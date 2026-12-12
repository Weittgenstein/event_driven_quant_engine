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

## 10B 风险暴露与分解

`attribute(covariance, weights, exposures=loadings, benchmark=reference)` 使用与矩阵轴
同序的股票权重 Series。现金为剩余权重，假设现金波动为零。可选 loadings 为逐股行业哑变量、
风格等当时已知的暴露矩阵，组合暴露为各列的持仓加权和。可选参考组合用于计算事前年化跟踪
误差和相对该组合的 beta。单股边际波动为 (Σw)ᵢ / σ，乘以权重得到波动贡献，允许为负，
加总等于组合波动 σ。零波动时贡献为零，边际值与贡献占比未定义。

## 10C–10D 权重优化

使用项目可选依赖 `.[risk]` 或 `.[ml]`。优化器用 SciPy SLSQP。

```python
from quant_engine.risk.optimizer import Limits, optimize
limits = Limits(budget=.9, max_weight=.3)
weights = optimize(risk.covariance, method="min_variance", limits=limits)
```

- min_variance 最小化年化方差，允许半正定矩阵。
- risk_parity 最小化组合波动的对数减个股权重的平均对数，需要正定协方差。
  自由内点解等分风险贡献，约束绑定时贡献可能不同。
- mean_variance 接收同序年化预期收益 Series 作为 expected，最大化预期收益减去
  risk_aversion × 年化方差 / 2。风险厌恶系数须为正。

仅做多，权重合计固定为 budget。预算和单股上限无法同时满足时拒绝出单。
