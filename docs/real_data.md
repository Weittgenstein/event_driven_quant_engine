# Phase 10.5 · 真实数据与时点验证

## A · Tiingo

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
失败返回非零状态，数据库异常仅记录类型。哈希用于发现意外修改，不能证明来源真实性。

2026-12-13 在 WSL PostgreSQL 16 上完成合成、在线及新空库归档重放。
在线样本覆盖 21/21 个会话，两次公司行为，最大净值误差 0 美元。单股票核对不代表全市场覆盖。

## B–D · 证券历史、SEC 与估值

`SecurityHistory.read(path)` 读取 JSON 数组。每条记录包含稳定的 security ID、field、value、
effective（日）、published_at、available_at（带时区）、source、revision。
字段支持 ticker、member、delisting（每股美元退出所得，null 表示未知，0 表示明确零回收）、
shares（实际股数）、industry。例子见[测试](../tests/test_security_history.py)。
以生效日和两个信息时钟中较晚者之后的首个 UTC 会话为界，预告不得提前改变历史。
用 `history.as_of(day)` 查询包含退出者的截面。行情需先按稳定 ID 归档，不能按今天的代码回填。
把 `tuple(history.changes())` 传给 MarketPanel 的 changes 和回测的 universe_changes。
退市是终态。保留退出所得供研究，目前不自动生成清算成交。历史成分及行业仍需提供有授权的输入。

[SEC Company Facts](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)
只在显式调用 archive 时联网。设置 SEC_USER_AGENT，包含项目和联系邮箱。
从仓库根目录运行下列 Python 代码，后续复现直接使用已保存的 path。

```python
from datetime import date
from quant_engine.datasets.providers.public import archive
from quant_engine.datasets.providers.sec import fiscal_year, shares
from quant_engine.datasets.history import SecurityHistory
from quant_engine.fundamentals import attach_statements, write_statements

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
