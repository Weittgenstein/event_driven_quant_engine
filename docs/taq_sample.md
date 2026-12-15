# NYSE Daily TAQ 成交与最优报价抽查

[离线核验脚本](../examples/taq_sample.py)固定
[NYSE 公开样本](https://ftp.nyse.com/Historical%20Data%20Samples/DAILY%20TAQ/)
中 2026-07-01 的证券主表、成交文件前 8 MiB 和 NBBO 文件前 12 MiB。
三份输入均按字节数和 SHA-256 核验。已归档时只运行下列命令，需安装 `.[research]`。

```bash
.venv/bin/python examples/taq_sample.py market_data/expansion/taq --output outputs/expansion/taq
```

首次获取时可用以下 Bash 命令在新目录下载，共 21,407,301 字节。已存在的目录不会被覆盖。

```bash
(
  set -eu
  mkdir -p market_data/expansion
  mkdir market_data/expansion/taq
  cd market_data/expansion/taq
  source_url='https://ftp.nyse.com/Historical%20Data%20Samples/DAILY%20TAQ'
  master=EQY_US_ALL_REF_MASTER_20260701.gz
  curl -q -fsS --max-filesize 435781 -o "$master" "$source_url/$master"
  for spec in TRADE:8388608 NBBO:12582912; do
    file="EQY_US_ALL_${spec%:*}_20260701.gz"
    size=${spec#*:}
    curl -q -fsS --max-filesize "$size" --range "0-$((size-1))" \
      -o "$file.partial" "$source_url/$file"
  done
)
```

## 核验结果与边界

按 [NYSE 文件规范](https://www.nyse.com/publicdocs/nyse/data/Daily_TAQ_Client_Spec_v4.2.pdf)
的代码、时间和序号顺序核对记录。主表通过 gzip 和尾记录核验，含 12,969 个唯一代码。
三行存在非 ASCII 字节，只解析 ASCII 证券代码。两个行情文件均缺少 gzip 尾部及每日计数，
仅能验证前缀。舍去未换行的残片和最后一个代码 AAL 的整组记录。先按文件分别确认已看到
下个代码，再取交集，得到 25 个证券代码。另有一个代码只有报价。字母序取样包含多种证券，
不能代表全市场、全部交易日或普通股总体。

| 2026-12-15 本机复核 | 成交文件 | NBBO 文件 |
| --- | ---: | ---: |
| 前缀中已换行的数据行 | 294,308 | 578,193 |
| 舍去末组后 | 226,155 | 472,063 |
| 其中参与方时间晚于 SIP 时间 | 0 | 60 |
| 两侧都有完整分组的记录 | 226,155 | 472,002 |

`summary.json` 保存上述统计、源摘要和三个 Parquet 文件的 SHA-256。

- `trades.parquet` 和 `nbbo.parquet` 分别收录交集中的 226,155 条成交文件记录和
  472,002 条报价。列名中的空格改为下划线。15 列成交字段和 30 列报价字段均保留原始文本，
  包括价量、交易所、条件代码中的空格和序号。按纽约时间解析 SIP 发布时钟 `sip` 和
  参与方时钟 `participant`，转换到 UTC 纳秒。没有历史本地接收时钟，未推算传输延迟。
- `pairs.parquet` 的 `trade_row` 和 `quote_row` 分别对应两张表中的 `row`，原文件表头后的
  第一条记录为 1。每条成交文件记录只匹配同一证券严格更早的最后一条 NBBO，
  报价同刻时保留文件内序号顺序。无先前报价时留空。

使用全国最优价量字段，触发更新的交易所本地报价可能不同。先前报价中 224,770 条买卖
价量为正且买低于卖，1,138 条锁价，241 条交叉，6 条缺少有效双边价量。无效时也保留
最近一条，禁止回退选取旧报价。本机另从两张 Parquet 源表按列拼回全部 698,157 行，
逐行匹配前缀解压后的原文。用整数纳秒和二分查找独立核对全部配对行号与时间，
以十进制价格复算分类，结果一致。

成交文件保留 4 条事后标记撤销的原成交（08）和 4 条撤销记录（10）。
`Trade_Correction_Indicator` 与配对表的 `correction` 仅供审计，不能按事后标记在原成交时点剔除记录。
本次检验止于原始记录配对，不认定可成交性，不将事后标记或合并报价直接送入
[单场所订单簿](book_replay.md)。样本留在本地，更长的日期范围需另核对
[NYSE 数据许可](https://www.nyse.com/data-products/catalog/daily-taq)。
