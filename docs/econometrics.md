# Phase 11 · 计量经济学

在项目根目录执行 `.venv/bin/python -m pip install -e ".[econometrics]"`。
本模块只做研究，依赖 statsmodels、linearmodels、arch 和 SciPy。基础股票回放无需这些依赖。
以下接口位于 `quant_engine.econometrics`。研究者负责样本选择、数据可得性与识别假设。

## 线性回归与统计推断

```python
from quant_engine.econometrics import ols

fit = ols(y, x, cov="hac", horizon=5, lags=10)
print(fit.table(confidence=.95))
print(fit.diagnostics)
```

y 为 Series，x 为具名 DataFrame，行键唯一且顺序完全相同。默认添加 const，
拒绝缺失、非有限、完全共线、无剩余自由度和精确拟合。截距模型可给空列 x 估计均值。
报告含条件数、秩、最大杠杆、拟合优度、Jarque–Bera 和适用时的 Koenker 版 Breusch–Pagan、
Durbin–Watson。只有顺序代表时间时才解释 DW。检验按原假设和适用条件分别解读。

| cov | 估计口径 |
| --- | --- |
| classical | 同方差，残差平方和除以 n−k |
| HC0、HC1、HC2、HC3 | 异方差稳健，分别使用原始、自由度、杠杆或平方杠杆修正 |
| hac | 单序列 Bartlett 核，乘 n/(n−k)，带宽至少 h−1 |
| cluster | clusters 传一列或两列对齐的组标识。逐项使用 CR1，双向聚类按两维相加再减去交集 |

HAC 按输入行序计算，必须提供连续的观察会话，不得删掉中间缺失日压缩时间。
h−1 只覆盖机械重叠，其他自相关可要求更长带宽。协方差计算采用
[statsmodels 稳健推断](https://www.statsmodels.org/stable/generated/statsmodels.regression.linear_model.RegressionResults.get_robustcov_results.html)。
系数表使用残差自由度的 t 参考分布，聚类时改用最少组数减一。稳健区间为近似值，
组数少时推断尤其脆弱。双向聚类可能产生非半正定矩阵，检查 indefinite，
非正方差的标准误留空。fit.wald(R, values) 检验线性约束，R 列与系数同序，
values 默认零，返回渐近卡方统计量。奇异或非正定的约束协方差拒绝检验。
