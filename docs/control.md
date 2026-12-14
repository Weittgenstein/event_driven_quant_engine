# 个人投资者的随机控制基准

## 17A

`quant_engine.control.Market` 使用年化短率、真实测度 P 下的算术漂移和瞬时收益协方差。
正定约束使风险方向可识别。资产顺序固定，价格路径外生，资金按同一短率连续计息。

`simulate(market, wealth, initial_prices, intervals, policy, limits=Limits())` 从现金开始。
策略只收到本次收盘的不可变 `Observation`。下一次开盘先按旧份额重估，再复核
`Control(weights, withdrawal)`，扣除固定金额后按剩余财富配置，最后用交易差额记现金。
默认多头、无融资、总敞口至多 1。非法决定、跳空后无法提款或破产均中止路径。
每条 `Settlement` 保留观察、请求、开盘交易前后与收盘账户。

这里允许碎股，无费用和外部收入。完整事件引擎的成交和拒单归因留给 17H。

## 17B

`Preferences(gamma, rho, bequest, psi=None)` 采用正消费流量和正遗赠乘数 b。
设 q = 1−γ，p = 1−1/ψ，终值为 (bW)^q/q。年化主观贴现率 ρ > 0 独立于短率。
`psi=None` 按时间可加 CRRA 直接积分。指定 ψ 采用
[Epstein–Zin](https://people.bu.edu/lepstein/files-research/EZ1989.pdf) 的风险与跨期替代分离，
本项目的时间归一化如下。d = exp(−ρΔt)，常数流量权重为 (1−d)/ρ。

`step(c, dt, continuation, probabilities)` 先对下一期效用 V 取期望，
再返回 [c^p(1−d)/ρ + d(q E[V])^(p/q)]^(q/p)/q。
[连续时间递归效用](https://people.bu.edu/lepstein/files-research/SDU1992.pdf)
对应的 `aggregator` 给出 f = (qV/p)[c^p(qV)^(−p/q)−ρ] 和固定 c 时的偏导 f_V。
当 ψ = 1/γ 时，f = c^q/q − ρV。γ 或 ψ 在 1 的相对误差 1e−9 内显式拒绝。
17A 的现金提款须先按模型时间换算为流量才能用于该目标。

## 17C

在无约束、连续交易、常投资机会下，令 x = μ−r𝟙，
π = Σ⁻¹x/γ，R = r + xᵀπ/2，g = (ψ−1)R − ψρ。把
V = W^q B(τ)^[q/(ψ−1)]/q 代入 HJB，剩余期限 τ 上满足
B′ = 1 + gB，B(0) = b^(ψ−1)。因此最优年消费 c = W/B，
B = exp(gτ) B(0) + expm1(gτ)/g，g 为零时最后一项取 τ。
到期只兑现遗赠，返回的控制为到期前左极限。

```python
from quant_engine.control import Market, Preferences, merton

market = Market(.02, [.10], [[.04]])
pref = Preferences(gamma=2, rho=.04, bequest=.04)
result = merton(market, pref, remaining=2, wealth=100)
monthly_target = result.target(1/12)
```

`target` 把此刻的消费流量固定一段时间并折成期初提款。17A 仍会单独检查敞口和支付能力。
离散提款、持仓漂移和交易延迟均会改变连续时间解的实际表现。

## 17D

安装 `.[pricing]` 后运行 `.venv/bin/python examples/portfolio_control.py`，保存
收敛表、单位财富策略曲线和参数版本。Python 接口为
`solve_hjb(market, pref, horizon=2, wealth_bounds=(.4, 2.5), nodes=161, steps=256)`。
第 0 行是到期终值，剩余期限逐行增加。两个外节点只有价值，策略在内点计算。

在 x = log W 上用中心差分，风险承受比例为 Vₓ/(Vₓ−Vₓₓ)，年消费满足
f_c = Vₓ/W。每次更新策略后用 16A 的生成元计算非线性残差，按包络定理
固定当次策略，用 [SciPy 带状求解](https://docs.scipy.org/doc/scipy/reference/generated/scipy.linalg.solve_banded.html)
更新隐式 Euler 方程。两端用相邻值乘 exp(±qh) 消去边界，仅适用于齐次问题。
要求年化残差的 |误差/V| 最大值 ≤ 1e−9。若中心格式产生负跳转率，必须加密
空间网格或换离散格式。当前实现要求有效扩散足够强，纯漂移场景不在基准范围内。

两资产、两年、γ=2、b=.04、ψ=.75 时，固定 161 节点，时间步数从 32 增到 256，
价值最大相对误差从 4.36% 降至 0.528%，消费从 1.06% 降至 0.133%。
固定 256 步，空间节点从 41 增到 161，权重最大绝对误差从 9.97e−5 降至 6.24e−6 以内。
迭代残差很小仍可能存在明显的时间离散误差。

## 17E

`solve_opportunity` 在一项风险资产上增加与资产冲击相关的可观测预测变量。
令 dx = −κx dt + η dZ，资产的瞬时 Sharpe 比率 λ(x) = (μ−r)/σ + loading·x，
corr(dZ,dW)=ϱ。采用 [17B](#17b) 的同一归一化。令 V=W^q exp(qu)/q，
u(0,x)=log b，最优消费率 m=exp((1−ψ)u)。投资比例分两项返回。

- `myopic` = λ/(γσ)，只用当前投资机会。
- `hedging` = qϱη uₓ/(γσ)，由状态冲击与财富冲击的协方差产生。

剩余期限上 u 的导数为 r + (m−ψρ)/(ψ−1) − κx uₓ +
η²(uₓₓ + q uₓ²)/2 + (λ + qϱη uₓ)²/(2γ)。在有限区间两端设反射边界，
中心差分后用 SciPy BDF 积分，要求 η>0 且 η² ≥ κ·bound·Δx。
返回矩阵第 0 行为到期，最后一行为初始策略。反射截断会影响边缘策略。

```python
from quant_engine.control import Market, Preferences, solve_opportunity

s = solve_opportunity(Market(.02, [.08], [[.04]]), Preferences(2, .04, .04),
                      horizon=2, loading=.12, reversion=.7, volatility=.8, correlation=-.6)
```

在 x=0 时，短视仓位为 .75。81、161、321 节点上对冲仓位分别为
.021267253、.021267260、.021267262。相关性为零时对冲项为零；
loading=0 时全部节点恢复 17C 的权重和消费率。

## 17F

`solve_costs(risky_gross, probabilities, safe_gross=1, gamma=2, periods=4, cost=.01)`
求单风险资产、独立同分布离散总回报下的终值 CRRA 问题。无中途消费，最后按市值
计量，期末不强制清仓。只做多。交易后风险比例在零和上限之间，上限为
`Limits.max_gross` 与 1 加允许融资比例的较小者。融资需要 `Limits(borrow=True)`
及正 `borrowing_limit` 同时给出。所有可能回报下须能偿付。

若交易前风险比例为 x，目标为 y，单边费率为 k，则交易后财富比例为
(1±kx)/(1±ky)，买入取正号，卖出取负号。逆推每一期，分别最大化下一期
确定性等价除以 1±ky，得到买卖边界。区间内保持原仓，区间外只交易到边界。
`bands[-1].execute(wealth, weight)` 返回第一期目标、交易额、费用和剩余现金。
`equivalents` 是单位财富的终值确定性等价，行按剩余期数 1 至 T 排列。

等概率总回报 (.8, 1.3)、安全回报 1、γ=2、四期下，k=.01 得 [.36342, .46488]。
相同约束下 k=1e−6 得 [.412406, .412424]，零成本解 .412415 与独立 Euler 求根吻合。
比较时固定离散回报和终值目标，避免混入 17C 的连续消费与交易频率差异。

## 17G

`solve_income` 用一至五期四叉情景树研究[劳动收入与组合选择](https://academic.oup.com/rfs/article-abstract/18/2/491/1599892)。
每期先按当前可见历史确定持仓，再实现资产回报并收到不可交易劳动收入。
每个节点只有一个决策，各子节点共享。低低、低高、高低、高高四分支概率为
(1+ρ, 1−ρ, 1−ρ, 1+ρ)/4。ρ 是标准化回报冲击与收入冲击的相关系数。
收入为逐期给定均值乘 1±income_risk，跨期冲击独立。禁止卖空与杠杆。

到期用金融财富偿付固定负债。给定正 `floor`，在该水平以下用 CRRA 的切线
延伸效用，以便对违约状态赋有限值。该设定会影响最优头寸，缺口仍按实际负债计量。
L-BFGS-B 在所有历史节点联合优化，反向传播边际效用，归一化目标的投影梯度上限
1e−6。返回逐层条件策略、财富、终端质量、盈余、缺口概率和无条件平均缺口。

```python
from quant_engine.control import solve_income

s = solve_income([.8, 1.3], safe_gross=1., wealth=100., income=[10., 10.],
                 income_risk=.6, correlation=.8, liability=111., gamma=2., floor=5.)
```

此例将 ρ 设为 −.8、0、.8，初始配置依次为 .2555、.0885、0，缺口概率为
.0475、.1875、.25，平均缺口为 .186、.799、.75。概率与损失规模需分别报告。
移除收入与负债且不触及切线区间时，逐节点恢复 17F 的零成本基准。
