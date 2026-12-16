# FinResearch-Agent｜个人项目

**本地金融研究助手**　Python、LangChain、LangGraph、Ollama、FastAPI、Streamlit、SQLite、FAISS、Docker

- 设计并实现 11 节点 LangGraph 执行循环，注册 8 个只读金融工具，支持模型原生函数提议、参数校验、计划补全、异常重试、SQLite 检查点和 JSONL 追踪。另实现 MCP stdio 适配器并验证返回结果一致性。
- 开发美股诊股、自然语言筛选、历史披露追踪和多轮研究工作台，覆盖 3 家演示公司。以 Python 实现 PE、PB、ROE、营收增长率、累计收益率、年化波动率和最大回撤，处理缺失值及跨来源混算。
- 结合 BGE、FAISS、BM25 与 RRF 构建可溯源术语检索，实施证据校验、无证据拒答和外部指令过滤。实现 EDGAR 数据适配器和历史日线接口，用官方 IBM 示例验证行情读取。
- 设计 46 道固定任务，以同一 qwen2.5:7b 模型运行三组对照共 138 次。纯模型、原生工具与检索、完整执行框架分别通过 2、28、46 题。完整组 P50 为 2.12 秒，P95 为 5.50 秒，两次受控超时均经重试恢复。完成 95 项自动化测试和 Docker Compose 双服务验证。

**面试说明**　项目借助 AI 编程工具完成。以上评测针对离线模拟快照、已知题库和受约束的回复生成，未评估真实投资收益。EDGAR 未进行真实联系标识下的在线验收。27B 诊股单次样例与 7B 批量评测不可混用。

[代码与使用说明](README.md) · [实验口径](docs/06-evaluation.md) · [原始结果](artifacts/scores.csv)
