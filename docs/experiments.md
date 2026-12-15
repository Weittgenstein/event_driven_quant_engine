# Phase 13 · 因子实验与发现

用 `quant_engine.experiments` 预先登记一组单因子研究，逐一计算训练段与验证段的指标。
登记库保存每次尝试，包括失败、中断和复现不一致。登记库只保留测试段的日历。
完整研究见[冻结与留出流程](#phase-13g--冻结留出与账本核对)，只有显式打开留出段才进行账户回放。

下面的合成实验也是[LLM Agent 工具验收案例](llm_agents.md#首个验收任务)。
登记库以完整试验族为单位保存证据。[阶段 25](reliability.md)沿用同一登记与重放机制，
在验证段检查 Sharpe 筛选与过拟合风险。[QAH](llm_agents.md#llm3)管理模型调用和任务预算。

## 在 WSL 中跑一个实验

从项目根目录执行。依赖 `.[research]`，无需数据库服务和行情接口。

```bash
py=.venv/bin/python
registry=("$py" -m quant_engine.experiments --root outputs/experiments)
id=$("${registry[@]}" declare \
    --hypothesis '短期反转与中长期动量对未来收益排序的解释力不同' \
    --factors REV_5 MOM_20 MOM_252_21 --horizons 1 5 \
    --embargo 2 --round-trip-bps 10)
"${registry[@]}" run "$id" --limit 2
"${registry[@]}" run "$id" || test "$?" -eq 1
"${registry[@]}" replay "$id"
"${registry[@]}" export "$id"
```

默认用种子 42 生成 12 只股票、300 个工作日的合成行情。三个因子和两个期限构成六项试验。
前两项在第一次调用中完成，第二次调用继续执行剩余四项。MOM_252_21 要求至少 253 根
连续行情，训练段只有 180 个会话，因此最后两项应当失败。示例只容许这一步返回状态码 1。
复现时检查六项中每一项的结果或失败原因。核对导出目录中的 comparison.csv 和 summary.json。

| 命令 | 行为 |
| --- | --- |
| `declare` | 按因子、期限、缩放方法的顺序展开笛卡尔积。先检查整个声明，再用一次事务登记。标准输出只有实验 ID。 |
| `list` 与 `show "$id"` | 列出实验或输出一个实验的完整声明及运行历史，格式为 JSON。 |
| `run "$id"` | 依次执行尚未完成的配置。--limit 限制新增尝试数。--retry-failed 还会重新尝试上次失败的配置。 |
| `replay "$id"` | 仅在全部候选都有首次结果后可用。重新执行完整集合，始终与各自首次成功或失败的记录比较。 |
| `export "$id"` | 每次输出新目录，打印 summary.json 的绝对路径。导出不执行试验。 |

run 只要仍有失败候选就返回 1。使用 --limit 时返回 0 也可能还有待运行项。
replay 在所有结果匹配时返回 0，有差异则返回 1。两者的 JSON 中 attempts 只列出
本次新增尝试。参数错误、数据损坏、版本冲突或同一实验已有执行者时返回 2。
意外终止后再次 run，会将遗留的 running 标为 interrupted 并追加新记录。

### 可恢复的批次

Python 入口 `declare_family(registry, ...)` 与 CLI 共享声明、输入归档和切分规则。
需要跨请求重试时使用 `registry.run_batch(id, batch_id, limit=2)`。
首次调用固定待执行编号，后续同键同参数调用会补齐中断的工作，返回该批次所有已完成尝试。
用独立的批次 ID 和 `replay=True` 复现完整试验族。每条运行记录和批次关联在同一事务内写入。
重新提交时已完成的成功和失败都会保留，原有 `run`、`replay` 调用仍返回本次新增的尝试。
`before_attempt` 可在每次新计算前检查资源限制并通过异常停止批次。

## 使用本地数据

沿用上面的 Bash 数组。将 SNAPSHOT 指向[本地行情快照](real_data.md)。

```bash
id=$("${registry[@]}" declare --snapshot "$SNAPSHOT" \
    --hypothesis '比较三只股票的短期反转和动量' \
    --factors REV_5 MOM_20 --horizons 1 5 --embargo 2)
"${registry[@]}" run "$id"
"${registry[@]}" replay "$id"
"${registry[@]}" export "$id"
```

Python 中可直接传入有历史成分或时点财务字段的 MarketPanel。支持
[内置因子](factors.md)及已声明的表达式，未知名称、重复配置、无测试段等声明错误在执行前拒绝。

```python
from quant_engine.experiments import FactorTrial, Registry
from quant_engine.universe import MarketPanel

panel = MarketPanel.from_snapshot(snapshot_path)
days = panel.sessions
db = Registry("outputs/experiments")
key = db.declare(
    panel, [FactorTrial("REV_5", horizon=1), FactorTrial("MOM_20", horizon=5, scale="rank")],
    hypothesis="比较反转与动量的验证期 Rank IC", source_kind="snapshot",
    train_end=days[int(.6 * len(days)) - 1], validation_end=days[int(.8 * len(days)) - 1],
    embargo=2, round_trip_bps=10,
)
db.run(key)
print(db.comparison(key))
for run in db.history(key):
    if run["status"] == "succeeded":
        print(db.daily(key, run["id"]).tail())
```

## 样本与指标

- CLI 默认在完整日历的 60% 和 80% 处分段。--train-end 和 --validation-end 可改为实际
  交易日，含当日。读取行情时 MarketPanel 仍校验原始文件，登记库只归档截至验证末日的
  必需字段与当时的可交易、合格掩码。执行和复现都从归档重建面板，无需原始行情目录。
- 每个期限独立调用 [chronological_split 与 forward_returns](research.md#label-timing-and-boundaries)。
  收盘 t 形成得分，收益从 t+1 开盘计至 t+1+h 开盘。各段末尾清除 h+1 个信号，
  验证段开头另排除 --embargo 个会话。daily 表中的 maturity 为实际标签到期会话。
  不同期限可用日期可能不同。完整日历还用于检查测试段长度，测试期行情、因子和标签不参与评分。
- 只对当日合格股票做截面变换，缺失保留。--clip 默认 mad，阈值为 3，可选 none。
  --scales 可传 zscore、rank、none。--groups 和 --minimum 默认 3，分别控制分组数和
  计算 IC 所需的配对数。任一分段的有效 Rank IC 天数少于 --min-days（默认 5）时记录失败。
- 摘要记录 IC、Rank IC、覆盖率、分组价差和最高组平均收益。net_top 从最高组每期毛收益
  中减去固定的 --round-trip-bps / 10000，默认零。该敏感性分析假设每个持有期完整往返，
  不计算换手净额、冲击或实际成交。重叠期限的分组收益不能直接复利。
- 对比表按声明顺序保留所有候选，展示最近一次常规执行或重试的结果和最近一次复现是否匹配。
  历次尝试均可从 summary.json 追溯。单因子表保留原始指标，全组校正另见 Phase 13E。

## 复现边界

- SQLite 的 experiments、trials、runs 分别保存实验声明、编号与配置、每次尝试。
  输入和逐日结果以 SHA-256 命名为 Parquet 文件。相同声明重复登记返回同一 ID。
  改变假设、配置顺序、成本、源版本或代码修订会产生新 ID。只有测试段发生修订时，
  原始文件指纹可能改变，但验证末日前的输入及结果应保持一致。
- 记录 Git 提交、包目录是否有改动、包内 Python 源码摘要以及 Python、NumPy、pandas、
  PyArrow 版本。运行前检查源码摘要和版本，Git 不可用时仍可校验源码。环境变化时需先
  恢复原执行环境。归档不备份未提交的代码，也不自动切换 Git 版本。
- 成功结果按完整指标及逐日文件的字节摘要比较。已知研究失败比较原因，其他异常仅保存类型
  和消息摘要。校验值用于发现意外损坏，不能证明数据来源或防止有写权限者改写全部记录。
- 在支持文件锁和硬链接的本地 POSIX 文件系统上运行。默认根目录在 Git 忽略的 outputs 下。
  备份时停止写入并保留整个目录。真实输入的副本受相同数据许可限制，勿提交归档或凭据。

2026-12-13 在 WSL 使用提交 `af87f30` 验证。合成样本 4 项成功和 2 项历史不足的失败均复现。
本地 Tiingo 三股快照另有 4 项成功并复现，训练截止 2023-10-18，验证截止 2024-05-24。
样本由已选股票构成，结果仅用于核对流程。

## Phase 13B · 时点因子表达式

向上面的 declare 命令追加 `--expression 'VOL5=ts_std(returns, 5)'`，可重复传入。
单独指定表达式时只登记这些表达式。Python 可在 `db.declare` 中传入
`expressions={"VOL5": "ts_std(returns, 5)"}` 和包含 `FactorTrial("VOL5")` 的试验列表。
名称不能覆盖现有因子。规范化公式、版本、字段和连续历史长度写入声明并在复现时重建。

```python
from quant_engine.factors import FactorEngine, compile_expression

engine = FactorEngine(panel)
engine.registry.register(compile_expression("SKIP", "delay(compound_returns(returns, 20), 5)"))
train_end, validation_end = days[int(.6 * len(days)) - 1], days[int(.8 * len(days)) - 1]
values = engine.compute(["SKIP"], as_of=train_end)
```

- 数值矩阵来自原始 OHLCV、div_cash、split_factor、含公司行动的 returns 或已附加的
  fin_ 财务字段。按名称白名单解析，禁止标签、属性、下标和任意 Python 调用。
- 矩阵支持 +、-、*、/、取负、abs、log、sign。除零保留缺失。rank 和 zscore 在每个
  截面内部先检查合格性和子表达式所需历史。外层仍使用 FactorEngine 的完整交易日网格。
- delay、delta、returns 使用正整数滞后。ts_sum、ts_mean、ts_std、ts_min、ts_max、
  ts_argmax、ts_rank、ts_zscore、decay_linear、compound_returns 使用包含当日的窗口。
  correlation 和 covariance 需要两个矩阵和一个窗口。标准差、标准分和成对统计至少两期。
  例如上述 SKIP 需要 26 根连续行情。原始价格的 returns 函数不调整拆股或分红。
- 只接受至多 2048 个 ASCII 字符、192 个 AST 节点、16 层矩阵运算和 4096 根历史。
  数值常量仅用于窗口。操作数与时序定义见[算子说明](factors.md#factor-operators)。

## Phase 13C · 有限候选搜索

`declare --hypothesis '量价组合能否改善排序' --budget 12 --search-seed 13`
用独立种子从固定语法中不放回抽取 12 个不同的公式，随后才展开各期限和变换。
可用 --factors 另加内置基准。--expression 与 --budget 互斥。生成器不读取面板或评分。

```python
from quant_engine.experiments import SearchSpace

search = SearchSpace(budget=8, seed=13, windows=(3, 5, 10), max_operators=3, max_history=20)
trials = [FactorTrial(name, 1) for name in search.propose()]
key = db.declare(panel, trials, search=search, hypothesis="短期量价排序",
                 train_end=train_end, validation_end=validation_end)
```

登记库检查生成的每个名称都有试验，记录语法版本、预算、窗口、复杂度上限和实际公式。
预算超过可行集合会报错。复现使用归档公式，后续修改生成器不会静默替换候选。
[Phase 21B 自适应搜索](learning_factors.md)单独声明反馈规则并在提案评分前写入日志。

## Phase 13D · 训练段增量筛选

`from quant_engine.experiments.screening import screen`。调用
`screen(engine, names, baseline="REV_5", cutoff=train_end, horizon=5)`，只计算截至 cutoff
已成熟的标签和相应信号。每个交易日、每个候选按候选值、基准、收益共同非缺失的样本
重新排名，报告原始 Rank IC 和控制基准秩后的偏秩相关。基准或残差没有截面变化时，
增量信息记为缺失。daily 保留全部候选与空日期。样本只有三只股票时，非退化残差
相关只能取正负一，适合核对流程，无法支持稳定推断。

优先保留预设基准。按共同可用日期上的日截面 Spearman 相关均值，排除与基准过近或重叠
不足的因子。其余按训练段平均偏秩相关的绝对值降序复用 Phase 6 贪心筛选，平局按声明
顺序处理。decisions 保存每个候选的统计量、剔除原因和参照因子，kept 按优先级返回结果。

## Phase 13E · 整组多重检验

```python
from quant_engine.experiments.multiplicity import block_tests, noise_study

tests = block_tests(result.daily, block_size=10)  # result 为上一步的 Screen
false_counts = noise_study(trials=500, seed=42)
print(false_counts.gt(0).mean())  # 每次模拟至少一次误拒的频率
```

对所有预先声明的候选同步翻转连续时间块的符号，空日期不压缩。各列统计量为块和的总和
绝对值除以块和向量的二范数。每次抽样对所有列使用同一组符号，保留块内时间相关和同日
候选间的相关。p_value 用单列，p_max 用当次全组最大统计量。均按
[加一规则](https://arxiv.org/abs/1603.05766)统计包含平局的双侧尾部频率。
p_holm 对单列 p 值按全体假设数做 Holm 逐步校正。历史不足、仅有一个有效块或零范数的列
保留在分母中，p 取 1。不要只传入筛选后幸存的列。

检验依赖零假设下各时间块可以独立翻转符号的假设。联合最大值检验考察全局零假设。
真实数据的重叠标签可能跨块，增加块长不能保证独立性，应检查不同块长下的敏感性。
noise_study 在已知零假设下模拟含块内持续性和共同冲击的统计量，默认每组 12 列、
20 块、每块 5 日、999 次抽样、显著性水平 5%。种子 42 的 500 组中，原始检验、
Holm、最大值校正各有 159、21、26 组至少一次误拒。该校准只覆盖上述噪声设计。

## Phase 13F · 滚动特征选择

```python
from quant_engine.experiments import Registry, SearchSpace
from quant_engine.experiments.discovery import DiscoveryPlan, validate

db = Registry("outputs/discovery")
plan = DiscoveryPlan(horizon=5, embargo=2, refit_every=20, max_features=3)
key = plan.declare(db, panel, SearchSpace(), hypothesis="量价候选能否改善短期反转基准",
                   train_end=train_end, validation_end=validation_end)
study = validate(db, key)
print(study.metrics, study.winner)
```

需要 research 和 ml 两个可选依赖。声明包括固定基准、全体候选、切分、筛选、多重检验、
Ridge 参数、再平衡规则和依赖版本。validate 只能从登记库恢复截至验证末日的面板。
原始训练段的全组检验和滚动预测是两个研究问题。后者按偏秩信息排序选取通过冗余筛选的
至多 max_features 个候选，不把入选解读为统计显著。无候选时保留基准。

验证段每隔 refit_every 个交易日重新筛选和拟合。若预测从 t 日开始，训练截止为
t−1−embargo，信号不得晚于该截止日之前 h+1 个会话。较早的验证段标签成熟后才可进入
后续折。基准与增强模型在同一完整样本上训练，使用同一 Ridge 惩罚、当日合格股票截面秩
和仅拟合训练段的标准化器。预测时不检查未来成交条件。按共同有效标签比较逐股合并 MSE
和等权日均 Rank IC，MSE 低者获选，平局保留基准。最后在验证截止日按同一规则重选一次，
形成待冻结的特征列表。单因子 run 的成败不会按验证表现预先删掉候选。

## Phase 13G · 冻结、留出与账本核对

```bash
# 合成行情，默认只完成验证和冻结
.venv/bin/python examples/discover_factors.py
# 相同声明复用已冻结结果，显式打开测试段
.venv/bin/python examples/discover_factors.py --open-holdout
# 本地行情快照示例。小样本降低最低配对数仅用于检查流程
.venv/bin/python examples/discover_factors.py --snapshot "$SNAPSHOT" --minimum 3 --open-holdout
```

默认目录为 outputs/discovery。合成样本为 12 股、300 个工作日，按 60% 和 80% 切分。
默认使用 12 个候选和 REV_5 基准，预测 5 期，隔离 2 日，每 20 日重新拟合。
脚本沿用登记库，先运行并重放全组单因子试验，检查已知失败也可复现，再执行滚动验证。
源文件在加载时会做整份校验，验证代码只接触截至验证末日的归档数据和完整日历。

- `selections/<实验 ID>/` 保存声明、前缀审计、试验状态、初次筛选与全组校正、
  逐折选择、验证预测、最终筛选、两个固定模型的特征及验证胜者。manifest.json 校验
  所有 CSV 和 summary.json，已有结果不覆盖。内容摘要用于检测损坏，不能替代访问控制。
- `--open-holdout` 在冻结后重新核对来源、历史字段、日历和定义。只滚动重估模型系数
  与标准化参数，禁止再筛因子。两个账户各用自身可用的完整特征行，使用相同交易日历、
  周频 Top-2、5% 现金预留、5 bps 滑点和默认佣金。收盘形成目标，后续开盘执行。
  账户按各自预测交易。事后只用两者都有预测的样本比较误差，未到期的尾部仍保留预测。
- `holdouts/<运行 ID>/` 的 accounts.csv 和 metrics.csv 分别记录交易结果与预测指标。
  各账户目录包含预测归档、逐日目标、订单、成交、持仓、现金和 audit.csv。
  对账失败会中止发布。留出期结果不改变已选模型。重复查看同一期数据不产生新的独立检验。

Python 中先调用 `from quant_engine.experiments.holdout import freeze, open_holdout`，
再用 `freeze(db, key)` 和 `open_holdout(db, key, panel, directory)`。directory 要指向与
面板同源的 CSV，使用历史成分时传入相同的 changes。该流程默认不调用外部行情服务。

2026-12-13 使用提交 `24d5754` 在 WSL 离线验证。两组研究各有基准和 12 个候选，
13 项单因子试验均成功复现，原始与变换后因子均通过前缀检查。按预设的验证 MSE，
两组都保留了 REV_5 基准。下表成交笔数按基准、增强模型的顺序列出。

| 输入 | 验证配对数 | 基准 MSE | 增强 MSE | 留出会话 | 成交笔数 |
| --- | --- | --- | --- | --- | --- |
| 合成行情 | 624 | 0.001351 | 0.001357 | 58 | 41、39 |
| 本地 Tiingo 三股快照 | 429 | 0.000951 | 0.000960 | 149 | 76、74 |

四个账户的日净值最大绝对核对误差均低于 1e-8 美元。三股快照为已选幸存样本，
留出期为 2024-05-30 至 2024-12-31。原始训练段联合最大值检验有一项拒绝，
Holm 无拒绝。考虑截面过小、标签重叠及模型未改善验证损失，仅将结果用于核查流程。
