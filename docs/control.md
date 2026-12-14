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
