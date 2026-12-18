# Phase 10.5 · 真实数据与时点验证

复用本地数据时，先查阅[十年日线、退出案例和离线复验](history_pilot.md)及
[宏观历史版本和财报核验](expand_public.md)。文中注明已核对的样本和保留的异常记录。

## A · Tiingo

`--live` 会将响应和数据行写入持久存储。运行前核对[账户授权与存储限制](tiingo.md#licensing-and-verification)。
不具备相应权限时使用默认的合成数据验证。

在仓库根目录设置[隔离数据库](datasets.md#tests-and-current-limitations)的连接变量及
`QUANT_TEST_DB_NAME`。验证脚本会迁移该测试库，不要指向研究库。

```bash
.venv/bin/python -m examples.verify_tiingo
.venv/bin/python -m examples.verify_tiingo --live
.venv/bin/python -m examples.verify_tiingo --archive <上次报告所在目录>/<archive>
```

默认使用合成数据，覆盖缺口估值、重复导入和价格冲突整批回滚。仅在账户许可和额度允许时使用
`--live`，读取环境中的 TIINGO_API_TOKEN，最多两次请求，不重试。归档模式无需密钥，
要求原始下载目录及两份响应的 SHA-256 与清单一致。后两种模式固定核对
[2020 年 8 月 AAPL](tiingo.md#august-2020-aapl-reconciliation)，不接受重建 CSV 冒充原始归档。
三种模式均走 PostgreSQL、原始价格与公司行为快照、完整日历回放和账户对账。
输出路径指向本地 verification.json，旁边保存原始归档、快照及 ledger.csv。
失败返回非零状态，保留失败环节及已核对的范围，数据库异常仅记录类型。哈希用于发现意外修改，不能证明来源真实性。

2026-12-13 在 WSL PostgreSQL 16 上完成合成、在线及新空库归档重放。
在线样本覆盖 21/21 个会话，两次公司行为，最大净值误差 0 美元。单股票核对不代表全市场覆盖。

## B–D · 证券历史、SEC 与估值

`SecurityHistory.read(path)` 读取 JSON 数组。每条记录包含稳定的 security ID、field、value、
effective（日）、published_at、available_at（带时区）、source、revision。
字段支持 ticker、member、suspended、delisting（每股美元退出所得，null 表示未知，0 表示明确零回收）、
shares（实际股数）、industry。例子见[测试](../tests/test_security_history.py)。
以生效日和两个信息时钟中较晚者之后的首个 UTC 会话为界，预告不得提前改变历史。
用 `history.as_of(day)` 查询包含退出者的截面。行情需先按稳定 ID 归档，不能按今天的代码回填。
把 `tuple(history.changes())` 传给 MarketPanel 的 changes 和回测的 universe_changes。
退市是终态。生效日之前已知的退出会阻止生效日开盘成交，当日披露不能倒改当日开盘。保留退出所得供研究，目前不自动生成清算成交。[历史股票池](historical_universe.md)按稳定身份映射历史成分和报价，提供三股示例。更广泛的成分及行业仍需提供有授权的输入。
[持续模拟账户](paper_securities.md)可按首次已知所得清算，传统日频回测仍保留原约定。

[SEC Company Facts](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)
只在显式调用 archive 时联网。设置 SEC_USER_AGENT，包含项目和联系邮箱。
从仓库根目录运行下列 Python 代码，后续复现直接使用已保存的 path。

```python
from datetime import date
from qfe_infra.datasets.providers.public import archive
from qfe_infra.datasets.providers.sec import fiscal_year, shares
from qfe_infra.datasets.history import SecurityHistory
from qfe_infra.fundamentals import attach_statements, write_statements

path = archive("market_data/105", "sec", {"cik": 320193})
ends = [date.fromisoformat(d) for d in ("2022-12-31", "2023-04-01", "2023-07-01", "2023-09-30")]
rows, trace = fiscal_year(path, "AAPL", 2023, date(2022, 9, 25), ends)
history = SecurityHistory(shares(path, "AAPL"))
# panel 的交易日范围须覆盖股份基准日到估值日，按需另加历史行业等 Fact。
# enriched = history.enrich(attach_statements(panel, rows).panel)
```

显式指定发行人的实际财季边界。只处理映射的 US GAAP 美元概念、10-Q、10-K 和对应修订；
按 accession 保留版本和来源标签。用已知单季之和核对累计数，缺少前季时不拆分残差。
缺失字段不继承。默认把 filed 当天纽约时间结束作为保守披露代理，不能证明供应商历史到达时间。
有真实可得时间时传入 available 字典（按 accession）。原始归档保留下载时间、哈希和请求范围。
2026-12-13 实测 AAPL FY2023 四份报告，四项流量合计与全年一致。自定义标签与复杂多股类需另行映射。

shares 采用 DEI 披露的期末原始股数，从基准日之后累计拆股倍数，跨行情缺口或缺少基准历史时留空。
enrich 增加 shares_outstanding、market_cap、industry；若已有财报，再计算 pe_ttm 和 price_to_book，
非正分母留空。股本修订和行业调整按当时可得版本处理。

## E–H · 宏观数据、利率与公告

每条命令显式发出一次请求。用环境变量 FRED_API_KEY 或 SEC_USER_AGENT。
[FRED 观测接口](https://fred.stlouisfed.org/docs/api/fred/series_observations.html)
的四个日期依次限定观察期和历史版本窗口。若单次响应不完整，缩短请求区间，程序拒绝部分归档。

```bash
.venv/bin/python -m examples.economic_data sec 320193
.venv/bin/python -m examples.economic_data fred GDP 2023-01-01 2023-03-31 2023-01-01 2023-12-31
.venv/bin/python -m examples.economic_data fred DGS2 2023-05-01 2023-05-01 2023-05-01 2023-05-08
.venv/bin/python -m examples.economic_data fred DGS10 2023-05-01 2023-05-01 2023-05-01 2023-05-08
```

传入命令打印的归档路径。最新值查询可将版本起止设为同一天，历史研究应覆盖原始发布和修订。
realtime_start 可能被请求边界截断，不能当作精确公告时间。FRED 的 lin 是原序列，调用者需核对单位。

```python
from qfe_infra.datasets.macro import fred, vintage, TreasuryCurve
from datetime import date

gdp = fred(gdp_path, "billion USD SAAR")
early = vintage(gdp, "2023-05-01T20:00Z")
revised = vintage(gdp, "2023-06-01T20:00Z")
rates = fred(two_year_path, "percent") + fred(ten_year_path, "percent")
cutoff = "2023-05-05T20:00Z"
curve = TreasuryCurve(date(2023, 5, 1), cutoff, tuple(vintage(rates, cutoff).values()),
                      "semiannual", "ACT/ACT")
six_year = curve.yield_decimal(72)
```

- Observation 区分观察日期、精确公告时间（未知为 None）、供应商可得时间、采集时间、版本和来源。
  日期精度的版本统一延迟到纽约次日零点切换，供应商版本截止日也按相同延迟失效。
  `vintage(..., local=True)` 还要求当时已采集。缺失符号点号保留为未知。
- TreasuryCurve 保留同一观察日的 DGS 常期限收益率、期限、单位及调用者指定的计息与日计数约定。
  节点间按月数线性插值，输出小数，拒绝外推。此处尚未引导构建零息贴现曲线。
- [event_calendar 示例](../tests/test_macro.py)以原始发布的 Observation、Consensus 快照和
  真实交易日收盘时间为输入。必须传带时区的时间戳，日频 UTC 零点标签不能替代真实收盘。
  按序列、观察期、单位配对，取公告严格之前最后一次预期，实际减预期得到 surprise。
  只在数据可得后的首个收盘展示。没有精确公告时刻不能计 surprise，真实历史预期需要外部授权样本。
- 2026-12-13 在线获取并回放 2023 年一季度 GDP 的四个版本，另核对 2023-05-01 的
  DGS2 和 DGS10 归档节点。经济事件及预期仅用合成样本验证。

## I · 本地研究和规模诊断

对同一时段的美股快照离线运行。使用上文归档的 SEC 和 GDP 目录可额外复现 AAPL
FY2023 与 2023 年一季度 GDP 的限定研究。不传这两个参数时可处理其他美股快照。
若需重建样本，先按 [Tiingo 指南](tiingo.md#incremental-updates) 在隔离库规划并核对额度。
下列第二条命令会联网，已有数据可跳过。

```bash
py=.venv/bin/python
scope=(--exchange XNAS --symbols AAPL MSFT AMZN --start 2022-01-03 --end 2024-12-31)
"$py" -m qfe_infra.datasets update-tiingo "${scope[@]}" --dry-run
"$py" -m qfe_infra.datasets update-tiingo "${scope[@]}" --max-requests 6 --min-interval 2
snap=$("$py" -m qfe_infra.datasets export --vendor TIINGO "${scope[@]}" --include-actions --validate)
"$py" -m examples.real_data_study "$snap" --sec "$SEC_ARCHIVE" --gdp "$GDP_ARCHIVE" --copies 32
```

SEC_ARCHIVE 和 GDP_ARCHIVE 是本地目录路径。study.json 记录来源哈希、逐股覆盖率、
缺失计数、成交与公司行为数、净值误差、耗时和 tracemalloc 峰值（不包含全部进程内存）。
study.csv 按交易日与股票对齐 20 日动量、波动率和未来五期收益，后者只能用于研究。
可选估值仅覆盖 AAPL，宏观版本以美股开盘之前的 UTC 零点查询。缺少版本、预热不足及标签
未成熟时保留空值。ledger.csv 是独立买入持有账户的逐日对账，未用标签决定交易。

2026-12-13 WSL 实测 753 个会话、三只股票共 2,259 行，无行情缺口，三笔成交，
25 条公司行为，最大净值误差低于 1e-9 美元。每只股票有 727 对有效动量与收益。
另将三条序列各复制 32 次，校验 96 列、72,288 行的读取、因子和标签计算。
复制列只用于压力测试。三只股票为事后挑选的存续公司，存在选择与幸存者偏差，
五期标签也有重叠，不能据此推断全市场表现或因子显著性。
