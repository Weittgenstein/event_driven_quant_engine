# 新对话交接提示词 · Phase 7 → Phase 8

请在 WSL 项目 `/home/linwei/projects/event_driven_quant_engine` 中继续开发，全程用中文与我交流。我的目标是建设个人美股日频量化研究平台，连接因子研究、预测模型、组合构建和事件驱动回测。Phase 1–7 已完成，**请从 Phase 8A 机器学习数据集构建开始**。先核对现场，再直接实现、测试、补文档和本地提交。若我在新对话里另有具体要求，以新要求为准。

## 接手与开发规范

1. 运行 `git status -sb` 和 `git log -5 --oneline`。更新这份交接文档前，分支为 `main`，工作区干净，领先本地记录的 `origin/main` 28 个提交。Phase 7G 最后一次功能提交为 `249f12d`。以现场为准，保留已有修改。
2. 阅读 [README](../README.md)、[路线图](roadmap.md)、[股票池](universe.md)、[因子](factors.md)、[研究评估](research.md)、[组合构建](allocation.md)、[基准比较与对账](comparison.md)。按需查阅[扩展接口](migration.md)、[数据库](datasets.md)和 [Tiingo](tiingo.md)。核对相应源码及测试。
3. 使用项目的 `.venv/bin/python`。先跑相关测试，再分步实现。每次重要功能或修改完成后，补测试和文档，检查差异，执行 `git diff --check` 和 `git diff --cached --check`。**验证通过后及时创建本地 Git commit**，只暂存相关文件。汇报提交哈希、测试结果、设计选择和未验证项。没有明确要求时不推送远程。
4. 保持买入持有、双均线、定期目标组合策略及原有 CLI 兼容。不要提交凭据、真实行情、数据库备份、缓存或生成报告。开发可使用合成数据，无需访问真实 API 或正式研究库。
5. 上次完整回归为 **305 项通过**，含独立临时 PostgreSQL 16 实例。默认未配置隔离库时会跳过 15 项数据库测试。集成测试只能使用独立、可丢弃的 `quant_test_*` 数据库，见[测试指南](datasets.md#tests-and-current-limitations)。

## 当前架构与关键约束

源码位于 `src/quant_engine/`，测试位于 `tests/`。时间使用 UTC，美股日频会话按 UTC 零点标记。

- **Phase 1–4** 已实现事件驱动回测、PostgreSQL 行情存储、Tiingo 增量采集、交易日历质量检查、分红及拆股记账。含公司行为的快照需用 `export --include-actions`。信号在收盘生成，后续开盘撮合。先处理公司行为和拆股撤单，再逐笔成交记账。
- **Phase 5** 的 `universe/MarketPanel` 与 `UniverseChange` 管理日期并集、历史成员、停复牌和退市状态。`factors/` 提供 30 个量价因子、21 个算子、预处理、Parquet 缓存和历史前缀审计。`FactorEngine.compute(..., eligible_only=False)` 返回以 `(datetime, symbol)` 为索引的完整因子表。截面预处理前应用当日收盘的 `eligible` 掩码。
- **Phase 6** 的 `research/` 提供未来收益标签、按时间划分样本、IC、Rank IC、分组、换手、冗余筛选和离线报告。重点读 [labels.py](../src/quant_engine/research/labels.py) 与 [study.py](../src/quant_engine/research/study.py)。训练期相关性筛选仅降低冗余，不能证明因子具有预测能力。
- **Phase 7A–7D** 的 `allocation/` 实现等权或有符号因子合成、Top-K 多头目标和差额订单。策略通过 `emit_targets` 提交批量目标。省略股票表示不下指令，显式零权重表示请求清仓。考虑手数、费用、资金冻结和待成交订单，先卖后买，开盘复核资金。支持部分减仓，订单仍按整单成交。
- **Phase 7E–7F** 的动态回放需显式使用 `alignment="union"`，可传入 `sessions` 与 `universe_changes`。缺失价格只能沿用最近收盘价估值，不能制造成交。当天完整成交量及当天收盘才获知的状态不能影响同日开盘。`PeriodicTargetStrategy` 支持日、周、月调仓。`max_turnover` 约束每批计划订单，实际成交可能因跳空偏离。
- **Phase 7G** 的 `comparison/` 提供 `run_comparison`、`reconcile`、`save_comparison`。多因子组合与全部合格股票等权基准共用区间、日历、频率、成本和约束。支持订单、成交、公司行为、持仓、现金及净值对账，导出中文离线 HTML 和明细。最近三次功能提交依次为 `89258d2`、`7c62c86`、`249f12d`。

## Phase 8A 建议交付与验收

以下是建议设计，接口和目录按现场代码确定。目前尚未实现预测模型，`pyproject.toml` 也未声明机器学习框架。8A 可先用 pandas 和 NumPy。

1. 构建可复用的数据集接口。以明确的特征列清单生成 `X`，独立保存标签 `y`、样本分区、日期与股票索引。校验重复键、错位、缺失、非有限值及股票池资格。保留完整交易日历，记录每个分区的样本数和剔除原因，支持按日期和股票追溯。
2. 复用 `forward_returns` 和 `chronological_split`。信号日 t 的特征只使用 t 收盘前已知的信息。h 期理论毛收益从 t+1 开盘计算至 t+1+h 开盘。按交易会话计算成熟日，剔除跨分区标签并支持 embargo。多期限共用分区时按最长持有期处理。同一天所有股票归属同一分区，禁止随机拆分。
3. 区分监督学习样本与推理输入。训练和评估需要已成熟的有效标签。最新交易日即使没有未来收益，也应能生成当日特征。不要按未来能否成交或标签是否缺失筛选历史预测候选。标签不得进入特征、行情、评分或交易输入。
4. 逐日截面变换只使用当日合格股票。跨日期拟合的缺失值填充、缩放、特征筛选等参数只能从训练期学习，再冻结用于验证和测试。滚动训练时还要按当时已成熟的标签限制训练样本。
5. 补充手算和防泄漏测试，覆盖日期与股票错位、空池、缺行情、停牌、预热、跨界标签、隔离期、样本不足和无标签推理。改变未来价格后，较早日期的特征及当时已成熟的标签必须保持一致。未来窗口仍未结束的标签允许变化。
6. 提供可运行的合成数据示例、接口文档和测试。可复用 `examples/evaluate_factors.py` 的固定种子数据。先完成并提交 8A，再按后续指示推进模型。

## 后续建议路线

| 阶段 | 方向 |
| --- | --- |
| 8B | 线性回归、Ridge 和 Lasso 基线 |
| 8C | 树模型与非线性预测 |
| 8D | 滚动训练和 Walk-Forward 样本外预测 |
| 8E | 模型持久化、版本管理与预测审计 |
| 8F | 将样本外预测接入目标组合与回测 |
| 8G | 统一比较模型策略、固定多因子策略和基准 |

## 可复现检查与限制

从项目根目录运行。示例默认使用合成数据，生成结果位于 Git 忽略目录。

```bash
.venv/bin/python -m pytest -q
.venv/bin/python examples/evaluate_factors.py
.venv/bin/python examples/replay_targets.py --dynamic --compare --max-turnover 0.25
.venv/bin/python examples/compare_portfolios.py
```

默认组合示例用随机种子 42 生成 30 只股票、600 个工作日，预热 20 日后回放 580 日。上次结果为策略累计收益约 -2.75%，等权基准约 +0.24%，仅供复现检查。未验证真实市场预测效果。历史成分股数据源、真实退市收益与清算、时点化行业及市值数据尚未接入。当前 WSL 环境下 Tiingo 在线下载仍未验证。
