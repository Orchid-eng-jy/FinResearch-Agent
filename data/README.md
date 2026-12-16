# 研究数据出处

pool.json 的金额、权益、股数和收盘价均为手工设计的合成数据，日期用于教学。providers/data.py 依照池内顺序与固定种子生成 64 个工作日的价格路径。财报字段金额单位为百万美元，shares 为百万股，close 为美元。经营风险、影响及待验证项是研究示例。不要将模拟数值与发行人真实公告混用。

历史摘要由下列发行人公开材料整理，仅用于展示来源与事件分层。

| 代码 | 发布日 | 原始材料 |
|---|---|---|
| AAPL | 2024-10-31 | [Apple 第四财季业绩](https://www.apple.com/newsroom/2024/10/apple-reports-fourth-quarter-results/) |
| MSFT | 2024-07-30 | [Microsoft 2024 财年第四季业绩](https://www.microsoft.com/en-us/investor/earnings/fy-2024-q4/press-release-webcast) |
| AMZN | 2025-02-06 | [Amazon 2024 年第四季业绩](https://ir.aboutamazon.com/news-release/news-release-details/2025/Amazon-com-Announces-Fourth-Quarter-Results/default.aspx) |

knowledge.json 为项目自编术语卡，编号对应数组次序，依据 [指标说明](../docs/01-finance-basics.md) 与 [Investor.gov 的年报阅读指南](https://www.investor.gov/introduction-investing/getting-started/researching-investments/how-read-10-k)。知识卡的 asof 为演示快照基准日。在线 API 的返回只保存在本地私有缓存中。
