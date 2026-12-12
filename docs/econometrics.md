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

## 面板与已成熟标签

```python
from quant_engine.econometrics import factor_regression, panel_regression

# dataset 来自 quant_engine.ml.build_dataset，cutoff 为收盘会话标签
fit = factor_regression(dataset, horizon=5, as_of=cutoff, lags=10)
print(fit.diagnostics["last_maturity"])
```

- factor_regression 复用 [Dataset.samples](ml.md)，只取 train 分区。遵守原有清除跨界、
  隔离期和多期限共同成熟规则。默认双向固定效应及 Driscoll–Kraay 标准误。
  分区内有效样本首尾之间缺失整日时拒绝按压缩后的行序做时间推断。
- 通用入口 panel_regression(y, x) 要求按 UTC 零点交易会话排序的 (datetime, symbol)
  唯一索引。支持非平衡面板。effects 可取 pooled、entity、time、both、random。
  输入无需截距。固定效应只报告斜率，拟合值包含吸收项。执行双向吸收前检查观测图连通性。
  random 是随机截距模型，要求个体效应与解释变量不相关，返回以固定部分计算的边际拟合值。
  各模型 R² 是 [linearmodels](https://bashtage.github.io/linearmodels/panel/panel/linearmodels.panel.model.PanelOLS.html)
  拟合变换后的口径，不能直接横比。
- cov 可取 classical、HC1、entity 或 time 单向聚类、two_way 双向聚类、kernel。
  计入被吸收效应自由度并对聚类作组数修正。kernel 按日期汇总得分后做 Bartlett HAC，
  带宽默认 h−1，适于长时间维度。h>1 时仅允许 kernel、entity 和 two_way。
  双向聚类不能覆盖不同股票跨日期的所有相关性。不得把同一天的多只股票视作连续时间序列。
- 回归是样本内估计。拟合值包含估计样本的信息，不能直接当作可交易信号。

## 时间序列与波动率

```python
from quant_engine.econometrics import (
    autoregression, cointegration, time_diagnostics, rolling_variance, volatility,
)

print(time_diagnostics(returns, lags=5, as_of=cutoff))
var = autoregression(series_frame, lags=2, steps=5, as_of=cutoff)
print(var.stable, var.forecasts)
pair = cointegration(log_price_a, log_price_b, lags=1, as_of=cutoff)
garch = volatility(returns, steps=5, as_of=cutoff)
path = rolling_variance(returns, model="ewma", window=252, min_history=126, steps=5)
```

- 保持完整、严格升序的观察时间索引，每行代表一个周期。as_of 截至指定的实际观测点，
  不传时用全部输入。通用接口无法猜测缺失的节假日或会话，应先用 MarketPanel 或完整日历核对。
- time_diagnostics 返回 ADF（单位根）、KPSS（水平平稳）、Ljung–Box（无自相关）与
  ARCH LM（无 ARCH 效应）的原假设及 p 值。前两者含截距，给定固定滞后阶数。
  KPSS 的 p_at_bound 表示超出查表范围。不可将未拒绝原假设解读为证明。
- 单列 Series 估计 AR，多列 DataFrame 逐方程估计简化式 VAR。输出创新协方差、
  伴随矩阵谱半径和从 1 开始的递归预测，不伪造未来交易日期。检查 stable 后再解释长期结果。
  Engle–Granger 假设输入为 I(1) 水平序列，包含常数项，使用协整检验的临界值。
  spread 使用整段拟合参数，策略使用前需在每个历史时点重新估计。
- volatility 输入为小数收益，零均值。EWMA 以首期平方收益初始化，默认衰减 .94。
  [Gaussian GARCH(1,1)](https://arch.readthedocs.io/en/latest/univariate/forecasting.html)
  在前缀内归一化再还原单位，至少 50 行，优化失败直接报错。长期解释需检查 alpha + beta < 1。
  conditional_variance 为拟合期内每期方差，forecasts 为未来各期条件方差，
  integrated_variance 为这些方差之和，均未年化。整段估计的历史条件方差不能当作逐日样本外预测。
  rolling_variance 每个收盘重新估计，window=None 表示扩展窗，最后一行也可没有未来标签。

## 预测评价与区间

`diebold_mariano(actual, first, second, horizon=5, sessions=dates)` 只接受已成熟且键完全
匹配的样本外实际值和两组预测，调用方必须固定模型、预测起点和共同可评估区间。
面板必须提供评估日期，日内等权汇总、日期等权。loss 可取 squared 或 absolute。
difference 为第一个模型减第二个模型的平均损失，负数表示第一个损失更小。
用 Bartlett 长期方差和双侧渐近正态参考分布，默认带宽 h−1，拒绝零差异方差。
[DM 的适用边界](https://www.nber.org/papers/w18391)包括损失差序列的平稳性等条件，
嵌套模型及反复调参后的显著性需要单独处理。
`block_mean_interval(values, block=10, draws=2000, seed=42)` 对单序列均值做循环分块
百分位 bootstrap，显式选块长并进行敏感性分析。
