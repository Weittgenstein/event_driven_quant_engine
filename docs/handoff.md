# Quant Research Lab · 新对话交接

**2026-12-12 快照 · 已完成 Phase 1–10 · 下一步为 Phase 10.5A，验证 Tiingo 数据链路。**

本次交接前，`main` 与本地跟踪的 `origin/main` 均指向 `0680ad0`（项目定位、路线图和架构）。
最近的功能提交为 `b064002`（Phase 10G，六账户比较与风险对账）。
**仅在用户明确要求时更新本文件。** 后续进度看[路线图](roadmap.md#next-milestone)、实际代码、测试与 Git。

## 接手顺序

1. 在 WSL 仓库根目录运行 `git status -sb` 和 `git log -5 --oneline`，保留已有修改。
2. 阅读 [AGENTS.md](../AGENTS.md)、[README](../README.md)、[路线图](roadmap.md)和[架构决策](architecture.md)。
   用户的新要求优先。若只说“继续”，按阶段名称核对 Next milestone，直接推进首个未完成的验收项。
3. 全程中文交流。项目展示名为 Quant Research Lab，仓库目录仍为 `event_driven_quant_engine`，
   Python 导入和 CLI 使用 `quant_engine`，发行包名为 `personal-quant-engine`。
   用户以命令行、Shell 脚本和 Python API 工作，保留离线 HTML 报告，不建设 GUI、Web 前端或 TUI。

## 下一步 · Phase 10.5A 验证 Tiingo 数据链路

**交付一份可通过 CLI 重复生成的验证报告**，串起原始响应归档、PostgreSQL 入库、快照导出和日频回放。
已有各环节和部分集成测试，先查覆盖缺口。当前仍缺统一报告和已核实的在线结果。

从以下测试开始，在项目根目录使用现有虚拟环境。

```bash
.venv/bin/python -m pytest -q tests/test_tiingo.py tests/test_update.py \
    tests/test_data_quality.py tests/test_verify_aapl.py tests/test_corporate_actions.py
```

| 已有入口 | 优先复用的行为 |
| --- | --- |
| [数据 CLI](../src/quant_engine/datasets/__main__.py)、[采集](../src/quant_engine/datasets/tiingo_pipeline.py)、[增量更新](../src/quant_engine/datasets/update.py) | 归档、批量入库、请求预算、断点续传与 dry-run |
| [质量检查](../src/quant_engine/datasets/quality.py)、[快照导出](../src/quant_engine/datasets/export.py) | 预期交易日、缺口、原始价格、公司行为和快照校验，使用 `export --include-actions --validate` |
| [数据库集成测试](../tests/test_datasets_postgres.py) | 先读 `test_tiingo_pipeline_to_database_and_backtest`、`test_tiingo_actions_roundtrip_and_export_guard` 和 `test_update_cli_dry_run_budget_and_resume` |
| [AAPL 核对脚本](../examples/verify_aapl.py)、[账户对账](comparison.md) | 从快照回放，逐日核对持仓、现金与收盘净值，定位差异 |

按以下顺序验收，分别标注每种数据来源实际跑通的环节和未验证项。

1. **合成数据**。覆盖分红、拆股和缺失交易日。核对归档与快照哈希、原始行情、事件日期和账本。
   重复导入后历史应保持不变。历史价格冲突应拒绝整批写入。缺行情时不得产生成交。
2. **离线历史数据**。先确认本地可用样本及来源。[2020 年 8 月 AAPL 对账](tiingo.md#august-2020-aapl-reconciliation)
   曾使用公开样例和重建数据。已有快照可用于检查回放，单独跑通回放不能证明采集和入库已验证。
3. **在线 Tiingo**。当前 WSL 下仍待验证。先核实凭据、使用授权及请求预算，必要时先做
   [dry-run](tiingo.md#incremental-updates)。只在条件满足时做最小请求。条件不足时完成可做的离线工作，
   明确保留在线待验项。请求计划不能算作在线成功。
4. **报告与复现**。记录验证模式、来源、请求区间、返回的交易所、覆盖率、缺口、事件数和对账差异。
   隐去令牌与连接信息，补上最小复现命令、失败用例和未解决差异。原始响应、快照和报告仅保存在本地。

## 已实现能力与不可破坏的约束

源码在 `src/quant_engine/`，测试在 `tests/`。日频交易会话以 UTC 零点标记。
向量化研究和事件驱动回放共享行情、日历与资格规则。每个策略账户独立记账。

- **Phase 1–4 · [日频回测](backtesting.md)、[PostgreSQL](datasets.md) 与 [Tiingo](tiingo.md)**。
  当前范围为美股、美元、多头现金账户。收盘产生信号，后续开盘以原始价格撮合市价单。
  先处理分红、拆股和相关撤单，再复核资金并成交。缺价可沿用最近收盘价估值。
- **Phase 5–7 · [股票池](universe.md)、[因子](factors.md)、[研究](research.md)与[组合](allocation.md)**。
  动态回放使用 `alignment="union"`，按需显式提供完整 `sessions` 与 `universe_changes`。
  `MarketPanel` 保留完整时间网格，截面变换前应用当日收盘资格。支持 30 个量价因子、IC、Rank IC、
  训练期冗余筛选、Top-K、定期调仓、换手限制及基准对账。目标中省略股票表示不下指令，零权重表示请求清仓。
- **Phase 8A–8G · [机器学习](ml.md)**。特征和标签严格按 `(datetime, symbol)` 对齐。
  标签从 t+1 开盘至 t+1+h 开盘，退出日收盘才成熟。按时间分区，按最长持有期清除跨界样本并留隔离期。
  通过 `FeatureSpec.predict_input` 独立生成预测输入，禁止按未来标签或未来可交易性筛选。
  已使用 scikit-learn 线性和树模型，缩放与拟合限于训练样本，按验证集 MSE 选型。
  滚动重训只使用当时已成熟的标签，样本外预测可归档、审计并接入回测。
- **Phase 9 · [时点财报](fundamentals.md)**。支持 CSV 与 PostgreSQL 中的美元单季财报和版本修订。
  以 `published_at` 与 `available_at` 的较晚者为准，从其后首个交易日生效。修订不能改写历史。
  增强面板增加 11 个财务因子，共 41 个。SEC 自动采集仍在计划中。
- **Phase 10 · [风险与优化](risk.md)**。已实现协方差估计、风险贡献、最小方差、风险平价和均值方差。
  调仓使用账户实际收盘权重，联合限制持仓、行业、换手与年化波动。
  三个优化账户与预测 Top-K、固定因子 Top-K、合格股票等权账户按相同日期及成本比较，支持事后风险归因。

## 验证与提交

- 全量命令为 `.venv/bin/python -m pytest -q`。Phase 10 基线曾在独立 PostgreSQL 16 实例上通过 370 项。
  本次交接离线回归通过 354 项，跳过 16 项数据库测试。集成测试仅可使用
  [独立可丢弃的 quant_test_* 库](datasets.md#tests-and-current-limitations)，不得使用研究库或生产库。
- [六账户示例](../README.md#six-account-study)使用合成数据，可检查端到端流程，真实市场预测能力仍待研究。
- 优先复用模块，保持 Python API、CLI 和回测兼容。小步开发，每次重要变更补测试与必要文档，
  阶段完成时同步路线图。执行 `git diff --check`，只暂存相关文件，复查 `git diff --cached` 并运行
  `git diff --cached --check`。验证通过后及时本地提交，汇报提交哈希、测试结果、设计选择和遗留问题。
- 由用户自行推送远程。禁止提交凭据、真实行情或财报、数据库备份、缓存、模型产物及生成报告。

## 后续路线与架构取舍

- **10.5B–I** 依次补历史成分、证券身份与退市，SEC 财报，市值与行业，宏观历史版本与发布时间，
  利率曲线，事件与预期，最后做真实数据研究与规模验证。
- **11–14** 依次推进计量经济学、实证资产定价与 SDF/GMM、实验管理与因子发现、宏观与微观经济学。
- **15–18** 先扩展工具、账户与保证金，再做风险中性定价（Q）及衍生品生命周期。
  Phase 17 已取消。Phase 18 在相同期限和信息集下结合现实分布预测（P）与 Q 定价，核对对冲和成本后的损益。
- **19–22** 有性能基准支持时引入可选 C++20 后端，保留纯 Python 工作流。
  高频与订单流采用独立事件调度器，现有 HFT CSV 适配器仅负责输入。后续再做高级机器学习、多策略和模拟交易。
  实盘部署须由用户另行明确决定。详见[阶段验收表](roadmap.md#research-and-engineering-sequence)。

## 可复制到新对话的提示词

```text
请在当前 WSL 项目 Quant Research Lab 中继续开发，全程中文交流。
先运行 git status -sb 和 git log -5 --oneline，保留已有改动。阅读 AGENTS.md、docs/handoff.md、
README.md、docs/roadmap.md 和 docs/architecture.md，核对实际源码、测试及路线图 Next milestone。
交接时 Phase 1–10 已完成。若现场没有更新，直接从 Phase 10.5A 的首个未完成验收项开始，无需再次确认。

复用已有 Tiingo 采集、PostgreSQL 集成测试、快照导出和 AAPL 对账脚本，开发可重复运行的 CLI 验证报告。
覆盖分红、拆股、缺失交易日、重复入库、冲突回滚及逐日账本对账。区分合成、离线历史和真实在线验证。
在线请求前核实授权、凭据与预算，条件不足就先完成离线部分并列出待验项。数据库测试只用独立可丢弃的 quant_test_* 库。

使用现有 .venv/bin/python，小步实现、补自动化测试和必要文档。重要变更验证通过后及时本地提交，
汇报测试、提交哈希和遗留问题。不要推送，不提交密钥、真实数据、备份、缓存、模型产物或报告。
阶段完成时同步路线图。仅在我明确要求时更新 docs/handoff.md。
```
