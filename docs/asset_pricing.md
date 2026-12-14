# Phase 12 · 实证资产定价

接口位于 `quant_engine.asset_pricing`，复用 [Phase 11](econometrics.md) 的推断工具。
在项目根目录执行 `.venv/bin/python -m pip install -e ".[econometrics]"`。

[Phase 24](empirical_pricing.md) 将两步估计用于月度组合，核对年度参考与 SMB、HML，
再在共同留出的行业和月份上比较定价误差。

## 运行离线研究

```bash
.venv/bin/python examples/asset_pricing.py
.venv/bin/python examples/asset_pricing.py --window 126 --lags 5 --as-of 2022-06-30
.venv/bin/python examples/asset_pricing.py --snapshot "$SNAPSHOT" \
    --benchmark AAPL --holdout AMZN --cash-return 0 --moments-only
```

默认合成 1,200 个工作日、16 只资产和两个可交易因子，种子为 1201。因子实现值等于
长期风险价格、上期状态乘以给定斜率、独立冲击之和。个股收益由固定 β 和独立噪声生成。
默认用前 70% 的收益日期训练，最后四只资产全程不参与风险价格、张成或 SDF 估计。
--train-end 指定训练末日，--as-of 限制评估末日，均须为实际会话。默认训练边界按
原始完整日历计算，缩短评估期不会重新切分。--window 默认 126 期，--lags 默认 5。

命令在 --output-dir（默认 outputs/asset_pricing）下新建目录并打印 summary.json 路径。
用 training_betas.csv、cross_sections.csv、coefficients.csv 和 risk_price_inference.csv
复核两步估计。conditional.csv 报告状态回归，forecasts.csv 同时记录形成日、实现日、
留出标记和预测。pricing_summary.csv 汇总两种误差。spanning.csv、sdf_parameters.csv、
sdf_weight.csv、euler_products.csv 和 euler_errors.csv 用于核对矩条件。
Python 入口为 `quant_engine.asset_pricing.study.run_study` 和 `save_study`。
组合研究要求可交易因子，单独调用两步回归或 SDF 时可传非交易因子。

快照模式还需安装 `.[research]` 并传入[本地行情目录](real_data.md)。
--benchmark 列出作为因子的股票，--holdout 列出留出股票，其余股票进入训练。
通过 MarketPanel 读取含公司行为的收盘收益，所有股票都减去 --cash-return 指定的
**每期固定现金收益**。研究实际融资成本时请在 Python 中预先扣除对齐的同期收益。
--moments-only（API 中 window=None）只做张成和 SDF 研究。

2026-12-13 的默认合成研究中，两个长期价格真值为每期 10 和 −5 个基点，
714 个截面估计的均值为 7.95 和 −5.71 个基点。在 360 个后续日期和四只留出资产上，
无条件、条件模型的定价误差均方根分别为 6.63 和 4.64 个基点。无噪声的
[独立验收样本](../tests/test_asset_pricing.py)可精确恢复预设价格。

同日用三股 Tiingo 离线快照运行上面的第三条命令。526 个训练收益观测截至
2024-02-07，其后 226 个观测截至 2024-12-31。以 AAPL 作基准、MSFT 训练、AMZN 留出，
零现金收益仅为流程验证假设。SDF 恰好识别，J 检验留空。训练仅剩一只股票，
无法估计含截距的截面回归。样本有幸存者选择，合成和离线结果都不能证明市场表现。

## 样本与时钟

- excess_returns 与 factor_returns 分别为日期 × 资产的单期超额收益和日期 × 因子的已实现值。
  均用小数，索引为严格递增的 UTC 零点会话，行日期为收益区间的终点。输入前先在同一
  持有期、币种、现金流及融资口径下对齐。零成本多空收益无需再次减去无风险收益。
- 本阶段使用预先指定的平衡样本。列名必须唯一且非空，因子及状态保留 const 给截距。
  as_of 是最后一个已观测会话，省略时使用全部输入。窗口内缺值、日期错位或秩不足
  直接报错。若各输入同时缺少同一天，需要调用方用完整交易日历发现。
  避免事后按数据完整性筛选股票。留出资产也不能参与因子或状态变量的构造。
- 个股特征、因子实现值、时序载荷 β 和截面风险价格 λ 是不同对象。例如 MOM_20
  是特征。若要研究动量组合，需先按可得特征构造持仓，再传入组合实现收益。
  本模块不生成订单。收盘到收盘的统计关系不能直接充当下一开盘成交的回测收益。

## 两步回归

```python
from quant_engine.asset_pricing import fama_macbeth, evaluate_pricing

fit = fama_macbeth(train_returns, factor_returns, window=126, as_of=cutoff, lags=5)
print(fit.exposures.windows.tail(), fit.risk_prices.tail(), fit.inference)

result = evaluate_pricing(excess_returns, factor_returns, train_end=cutoff,
                          holdout=["G", "H"], window=126, states=states, lags=5)
print(result.summary)
```

采用 [Fama–MacBeth](https://www.journals.uchicago.edu/doi/pdfplus/10.1086/260061)
的逐期截面思路。每期按以下次序估计。

1. 在收盘 s，用截至 s 的固定长度窗口将各资产超额收益回归于常数和同期因子。
   `rolling_exposures` 以形成日 s 和资产为键，保留最后一个没有后续收益的形成日。
   返回 betas、时序 alphas 和窗口起止、样本量、条件数。第一步始终包含截距。
2. 在下一会话 t，用 s 的 β 对 t 的资产超额收益做等权截面 OLS。
   `fama_macbeth` 只返回已有下一期结果的窗口。coefficients 含可选的零 β 截距
   （可用 intercept=False 约束为零），risk_prices 仅含斜率。residuals 为同期截面残差。
   第一步的 alpha 不加进第二步。diagnostics 记录形成日和截面条件数。
3. 对各系数时间序列分别做只有常数项的 OLS，日期等权，沿用 Bartlett HAC、自由度
   修正和 t 参考区间。lags 默认为 0，滚动估计可能需要更宽的带宽。常数序列的推断留空。
   这是对已估计系数序列的推断，未做 Shanken 修正，不能消除估计 β 的测量误差和弱识别。

## 留出评估与条件风险价格

`evaluate_pricing` 在 train_end（含）之前用非留出资产估计价格。此后冻结训练均值和
可选的条件模型参数。每个预测起点用当时可得的历史更新所有资产的 β，包括留出资产自身
的历史。传入日期 × 状态的 states 时，逐个将训练期截面系数回归于前一会话收盘的状态
和常数，使用同一 HAC 带宽。调用方须按实际发布时间和可得版本构造状态。
[条件模型背景](https://www.nber.org/papers/w9441)讨论滞后信息集的作用。

prices 和 forecasts 的索引日期为目标收益实现日。预测值等于形成日 β 乘以预测风险价格，
再加可选截距。pricing_errors 对每只资产计算实际减预测的时间均值及其 HAC 统计量。
summary 按模型和 held_out 分组。False 只留出日期，True 同时留出资产和日期。
rms_pricing_error 对各资产的平均误差取均方根，return_rmse 则对全部逐期误差取均方根。
后者包含不可预测的冲击。区间以已冻结的训练模型为条件，不涵盖模型筛选不确定性。

## 因子张成

`factor_spanning(candidates, benchmarks, as_of=cutoff, lags=5)` 要求两组列名不重叠的
可交易超额收益。在允许无约束借贷、卖空且有共同无风险资产的设定下，将每个候选收益
回归于基准收益和常数。alphas 给出单方程的 HAC 推断，joint_test 对全部截距为零做
渐近 Wald 检验。covariance 按期联合计算各截距影响函数的 Bartlett 协方差，
保留跨方程相关性，使用与单方程相同的自由度修正。完全复制和奇异协方差拒绝推断。
这项[联合截距检验](https://www.sciencedirect.com/science/article/abs/pii/S0927539810000162)
针对上述融资设定下的均值方差机会集。无风险资产缺失、存在交易约束或因子不可交易时
不能照搬。未拒绝零截距也不能证明候选收益可由基准逐期复制。

## 线性 SDF

```python
from quant_engine.asset_pricing import linear_sdf

model = linear_sdf(train_returns, train_factors, lags=5)
print(model.fit.params, model.risk_prices, model.fit.j_test)
products = model.evaluate(later_returns, later_factors)
print(products.mean())
```

以超额收益 R 的 Euler 条件 E[m R] = 0 估计
[中心化线性定价核](https://repository.essex.ac.uk/17025/1/GDP_News.pdf)。
超额收益不能识别核的尺度，约束训练均值为 1，令 m = 1 − (f − μ)′b。
fit.params 给出 b，risk_prices 给出因子协方差（分母 T）乘 b。pricing_errors 是训练期
各资产的平均 m R。报告负值频率，线性形式不保证正性或无套利，不能直接当成 Q 概率。

估计 μ 会改变影响函数。用 R − (R − R̄)(f − f̄)′b 作为
[线性 GMM](econometrics.md#线性-gmm) 的逐期矩。它与原始 m R 的样本均值相同，
多出的 R̄(f − f̄)′b 进入长期协方差和最优权重。fit.moments 为调整后的序列。
evaluate 只接受训练后日期，冻结 f̄ 和 b，返回逐期原始 m R，可换用留出资产。
这些乘积需要同期实现值，适于事后评价。不能把训练期的整段估计当作历史可交易信号。
