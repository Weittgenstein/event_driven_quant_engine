# Phase 9 时点化财报

## 标准化输入

`quant_engine.fundamentals.Statement` 表示一份完整的单季版本。CSV 为 UTF-8，表头如下。

```csv
symbol,filing_id,fiscal_year,quarter,period_end,published_at,available_at,revenue,net_income,operating_cash_flow,capex,assets,liabilities,equity
DEMO,Q4-v1,2023,4,2023-12-31,2024-02-01T16:15:00-05:00,2024-02-02T01:00:00Z,100,10,12,3,200,70,130
```

每个输入使用单一来源。财政年度和季度由数据源给出，支持非自然财年。收入、净利润、
经营现金流与资本开支使用单季美元金额，资本开支按正向支出记录。资产、负债和权益使用
季末余额。缺项留空，零保留。导入前须将累计流量转换为单季，不能把全年报表直接写成第四季。

公开时间 published_at 与历史数据源实际可得时间 available_at 都必须带时区。
使用二者较晚值。禁止用报告期末或事后推算的日期代替历史披露时间。
修订用新 filing_id 和实际修订发布时间追加，整行替换，缺失字段不继承。
同一股票同一财季同一发布时间只接受一个版本。
`read_statements(path)` 读取并校验，`write_statements(rows, path)` 只新建文件，
`fingerprint(rows)` 计算与输入顺序无关的规范化摘要。真实数据放在 Git 忽略的 market_data/ 下。
