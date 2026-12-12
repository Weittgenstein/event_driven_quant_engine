# 新对话交接提示词 · Phase 8A → Phase 8B

请在 WSL 项目 `/home/linwei/projects/event_driven_quant_engine` 中继续开发，全程用中文与我交流。我的目标是建设个人美股日频量化研究平台，连接因子研究、预测模型、组合构建和事件驱动回测。Phase 1–7 和 Phase 8A 已完成，下一阶段为 **8B 线性模型基线**。先核对现场，再直接实现、测试、补文档和本地提交。若我在新对话里另有具体要求，以新要求为准。

## 接手与开发规范

1. 运行 `git status -sb` 和 `git log -5 --oneline`。Phase 7G 最后一次功能提交为 `249f12d`，8A 从 `e22ab49` 开始。以现场为准，保留已有修改。
2. 阅读 [README](../README.md)、[路线图](roadmap.md)、[股票池](universe.md)、[因子](factors.md)、[研究评估](research.md)、[组合构建](allocation.md)、[基准比较与对账](comparison.md)。按需查阅[扩展接口](migration.md)、[数据库](datasets.md)和 [Tiingo](tiingo.md)。核对相应源码及测试。
3. 使用项目的 `.venv/bin/python`。先跑相关测试，再分步实现。每次重要功能或修改完成后，补测试和文档，检查差异，执行 `git diff --check` 和 `git diff --cached --check`。**验证通过后及时创建本地 Git commit**，只暂存相关文件。汇报提交哈希、测试结果、设计选择和未验证项。没有明确要求时不推送远程。
4. 保持买入持有、双均线、定期目标组合策略及原有 CLI 兼容。不要提交凭据、真实行情、数据库备份、缓存或生成报告。开发可使用合成数据，无需访问真实 API 或正式研究库。
5. 上次完整回归为 **320 项通过**，含独立临时 PostgreSQL 16 实例。默认未配置隔离库时会跳过 15 项数据库测试。集成测试只能使用独立、可丢弃的 `quant_test_*` 数据库，见[测试指南](datasets.md#tests-and-current-limitations)。

## 当前架构与关键约束

源码位于 `src/quant_engine/`，测试位于 `tests/`。时间使用 UTC，美股日频会话按 UTC 零点标记。

- **Phase 1–4** 已实现事件驱动回测、PostgreSQL 行情存储、Tiingo 增量采集、交易日历质量检查、分红及拆股记账。含公司行为的快照需用 `export --include-actions`。信号在收盘生成，后续开盘撮合。先处理公司行为和拆股撤单，再逐笔成交记账。
- **Phase 5** 的 `universe/MarketPanel` 与 `UniverseChange` 管理日期并集、历史成员、停复牌和退市状态。`factors/` 提供 30 个量价因子、21 个算子、预处理、Parquet 缓存和历史前缀审计。`FactorEngine.compute(..., eligible_only=False)` 返回以 `(datetime, symbol)` 为索引的完整因子表。截面预处理前应用当日收盘的 `eligible` 掩码。
- **Phase 6** 的 `research/` 提供未来收益标签、按时间划分样本、IC、Rank IC、分组、换手、冗余筛选和离线报告。重点读 [labels.py](../src/quant_engine/research/labels.py) 与 [study.py](../src/quant_engine/research/study.py)。训练期相关性筛选仅降低冗余，不能证明因子具有预测能力。
- **Phase 7A–7D** 的 `allocation/` 实现等权或有符号因子合成、Top-K 多头目标和差额订单。策略通过 `emit_targets` 提交批量目标。省略股票表示不下指令，显式零权重表示请求清仓。考虑手数、费用、资金冻结和待成交订单，先卖后买，开盘复核资金。支持部分减仓，订单仍按整单成交。
- **Phase 7E–7F** 的动态回放需显式使用 `alignment="union"`，可传入 `sessions` 与 `universe_changes`。缺失价格只能沿用最近收盘价估值，不能制造成交。当天完整成交量及当天收盘才获知的状态不能影响同日开盘。`PeriodicTargetStrategy` 支持日、周、月调仓。`max_turnover` 约束每批计划订单，实际成交可能因跳空偏离。
- **Phase 7G** 的 `comparison/` 提供 `run_comparison`、`reconcile`、`save_comparison`。多因子组合与全部合格股票等权基准共用区间、日历、频率、成本和约束。支持订单、成交、公司行为、持仓、现金及净值对账，导出中文离线 HTML 和明细。最近三次功能提交依次为 `89258d2`、`7c62c86`、`249f12d`。

## Phase 8A 已完成

见[机器学习数据集](ml.md)、`src/quant_engine/ml/` 和 `tests/test_ml_*.py`。
`FeatureSpec.predict_input` 仅使用截至当日收盘的合格因子。
`build_dataset` 复用研究标签和时间划分，提供完整会话分区、成熟日、逐股审计和剔除统计。
多期限共享最长窗口，要求所有特征和标签有效。训练时用 `samples("train", as_of=...)`
限制标签成熟日。验证和测试使用冻结的训练参数，历史预测候选必须独立调用预测接口。
模型、跨日期拟合变换和预测回测尚未实现，项目尚未引入机器学习框架。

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
.venv/bin/python examples/build_ml_dataset.py
.venv/bin/python examples/evaluate_factors.py
.venv/bin/python examples/replay_targets.py --dynamic --compare --max-turnover 0.25
.venv/bin/python examples/compare_portfolios.py
```

默认组合示例用随机种子 42 生成 30 只股票、600 个工作日，预热 20 日后回放 580 日。上次结果为策略累计收益约 -2.75%，等权基准约 +0.24%，仅供复现检查。未验证真实市场预测效果。历史成分股数据源、真实退市收益与清算、时点化行业及市值数据尚未接入。当前 WSL 环境下 Tiingo 在线下载仍未验证。
