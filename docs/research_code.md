# LLM15 · 受限因子程序的生成和修复

在安装项目工具依赖的 Linux x86-64 主机上运行。要求系统 Python 与当前解释器
主次版本一致，并允许 [bubblewrap 隔离](isolated.md)。仅规则可省略两个模型参数。
模型推理需在可信主机安装 llama-cpp-python 并选择可信的本地 ChatML GGUF。

```sh
.venv/bin/python examples/research_code.py --execute \
  --model outputs/models/smol-09816acd.gguf --model outputs/models/smol-7be6f65f.gguf
```

`--execute` 仅批准本次算术任务。每次运行在 `outputs/research_code/<id>/` 下新建清单、
逐任务 JSONL 和 `results.json`。逐步记录调用意图、程序哈希、有限语法内的源码、
隔离回执、token 数、用时和终态。缺模型单列，规则无法完成或缺模型时 CLI 退出 2。
推理异常后成本标为不完整。未完成日志用于审查，重新运行会新建任务。

## 比较口径

- 宿主依照 [LLM14](literature.md) 的两份文献摘要与引用重新生成相同的合成设计。
  截止训练末日 2021-12-03，按日期和证券切出完整的 6 价与 21 价窗口。
  在无公司行动的样本上用 FactorEngine 独立计算 REV_5 与 MOM_20。
  只检验这两项算术，不运行原预注册试验，不读取留出集或发送订单。
- 模型仅收到公式说明、窗口约定以及可选的上次程序与错误类别。约束语法允许
  正负两种方向，分子、分母可各取首、次、倒数第二或末价。规则直接生成标准公式。
  生成程序在单次隔离进程内运行，单行只能索引当前窗口。宿主检查有限性、
  数量、程序摘要和全体数值，最大绝对误差不得超过 1e−12。
- 每个任务单独评测从零生成和注入反向程序后的修复。至多两次执行。
  只有数值或符号错误且程序属于上述语法时可修复一次。每任务最多 1,024 token，
  每次提示最多 1,500 字节，生成上限 48 token，30 秒在步骤边界检查。
  可信模型加载和阻塞推理没有硬实时保证。独立工作进程另有强制资源上限。

## 本地结果

2026-12-15，bubblewrap 0.9.0 和 llama-cpp-python 0.3.38，种子 42，贪心解码。
下表的 token 包含提示和输出，覆盖两项任务、两种起点和全部重试。

| 生成器 | 首次正确 | 自行重试后累计正确 | 注入反向后修复成功 | token |
| --- | ---: | ---: | ---: | ---: |
| 规则 | 2/2 | 2/2 | 2/2 | 0 |
| SmolLM2 09816acd | 0/2 | 0/2 | 0/2 | 690 |
| SmolLM2 7be6f65f | 0/2 | 0/2 | 0/2 | 690 |

规则在 2,820 与 2,640 行上的最大绝对误差均小于 1e−14。两模型从零生成时均有索引错误，
面对反向程序均保留错误符号。四个任务不足以估计通用编程水平。隔离拒绝、超时、
输出超额、进程清理与环境不可用单独测试，不计入生成器正确率。

工程参考（2026-12-15 核对）包括 [CS329Z 项目评测](https://cs329z.stanford.edu/project.html)
的基线与失败分析、[Codex app-server](https://github.com/openai/codex/blob/main/codex-rs/app-server/README.md)
的审批与事件分工、[llama.cpp GBNF](https://github.com/ggml-org/llama.cpp/blob/master/grammars/README.md)
的有限输出语法和 [bubblewrap](https://github.com/containers/bubblewrap) 的挂载与隔离选项。
