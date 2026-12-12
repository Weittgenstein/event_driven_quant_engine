# Phase 11 · 计量经济学

在项目根目录执行 `.venv/bin/python -m pip install -e ".[econometrics]"`。
本模块只做研究，依赖 statsmodels、linearmodels、arch 和 SciPy。基础股票回放无需这些依赖。
以下接口位于 `quant_engine.econometrics`。研究者负责样本选择、数据可得性与识别假设。

## 运行一次完整的因子研究

```bash
.venv/bin/python examples/econometric_study.py --series-symbol DEMO00
.venv/bin/python examples/econometric_study.py --demo-statements --factors MOM_20 VOL_20 ROE_TTM
.venv/bin/python examples/econometric_study.py --snapshot "$SNAPSHOT" --series-symbol AAPL
```

默认复用固定种子 42 的 30 只股票、600 个工作日。SNAPSHOT 指向
[日频快照目录](real_data.md)，AAPL 应为其中的股票。真实财报可通过 --statements
传入正规化单季 CSV。训练与验证结束日默认取会话数的 60% 和 80% 处，
可用 --train-end 和 --validation-end 指定实际交易日。--horizon 默认 5，
--embargo 默认 2，--lags 可显式加宽稳健协方差带宽。

1. 复用 FactorEngine、FeatureSpec 和 build_dataset。只在训练截止日前计算训练样本。
   模型使用当日合格股票截面 z 分数。自定义因子须通过截至评估末日的逐日历史前缀审计。
2. 训练段分别做双向固定效应与混合回归，均用日期聚合的稳健协方差。
   前者估计控制个体与时间效应后的关系。后者冻结截距与斜率生成预测，不调用未来日期的固定效应。
3. 默认只在验证集评估，计算范围截止验证末日。冻结研究设定后可显式传 --evaluate test
   对同一训练模型评估测试集。评估期从隔离结束后开始，预测行由当日特征决定，
   保留未来不可交易和尾部未成熟行。只对同一分区内可评分的配对样本做日均平方损失比较。
   任何中间评估日没有有效配对时拒绝压缩时间。缺失标签仍可能导致选择偏差。
4. 默认基准是每次预测零收益。DM 结果描述本次冻结预测的损失差，不能作为筛选模型后
   证明策略有超额收益的依据。回归没有计入交易费用，也没有识别因果效应。

命令输出指向独立运行目录的 summary.json，包含数据来源、软件版本、样本边界、
回归诊断和损失比较。fixed.csv、pooled.csv 与对应的协方差文件供复算，
audit.csv 只覆盖训练段，predictions.csv 保留样本外预测和可评估收益。
可选 --series-symbol 从训练期第二个会话开始分析指定股票的连续日收益，生成
series_tests.csv、variance_paths.csv 和下一期 AR 预测。中间缺失时须先核查数据来源。
API 用户可导入 `quant_engine.econometrics.study.run_study` 和 `save_study`。
所有结果只在本地生成，不提交真实输入或研究产物。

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

## 识别与因果估计

[合成设计与独立对照](../tests/test_econometrics_causal.py)包含内生性、共同处理时点、
前置期和已知冲击路径。以下接口只估计给定设计，不自动认证识别条件。

```python
from quant_engine.econometrics import iv_2sls, difference_in_differences, local_projections

iv = iv_2sls(y, endogenous, instruments, controls=controls)
print(iv.regression.table(), iv.first_stage)
did = difference_in_differences(panel_y, treated_symbols, event_day)
event = difference_in_differences(panel_y, treated_symbols, event_day, dynamic=True)
irf = local_projections(series_y, shock, max_horizon=10, lags=2, as_of=cutoff)
```

- **2SLS**。endogenous、instruments 和可选 controls 均为具名 DataFrame。
  instruments 只给排除工具，程序自动加入截距和外生控制。协方差使用结构残差，
  支持 classical、HC1（默认）和 cluster。投影后秩不足拒绝估计。第一阶段报告 partial R²、
  Shea R²、联合检验和参考分布。稳健检验为 Wald 卡方，不能机械套用 F 阈值。
  满秩不保证强识别，工具相关性、外生性、排除限制仍需独立论证。弱工具下常规区间不可靠。
- **双重差分与动态事件研究**。输入完整平衡窗口内的面板结果和固定处理组 ID，其他单位
  必须从未接受处理。只支持单一共同生效会话及持续处理。默认个体与日期固定效应、个体聚类。
  dynamic=True 以事件前一会话为基期，逐期估计差异。需要平行趋势、无预期行为、
  无溢出以及合适的对照组。前置项不显著[不能证明平行趋势](https://pubs.aeaweb.org/doi/10.1257/aeri.20210236)。
- **[局部投影](https://www.aeaweb.org/articles?id=10.1257/0002828053828518)**。
  每个 h 单独将 y[t+h] 水平回归于 shock[t]、两者的 1 到 lags 阶滞后和可选的当期外生控制。
  截止后结果不可进入任何期限。默认 HAC 带宽为 h。统一指定时需不小于最大期限。
  报告逐点区间及各期可用样本数。因果解释要求冲击识别及控制集成立，切勿控制处理后的变量。
  不同于未来收益标签，这里的 h=0 表示同期响应。

## 线性 GMM

`linear_gmm(offset, loadings, lags=5, as_of=cutoff)` 估计 E[aₜ − Bₜ θ] = 0。
offset 为日期 × 矩条件的 a，loadings 是参数名到 B 各列的映射，值均与 offset 同形同序。
按实际可得的连续观测点提供数据。该接口只处理线性矩。带样本估计量的输入需另外计入
其估计误差，见 [中心化 SDF](asset_pricing.md#线性-sdf)。

第一步等权，第二步以第一步中心化矩的 Bartlett 长期协方差逆矩阵加权。
分母为期数 T，不作小样本修正。对加权设计做 QR 分解，令 D 为 B 的样本均值，
W 为第二步权重，A = (D′WD)⁻¹D′W。参数协方差为 A S₂ A′ / T，S₂ 在第二步参数处重算。
过度识别时 j_test 报告 T ḡ′Wḡ，原假设为全部总体矩条件成立，渐近卡方自由度为矩数减参数数。
恰好识别时为 None。参见 [Hansen (1982)](https://larspeterhansen.org/lph_research/large-sample-properties-of-generalized-method-of-moments-estimators/)。
要求矩数小于期数，拒绝秩不足和奇异权重。查看 diagnostics 中的条件数，
满秩不能排除弱识别。常规推断要求正确设定、足够强的识别和适用的时间序列极限定理。
