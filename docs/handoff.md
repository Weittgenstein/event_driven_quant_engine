# 当前进度 · Phase 7 → Phase 8

Phase 7A–7G 已完成。请先核对 Git 状态与最新提交，并阅读[组合构建](allocation.md)、
[动态股票池](universe.md#daily-union-replay)和[组合对账与基准比较](comparison.md)。
运行 `.venv/bin/python examples/compare_portfolios.py` 可复现合成数据示例。
回测支持按日、周、月调仓和换手限制，动态回放需显式选择 `alignment="union"`。
尚未接入真实历史成分和退市结算数据。下一阶段为线性模型、树模型与滚动样本外预测。
继续遵守下文的测试、提交和时间边界约定。下文保留 Phase 6 交接时的历史状态。

---

# 新对话交接提示词 · Phase 6 → Phase 7

请在当前 WSL 项目中继续开发，用中文与我交流。我的目标是建设个人美股日频量化研究平台，把向量化多因子研究、预测模型、组合构建与事件驱动回测连接起来。下一项工作是 Phase 7，先从 7A 多因子评分开始，再推进到可复现的组合回测。若我在新对话里另有具体要求，以新要求为准。

## 接手先做什么

1. 在 `/home/linwei/projects/event_driven_quant_engine` 运行 `git status -sb` 和 `git log -5 --oneline`。交接时分支为 `main`，Phase 6 最后一次提交为 `15930fd`。后续状态以现场为准，保留已有修改。
2. 阅读 [README](../README.md)、[路线图](roadmap.md)、[股票池](universe.md)、[因子](factors.md)、[研究评估](research.md)。查阅 [扩展接口](migration.md) 和对应源码，再确定实现细节。
3. 使用项目的 `.venv/bin/python`。先跑相关测试，完成重要改动后补测试与文档，检查差异和 `git diff --check`。**每次重要更新验证通过后，及时执行本地 git commit**，只暂存相关文件。汇报提交哈希、测试结果和仍未验证的部分。没有额外指示时不推送远程。
4. 以小步、可运行的实现推进。保留买入持有、双均线策略和现有 CLI 的兼容性。不要提交凭据、真实行情、数据库备份、缓存或生成的研究报告。

## 已完成的基础

- Phase 1–4 已实现事件驱动回测、PostgreSQL 存储、Tiingo 下载与增量补采、日历质量检查、分红拆股存储和记账。详见 [数据库指南](datasets.md) 与 [Tiingo 指南](tiingo.md)。含公司行为的快照使用 `export --include-actions`。当前不需要真实 API 或正式研究库即可开发和验证。
- Phase 5 已实现 `MarketPanel`、`UniverseChange`、30 个量价因子、21 个算子、预处理、Parquet 缓存和历史前缀审计。入口为 `src/quant_engine/universe/` 与 `src/quant_engine/factors/`。因子结果是以 `(datetime, symbol)` 为索引的 DataFrame。原始矩阵按日期和股票排列。
- Phase 6 已实现 `src/quant_engine/research/`。包括未来收益标签、IC、Rank IC、ICIR、分组价差、换手、相关性筛选、剔除跨界标签的训练/验证/测试划分及 HTML 报告。筛选仅使用训练期。保留的因子只通过了冗余检查，尚未证明预测能力。
- 上一次完整回归为 **223 项通过**，包含独立临时 PostgreSQL 16 实例上的集成测试。没有隔离数据库配置时，默认测试会跳过 PostgreSQL 用例。只允许将集成测试指向独立的、可丢弃的 `quant_test_*` 数据库，详见 [测试指南](datasets.md#tests-and-current-limitations)。
- 研究示例使用 30 只合成股票、600 个工作日。此前 AAPL 对账使用公开样本及重建数据，未验证当前 WSL 环境中的 Tiingo 在线下载。历史成分股、退市收益、时点化行业及市值数据尚未接入。不要据此推断真实收益或实盘能力。

## Phase 7 最值得先解决的接口差异

- [面板](../src/quant_engine/universe/panel.py)按日期并集或指定日历维护研究数据。筛选使用当日收盘可见的 `eligible`。缺省成员资格从首次观测开始，真实历史股票池需要显式传入变更。当前 [回测数据源](../src/quant_engine/data.py) 使用交集或严格对齐。仅让策略读取动态面板仍无法解决回放丢日问题。
- [策略](../src/quant_engine/strategy.py)按成交和公司行为更新持仓。[组合](../src/quant_engine/portfolio.py)当前 LONG 不追加已有持仓，EXIT 全部卖出，SHORT 被拒绝。`strength` 调整固定下单数量。目标权重需要根据实际持仓计算差额，区分部分减仓和订单部分成交。
- [事件循环](../src/quant_engine/backtest.py)收盘发信号，[执行器](../src/quant_engine/execution.py)在后续开盘撮合。保持开盘前分红、拆股和撤单、资金冻结与释放、开盘跳空复核、手续费和滑点、期末撤单等约束。研究用当日完整成交量不能用于同日开盘成交判断。
- [未来标签](../src/quant_engine/research/labels.py)按 t+1 开盘到 t+1+h 开盘计算理论毛收益。严禁将其回流到因子或交易输入。调仓只能用当时可见的信息。若采用训练得到的因子方向或权重，必须在样本外评估前冻结。

## Phase 7 建议拆分与验收

以下是建议实现顺序。具体参数和接口仍可根据代码及我的新要求调整。

| 阶段 | 交付与验证重点 |
|---|---|
| 7A | 在 `src/quant_engine/allocation/` 实现多因子合成。先支持等权和显式有符号权重，明确定义标准化、缺失因子、最少有效因子数及权重归一化。验证未来行情变化不会改写历史评分。 |
| 7B | Top-K 多头组合与目标权重。处理并列、候选不足、空池、现金留存和单股权重上限。 |
| 7C | 把目标权重转换为差额订单。区分未指定与明确清仓，处理手数、费用、持仓和未成交订单。 |
| 7D | 支持加仓、部分减仓、先卖后买。验证卖单失败或跳空时不会超用现金，保留订单状态记录。 |
| 7E | 支持动态股票池回放。区分退出候选池、缺行情、停牌和退市，明确既有持仓的估值与退出规则。缺失价格不得制造成交。 |
| 7F | 按交易日历定期调仓，加入换手上限，区分目标与实际成交换手。 |
| 7G | 将评分、权重、订单、成交、净值串起来，与同区间、同成本口径的基准比较。提供可运行示例和对账测试。 |

## 可直接运行的检查

从项目根目录运行。后两个示例默认使用合成数据，输出位于 Git 忽略的 `outputs/` 和 `market_data/` 中。

```bash
.venv/bin/python -m pytest -q
.venv/bin/python examples/run_factors.py --rank
.venv/bin/python examples/evaluate_factors.py
```

若环境需要重新安装依赖，使用 `.venv/bin/python -m pip install -e ".[research,database,test]"`。本次交接没有开始写 Phase 7 的业务代码。Phase 8 再接入线性模型、树模型和滚动训练。
