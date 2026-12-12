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
