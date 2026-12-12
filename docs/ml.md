# Phase 8A 机器学习数据集

## 收盘预测输入

```python
from quant_engine.factors import FactorEngine
from quant_engine.ml import FeatureSpec

engine = FactorEngine(panel)
spec = FeatureSpec(("MOM_20", "VOL_20", "REV_5"), scale="rank")
today = spec.predict_input(engine, as_of=panel.sessions[-1])
```

沿用 [MarketPanel](universe.md) 的 UTC 零点会话和股票顺序。只接受面板内的日期。
预测只计算截至指定收盘的因子，返回保留双层索引 `(datetime, symbol)` 的特征表。
空池或预热不足可返回空表。不要根据未来成交、标签或训练分区筛选预测候选。

训练和预测共用同一个特征配置。列顺序由注册因子清单确定，默认保留原值。
可选 `rank` 或 `zscore` 复用逐日截面预处理，先排除当日不合格股票，
每列按当日可用值变换，再剔除任一特征缺失的行。无穷值报错。
自定义因子须使用当时可得的数据，并按[因子指南](factors.md)做历史前缀审计。
