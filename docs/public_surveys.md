# 家庭资产负债与机构持仓的真实数据核验

[离线入口](../examples/public_surveys.py)核验两份独立的固定版本，分别报告家庭调查和机构申报的覆盖与差异。
两份样本不做拼接，也不用于交易或参数估计。

```bash
.venv/bin/python examples/public_surveys.py
.venv/bin/python examples/public_surveys.py --as-of 2026-12-15T05:37:00Z
```

默认从 `market_data/expansion/survey` 读取 ZIP 和同名的 `.zip.json` 清单，
在 `outputs/public_surveys` 新建报告目录。显式加 `--fetch-missing` 可从下列官方地址
补齐缺失的文件对，各最多一次请求。仅 SEC 需要 `SEC_USER_AGENT`。单边缺失、内容变更或
校验失败时停止，保留原文件供调查。SHA-256 固定在代码中，官方替换同名文件后需要单独核验新版本和单位。

可选的 `--as-of` 只表示本地归档截止时点，须带时区，默认当前 UTC。两份归档均须满足
HTTP 最后修改时点不晚于本地接收时点，本地接收时点不晚于截止时点。新下载的副本须使用自己的接收时点。
HTTP 时间仅作来源核对。这批下载无法证明历史首次披露的精确时间或当时的供应商版本。

## 2022 年家庭金融调查

[美联储 SCF 摘要](https://www.federalreserve.gov/econres/scf_2022.htm)的
[CSV ZIP](https://www.federalreserve.gov/econres/files/scfp2022excel.zip)
为 2026-11-18 版，3,082,393 字节，币值为 **2025 年美元**。
按 [SCF 加权说明](https://www.federalreserve.gov/econres/scf_faqs.htm)
对每个插补版本分别计算 WGT 加权均值，再对五个估计等权平均。
`scf_2022.csv` 保留五行，`summary.json` 报告点估计。未使用重复权重，无抽样误差或置信区间估计。

2026-12-15 本地核验了 4,595 户、22,975 行。每个 YY1 的五个 Y1 均唯一且权重为正。
资产减债务与净资产的最大绝对差为 0.0653 美元，逐行容差为 0.001 美元加资产的十亿分之一。
加权平均净资产为 1,159,447.40 美元，HEQUITY 和 HDEBT 的加权均值分别为 0.57988 和 0.77428。
用标准库 CSV 和 Decimal 独立复算，三项金额均值与 NumPy 2.5.3、pandas 3.0.6 结果的最大差低于 1.4e−10 美元。

## 2023 年第四季度 Form 13F 申报

[SEC 2023Q4 ZIP](https://www.sec.gov/files/structureddata/data/form-13f-data-sets/2023q4_form13f.zip)
为 [2024-03-12 重整版](https://www.sec.gov/data-research/sec-markets-data/form-13f-data-sets)，
73,022,463 字节。按申报日划分季度。9,196 份申报对应 8,603 个 CIK 和 31 个报告期。
持仓日或季末不可当作已知申报的日期。

按 ACCESSION_NUMBER 分开原报与修订，排除 13F-NT 及其修订通知后，7,519 份持仓报告
中有 299 份修订，明细共 2,886,468 行。逐条核验所属申报与 INFOTABLE_SK 的联合唯一性。
按[该批次的整美元口径](https://www.sec.gov/rules-regulations/staff-guidance/frequently-asked-questions-about-form-13f)
逐份对比明细和汇总。`form13f_2023q4.csv` 保留明细合计减申报汇总的差异和保密标记。
行数有差异的 189 份，金额有差异的 370 份，两者取并集共 **492 份**。另用标准库 CSV 和整数逐行复算，三项计数一致。

差异保留在结果中，尚未逐份追溯原始申报，不能直接判为填报错误。审计未合并修订、还原保密持仓、
映射证券身份或认定可用于资产需求识别的外生冲击。
