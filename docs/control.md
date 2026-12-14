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
pref = Preferences(gamma=2, rho=.04, bequest=25)
result = merton(market, pref, remaining=2, wealth=100)
monthly_target = result.target(1/12)
```

`target` 把此刻的消费流量固定一段时间并折成期初提款。17A 仍会单独检查敞口和支付能力。
离散提款、持仓漂移和交易延迟均会改变连续时间解的实际表现。
