# Phase 28 · 持续模拟账户的定时监督和恢复

[paper.v2 账户](paper_accounts.md)保存资金、授权和监督进度。宿主执行监督和续权。
[外部纸面确认](external_paper.md)只有独立只读入口。所有订单都留在本地模拟器。

## 定时执行

在项目根目录使用 `.[tools]`，历史回放另装 `.[research]`。以下示例创建一个新账户。

```bash
root=$(mktemp -d)
account_cli() {
  .venv/bin/python -m quant_engine.paper.manage --root "$root" --account demo "$@"
}
account_cli create
account_cli supervise --interval-seconds 60
account_cli status
```

由主机定时器每分钟调用一次相同的 supervise，指定同一绝对路径和账户。
没有安装常驻服务。也可用 `Account.supervise(60)`。首次成功调用持久化固定周期
（1 到 86,400 秒），以此时为起点。原有未启用账户仍按原协议重放。
早到不能推迟下次检查。晚到按原始节拍补算错过的次数，跳过的检查不会被计成成功。
回放模式才接受 `--as-of`。行情时钟和收盘下单的有效期不因检查而刷新。

- 监督检查、心跳、重投、下单及行情推进都在同一账户事务里先检查到期，再检查漏检。
  一次完整周期仍未检查（当前时间 ≥ next_due 加周期）便撤权并撤单，原因记为
  `supervisor_gap`。与过期同时出现时以 `expired` 为准。必须恢复监督并由宿主重新授权。
  两个进程都离线时没有即时动作，重连后的第一条指令先执行保护，开盘撮合也遵守这个顺序。
- 以最后一次已提交的 watermark 为准，检查 `supervision` 内的 next_due、checks、
  missed 和 breaches，以及 overdue、stale、unpriced、剩余额度和授权秒数。
  status 不推进时间，supervise 返回本次撤单回报。完全中断须由独立主机监测最后成功时间。
  行情隔夜变旧很正常，收盘时的过期报价仍然拒绝下单。
- 宿主在有效期内使用
  `new = account.renew(old, expires_at=later, paper_orders=True)`，或
  `renew --task NAME --key OLD --expires-at TIME --allow-paper-orders`。
  截止时刻只能延后。轮换标识和保留挂单、已用订单数、原风险限额在同一事务完成。
  续权不能把旧批次归到新标识，需查询已有委托。续权回执不明时核对日志，
  无法确认权限时用 stop 保护账户。交接给另一任务要先 revoke 再签发新授权。

## 备份与恢复

```bash
account_cli backup --archive "$root/demo.backup"
# 仅在原实例已隔离、目标账户文件丢失且独立留存的最新摘要与备份一致时执行
account_cli --expected-checksum "$latest" restore --archive "$root/demo.backup"
```

`quant_engine.paper.recovery.backup_account(root, account, destination)` 通过
[SQLite 备份接口](https://www.sqlite.org/backup.html)复制并完整重放，返回摘要。
备份含历史授权标识，须限制访问。实际使用时把备份和最新确认摘要独立保存在故障域外。每次写入都要更新外部摘要，
旧备份即使内部自洽也不能恢复到新进度。恢复时必须提供可信的最新值，单靠备份内的
哈希链无法发现整库回滚。先隔离旧写入者，禁止同时启用两个副本。

`restore_account(root, account, source, expected_checksum=latest, as_of=None)`
核对原生表结构、完整性、每次状态、账户和精确末端。只在私有副本上推进心跳、
撤销余下授权和挂单，检查资金和持仓未变，再以本地硬链接排他发布。拒绝覆盖、
符号链接文件、日志残留和额外触发器。保留监督时钟、既有停机和已提交收盘。
需要同一可信用户、Linux 本地文件系统。没有异机共识或跨站自动切换。
丢失行情不能靠回拨时钟补送，备份落后或行情缺口无法补齐时须隔离核对。

## 八日复现

```bash
.venv/bin/python examples/paper_supervision.py
.venv/bin/python examples/paper_supervision.py --snapshot market_data/snapshots/snapshot-*
```

只操作临时账户。首日收盘下单后续权，第二日开盘成交。随后监督任务中断三个交易日，
行情进程持续工作。每六小时一次的检查漏掉 22 次，跨周末计入，但只记一段中断。
恢复监督并换任务后，第六日带挂单备份，隔离模拟损坏的原库，再恢复并重投最后一帧。
两个样本均为两笔成交、两笔撤单、最终 8 股、费用 2.02 美元，44 条日志记录。
用实际两次开盘价和末日收盘价独立复算，合成账户净值 100,012.78 美元，
本地三股快照 2022 年首八个交易日的 AAPL 账户净值 99,947.69 美元。
行情接收时间和执行均为模拟，外部确认数为零。
