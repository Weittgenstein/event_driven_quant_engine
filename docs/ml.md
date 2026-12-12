# Phase 8 机器学习数据集、滚动预测与回测

## 收盘预测输入

```python
from quant_engine.factors import FactorEngine
from quant_engine.ml import FeatureSpec

engine = FactorEngine(panel)
spec = FeatureSpec(("MOM_20", "VOL_20", "REV_5"), scale="rank")
today = spec.predict_input(engine, as_of=panel.sessions[-1])
```

沿用 [MarketPanel](universe.md) 的 UTC 零点会话和股票顺序。只接受面板内的日期。
预测只计算截至指定收盘的因子，返回保留双层索引 `(datetime, symbol)` 的特征表。
空池或预热不足可返回空表。不要根据未来成交、标签或训练分区筛选预测候选。

训练和预测共用同一个特征配置。列顺序由注册因子清单确定，默认保留原值。
可选 `rank` 或 `zscore` 复用逐日截面预处理，先排除当日不合格股票，
每列按当日可用值变换，再剔除任一特征缺失的行。无穷值报错。
自定义因子须使用当时可得的数据，并按[因子指南](factors.md)做历史前缀审计。

## 监督学习与时间边界

从项目根目录运行 `.venv/bin/python examples/build_ml_dataset.py`。示例复用固定种子 42 的
30 只合成股票和 600 个工作日，仅在临时目录生成行情。接上面的代码：

```python
from quant_engine.ml import build_dataset

days = panel.sessions
data = build_dataset(engine, spec, train_end=days[359], validation_end=days[479],
                     horizons=(1, 5, 20), embargo=2)
print(data.counts)
X_train, y_train = data.samples("train", min_samples=100)
X_val, y_val = data.samples("validation")
X_test, y_test = data.samples("test")
target = y_train[5]
X_early, y_early = data.samples("train", as_of=days[299])
```

- `X` 和 `y` 只含保留样本，双层索引严格一致。即使只有一个期限，`y` 也保留二维，
  列名为整数期限。多期限要求所有标签有效。若要单独利用短期样本，单独构建该期限。
- 复用[研究标签口径](research.md#label-timing-and-boundaries)。信号在 t 收盘产生，
  从 t+1 开盘持有至 t+1+h 开盘，计入分红拆股。退出日成交量到收盘才可知，
  因此按退出日收盘认定成熟。`maturity` 按信号日和期限记录计划成熟日，超出日历为 NaT。
  有全市场缺行情的可能时，CSV 加载须显式提供完整交易日历。
- `split` 覆盖所有会话，训练、验证结束日均包含在原分区内。每段末尾剔除最长
  期限加一个会话，验证和测试开头另跳过 embargo 个会话。上述示例每段末尾剔除
  21 日，最终分别保留 9570、2910、2910 行。日历太短会在构建时失败。
- `audit` 逐日逐股记录原始 block、清除后的 split 和首个命中的 reason。
  优先级依次为 embargo、purged、immature、ineligible、missing_feature、missing_label，
  其余为 kept。`counts` 按原分区汇总出现过的原因。即使没有可用样本也可检查审计表，
  提取时若不足 min_samples（默认 1）则报错。缺失标签可能导致选择偏差。
- `build_dataset(..., as_of=...)` 保留完整日历下预定的 split 与 maturity，只在指定会话及之前计算特征、标签和 audit。尚未到最长标签成熟日的候选标为 immature。未进入的分区计数为零。
- `samples(..., as_of=...)` 在指定分区内按最长标签的成熟日截断。
  滚动拟合只能用当时已成熟的训练样本。跨日缩放、填充或筛选须在该训练子集拟合，
  冻结后再应用于验证、测试和预测。当前只提供截面变换，不拟合跨日参数。
  不得用包含未来信息的审计表、标签或监督样本行清单生成交易信号。
  后续模型应对独立的收盘输入预测，保留原索引供组合构建使用。

## 8B 线性基线

安装可选依赖 `.venv/bin/python -m pip install -e ".[ml]"`。基础回测及 8A 无需 sklearn。

```python
from quant_engine.ml.models import ModelSpec, select_model, evaluate

choices = [ModelSpec("linear"), ModelSpec("ridge", alpha=10),
           ModelSpec("lasso", alpha=1e-5), ModelSpec("elastic", alpha=1e-5)]
selection = select_model(data, choices, horizon=5)
print(selection.validation)
print(evaluate(selection.model.predict(X_test), y_test[5]))
```

每个候选的 StandardScaler 和回归器只在训练集拟合。按验证集 MSE 最小选择，
并列取先声明的模型。测试集留作最终评估。该静态评估仅覆盖有标签的样本。
MSE 和 R² 按全部配对行计算，IC 和 Rank IC 按日等权，默认至少五只股票，
无截面差异的日期不计。预测随输入保留日期和股票索引。

## 8C 树模型

在选择前可追加 `ModelSpec("forest", trees=100, depth=5, min_leaf=10, seed=42)`
和 `ModelSpec("boosting", trees=80, depth=2)`。分别使用 sklearn 随机森林和
梯度提升回归树。按候选清单比较树数、深度与最小叶样本数，保留固定种子。
沿用训练期标准化与相同的验证样本。线性系数或树的不纯度重要性可从
`selection.model.pipeline[-1]` 读取，顺序对应 `selection.model.columns`。

## 8D 滚动样本外预测

```python
from quant_engine.ml.rolling import walk_forward
run = walk_forward(engine, spec, choices, train_end=days[359], validation_end=days[479],
                   horizon=5, refit_every=20, window=252, embargo=2)
print(run.folds, run.evaluate(panel))
```

先在 8A 分区上选择一次超参数。首个预测日为测试区隔离期后的首日。
每隔 refit_every 个会话重新拟合缩放器和模型，使用预测日前再留出 embargo 个会话时
已成熟的全部历史标签。窗口按最后可成熟的信号日向前数 window 个会话，
默认扩展窗口。重新拟合时允许使用已成熟的验证期及早期样本外数据，
不会再用这些数据调参。样本不足立即报错。逐日仅传入截至该收盘的行情进行预测，
包括末尾无标签的日期。评估时单独配对有效标签，查看 predictions 和 paired 的差异。
自定义因子在训练前也必须通过前缀审计，禁止在全历史上预拟合。

## 8E 本地归档和复核

```python
from quant_engine.ml.archive import save_forecast, load_forecast, audit_forecast
folder = save_forecast(run, "outputs/models")
restored = load_forecast(folder, trusted=True)
audit_forecast(restored, engine)
```

每次生成独立目录，保存每轮模型与缩放器、特征及因子版本、输入文件摘要、运行环境、
验证结果、训练时间边界和逐股预测。加载要求格式和运行库版本一致，校验 SHA-256。
joblib 反序列化可执行代码，校验和只能检查损坏。仅对自己生成且可信的文件使用
`trusted=True`。审计检查各轮成熟日、隔离期和预测日历，逐日重建候选并复算预测，
不重新训练模型。保留原始行情、成分变更记录与对应源码以便复现。

## 8F 样本外回测

```python
from quant_engine import BacktestConfig
from quant_engine.ml.replay import replay_forecast
config = BacktestConfig(directory, panel.symbols, alignment="union",
                        slippage_bps=5, max_turnover=.25)
replay = replay_forecast(config, run, engine, k=5, frequency="weekly", cash_reserve=.1)
```

保留原 CSV 目录，显式成分变更须同样传给配置。自动使用面板会话及完整预测区间。
复核输入和预测后按分数从高到低选 Top-K，即使全部为负也按排名选股。
没有预测或未入选时目标为零，空池请求清仓。沿用原有定期调仓、资金检查、
换手限制、后续开盘撮合和逐日对账。预测期限与调仓频率各自独立。

## 8G 三账户比较

```bash
.venv/bin/python examples/compare_models.py
.venv/bin/python examples/compare_models.py --window 252 --refit-every 20 --embargo 2
```

默认使用 600 日、30 只股票的合成数据，60% 训练、20% 验证，剩余 20% 扣除
两日隔离期后回放 118 日。预测五期收益，七组候选配置按验证集 MSE 选出一组。
固定组合按 MOM_20、VOL_20、REV_5 的截面标准分以 2、-1、1 合成。
模型和固定组合都选前五名。参考基准覆盖所有合格股票，包括没有预测的股票。
三个账户共同使用每周调仓、10% 现金留存、单股 30% 上限、计划换手上限 25%、
5 基点滑点及默认佣金。按相同日期比较，两条超额曲线均为模型累计净收益减参考累计净收益，
信息比率按每日收益差计算。

```python
from quant_engine.ml.comparison import compare_models, save_model_comparison

study = compare_models(config, run, engine, weights={"MOM_20": 2, "VOL_20": -1, "REV_5": 1},
                       k=5, cash_reserve=.1, max_weight=.3)
folder = save_model_comparison(study, "outputs/ml", source="合成行情")
```

打开输出目录的 report.html。forecast/ 保存可复核的预测归档，model/ 和 references/
含模型及参考账户的对账和成交明细。metrics.csv 为预测指标，summary.csv 为账户指标，
daily.csv 为每日表现，targets.csv 记录含零权重的模型目标。输出目录不提交到 Git。

可通过 `--snapshot` 使用已导出的日线快照，配合 `--train-end`、`--validation-end`、
`--horizon`、`--frequency`、`--k` 和 `--output-dir`。含公司行为需导出含事件的快照。
示例按首次观测确定入池，有历史成分时请通过 Python 接口传入变更。
请勿依据测试期表现反复修改候选清单或交易规则。该示例只用于验证流程。

滚动训练前，非内置因子自动执行全部历史前缀审计。失败或无可比数据时停止。
审计和评价会校验源文件摘要、股票顺序以及完整日历上的成员、停牌、退市和资格状态。
即使变化仅发生于训练期，也须重新生成模型归档。前缀检查无法识别外部数据本身的事后修订。
