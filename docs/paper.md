# Phase 22 · 本地模拟交易与运行

[输入流](paper_feed.md) · [经纪商](paper_broker.md) · [独立进程](paper_transport.md) · [策略账簿](strategy_books.md) · [LLM11 单独授权](llm_agents.md#llm11)

在 Linux 或 WSL 运行。安装 `.[tools,risk]`，使用本地历史快照另装 `.[research]`。
CLI 启动固定的本机子进程。一个工作目录下每个任务单独开户，任务 ID 与授权账户名
共同标识它。重复执行 start 会新建任务，断线后用原 ID 恢复。模拟本金 10 万美元。
本地目录由同一可信运行用户独占，不提供跨用户认证。禁止把目录交给模型或提交版本库。

需要跨任务保留账户、精确报价或公司行动时，使用 [Phase 23 持续账户](paper_accounts.md)。
本页命令保留原有单任务演练。

## 可复现的进程演练

```bash
paper_cli() { .venv/bin/python -m quant_engine.paper --root outputs/paper "$@"; }
mid=$(paper_cli start --paper-account drill --clock replay --rule fixed |
      .venv/bin/python -c 'import json,sys; print(json.load(sys.stdin)["mission_id"])')
paper_cli run "$mid" --paper-account drill --synthetic --lose-reply
paper_cli status "$mid"
paper_cli run "$mid" --paper-account drill --synthetic
paper_cli stop "$mid" --paper-account drill
```

第一次 run 和随后的 status 预期返回 2。经纪商已提交第一单，回执丢失，
客户端的已确认订单数仍为零。重连先查询，再补完同组剩余指令。
重投相同合成流会识别前 22 帧重复，最终 44 帧、3 次调仓、6 笔成交，
累计费用 20.42 美元，末日净值 99,433.22 美元，与 21D 一致。
改用 `--limit 22` 可在首批未成交时结束本轮，再用 stop 测试撤单。

- start 默认绑定 `wall` 时钟。run 用 `--input path.jsonl` 逐行接收数据，
  `--limit N` 限制当轮读取条数。可由主机定时调用，不需要保持终端连接。
  单一消费者必须能够重投最后未确认的输入。操作前后检查当前 UTC 时间，
  阻塞的读取本身没有调度超时，生产者应提供有界批次或自行管理读超时。
- `--clock replay` 只用于离线演练。逻辑时间随接收时间单调推进。
  `--as-of` 可指定更晚的带时区时间验证过期，不能回拨。先到的收盘可能让缺失的
  早盘失效。重复帧不会刷新发布时间。无法补齐时停止账户，重新建立可信输入序列。
  `--synthetic` 和 `--snapshot DIR --start YYYY-MM-DD --end YYYY-MM-DD` 均为回放输入。
  每次 run 可以从源头重读。无输入的 run 用于重连、查单与完成挂起工作。
- 账户寿命和模型预算按[宿主实际经过时间](architecture.md#mission-duration-and-market-clocks)计，
  包含等待与重连。回放行情跨过数年不会消耗数年的任务时限。
  当前行情按 UTC 和实际经过时间推算的较大年龄检查是否过期。该年龄下限不用于
  放行未来回执。即使主机校时，行情的时间顺序、授权截止和停止信号仍独立检查。
- status 是只读的本地确认视图。检查 `phase`、`stale`、`age_seconds`、`alerts`、
  `unknown`、`working` 和 `stop_requested`。断线期间以经纪商记录为准，恢复时核对。
  CLI 输出 JSON，0 表示本次命令成功，1 表示不可用或授权错误，2 表示断线、待处理、
  运行时输入告警或停止尚未确认。参数错误按 argparse 约定返回 2。
- stop 先持久化停止请求。如工作进程在忙，另一条本地连接直接阻止后续提交并撤销
  余单。与成交竞争时遵循经纪商事务顺序。等待 `stopped=true` 且 `working=[]`，
  未确认则重试 stop。已成交持仓留在账本，停止不会自行平仓。

## 主机与账户边界

`quant_engine.paper.operations` 暴露 `start`、`run`、`status` 和 `stop`。
`Grant` 由可信宿主指定，账户名必须逐次匹配。默认 60 秒行情年龄、256 帧、
64 个逻辑订单、80 次提交尝试、每笔不超过 42,000 美元和一小时实际寿命。
生命周期按主机时间计。过期会在工作进程下一次检查时触发撤单，离线期间没有后台看门狗。
进程内使用同一经纪商实现，`process=True` 启动独立进程。
每次加载绑定整个 Python 包的摘要，版本变化只允许恢复对账和停止。

1. 客户端只在连续行情前缀上推进。收盘后用实际成交重建三个策略账簿，沿用 21D 的
   目标和风险上限。先卖后买，不预支卖款。开盘容量不足时只分配实成交股数及佣金，
   剩余取消。极端跳价可能让个别账簿失去收益率的分母，任务按 `portfolio_unavailable`
   停止，保留已确认的现金和持仓。规则、执行和对账均可脱离语言模型。
2. 每次外部写入前，客户端把唯一未决操作与参数写入 `mission.sqlite3`。
   订单键由任务、收盘序号和证券生成。经纪商在 `paper.sqlite3` 独立提交。
   支持查询的本地强一致账本是重试前提。未知时先核对完整快照、通知前缀和原订单。
   只有确认未生效、时点与授权仍有效、额度足够才用原键重发。
3. 客户端用成交重新计算资金、持仓和净值，独立检查风控、时钟、佣金、
   部分成交与剩余取消。相同快照不会二次入账。出现未经授权的额外订单、回报改写或
   账本不符时进入 `blocked`，保留原记录，尝试停止专用账户，需人工核对。
   不得通过删除数据库或更换订单号解除故障。
4. `summary.json`、`trace.jsonl` 和 `confirmed.json` 是可再生成的本地视图。
   `recovered` 只计常规重连确认的已生效操作。停止通道的确认另见 `stop_receipt`。
   本地快照保存完整历史，只面向有界日频账户。单条传输上限见[通道约束](paper_transport.md)。

## 离线核验

复用了[三股历史窗口](paper_feed.md)的 64 帧。固定预算 11 单、费用 17.44 美元、
净值 99,513.40 美元。最小方差 13 单、费用 19.39 美元、净值 99,368.87 美元。
所有成交均由本地经纪商模拟。未计滑点、排队、真实网络延迟或冲击。
对照 [模拟交易的限制](https://docs.alpaca.markets/us/docs/paper-trading)与
[客户订单标识](https://docs.alpaca.markets/us/docs/working-with-orders)，
Phase 22 的执行器不连接该厂商。Phase 28 的[外部核验](external_paper.md)只读。故障注入覆盖进程退出、并发、响应丢失和重复投递，
不保证跨主机断电恢复。SQLite 原子性边界见[官方说明](https://www.sqlite.org/atomiccommit.html)。

另用命名管道向独立 CLI 工作进程投递 22 帧合成数据。最小方差任务
有 2 笔挂单时保持管道打开，让工作进程等待下一帧。第二个 CLI 进程发出 stop，
先得到 `stop_requested=true`、`stopped=false`，此时经纪商已撤掉两单。
再投递第 23 帧开盘数据，工作进程确认停止，已确认帧数仍为 22，成交为零。
这条停止路径可在等待输入时保护账户，读取操作本身仍需数据或文件结束才能返回。
