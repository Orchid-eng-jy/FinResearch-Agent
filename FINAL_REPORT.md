# FinResearch-Agent 交付报告

2026-12-16 · 本地研究原型 · Python 3.10

**交付范围**　从空目录完成本地可运行的研究助手、三组真实模型实验、部署配置和中文学习材料。已启动并验证本地工作台与 API，服务仅绑定服务器回环地址。未向公网、GitHub 或任何第三方发布仓库。内置财务和行情均为模拟数值。三份公开历史披露只作资料引用。无证券账户接入和交易工具。

## 打开或复现

- 当前服务器上的 [工作台](http://127.0.0.1:8571) 和 [API 文档](http://127.0.0.1:8765/docs) 已经检查。远程浏览器需先配置 SSH 本地端口转发，见 [README](README.md)。若服务已在运行，无需重复启动。
- 先试「分析苹果」，接着问「它的最大回撤呢？」。需要模型执行轨迹时打开侧栏的本地模型开关。离线规则模式为默认界面设置。访问码只在本地研究空间使用。
- 在当前项目根目录执行以下命令可重建或重新启动。Ollama 独立运行，可选用 scripts/ollama.sh 启动当前用户的本机实例。如果已有自己的服务则配置 FIN_OLLAMA_URL。

```bash
bash scripts/install.sh
bash scripts/test.sh
bash scripts/start.sh
```

在另一个终端可运行 `.venv310/bin/python scripts/smoke.py`。完整复测用 `bash scripts/evaluate.sh`，需要 qwen2.5:7b 和本地 BGE。浏览器脚本需要另装 Playwright 与 Chrome。本次使用 Playwright 1.52.0 和服务器已有的 Google Chrome。测试工具独立于运行依赖。

## 功能清单

| 领域 | 实际完成 | 可查证据 |
|---|---|---|
| 研究体验 | Streamlit 八页、Plotly 价格图、组合诊断、按 PE/PB/ROE 合取选股、历史公告、术语问答、访问码隔离的研究记录 | [首页](artifacts/screens/home.png)、[诊股](artifacts/screens/report.png)、[报告下半页](artifacts/screens/report_detail.png)、[筛选](artifacts/screens/screen.png)、[洞察](artifacts/screens/news.png)、[知识库](artifacts/screens/rag.png)、[历史](artifacts/screens/history.png) |
| 执行框架 | LangGraph 十一个命名节点、LangChain 八项工具、Ollama 原生函数提议、规则补全、预算、重试、在线降级补证、数值与引用核验 | [状态图](docs/03-system-architecture.md)、[真实轨迹](artifacts/trace.json)、[执行页面](artifacts/screens/trace.png) |
| 记忆与观测 | SQLite 用户隔离、会话、关注、显式偏好、历史与任务检查点，JSONL 记录结构化状态、模型参数、计数与工具摘要 | [Memory](agent/memory.py)、[请求过程](docs/04-request-lifecycle.md) |
| 数据与计算 | 固定 Provider、SEC 年度数据及披露元数据、Alpha Vantage 日线、七项可复算指标、缓存、缺失处理和混源限制 | [数据说明](data/README.md)、[计算](providers/metrics.py)、[测试](tests/test_data.py) |
| 知识和安全 | BGE CPU 前向推理、BM25、FAISS、RRF、摘取式问答。独立 PDF、HTML、TXT 检索命令。来源白名单、可疑文本过滤、参数与计划校验 | [安全说明](docs/05-ai-safety.md)、[代码审查](docs/09-code-review.md) |
| 实验 | 46 题三组实验、原始日志、评分表、可视化、只读 MCP stdio 对照 | [实验](docs/06-evaluation.md)、[评测页面](artifacts/screens/evaluation.png)、[MCP 数据](artifacts/mcp.json) |
| 学习与项目材料 | 中英文 README、中文学习文档、52 道面试题与参考答案、源码 MIT 许可 | [金融入门](docs/01-finance-basics.md)、[问答](docs/07-interview-qa.md)、[简历](RESUME.md) |

## 验证结果

- Ubuntu 22.04.5、Linux 6.8、x86_64。检查时磁盘可用约 542 GiB、内存总量约 1 TiB、128 个逻辑 CPU。四张 A100 当时已有任务，未使用 GPU。自有 Ollama 低优先级进程，单并发，每请求 10 个 CPU 线程。未安装系统级软件。
- 独立 .venv310 使用 Python 3.10.12。锁定 [105 个包](requirements.lock)，uv pip check 通过。LangChain 1.4.10、LangGraph 1.2.25、FastAPI 0.162.5、Pydantic 2.14.4、Streamlit 1.51.0、FAISS CPU 1.16.1。BGE 两个权重文件使用本机已有副本并校验 SHA-256，未改动原 RAG 仓库。
- [Pytest](artifacts/pytest.txt) 95 项通过，1 项来自 FastAPI 的 OpenTelemetry 弃用警告。Ruff 检查通过。Playwright 逐页操作并生成 9 张实际截图。五次本地 API 请求覆盖报告、追问、筛选、知识与公告。
- Ollama 0.40.19。已核对模型列表与能力并 [实际调用工具](artifacts/ollama_probe.json)。产品优先 qwen3.8:latest，27.3B Q4_K_M。一次全量工具描述触发超时并回退，保留 [原始失败轨迹](artifacts/timeout_trace.json)。缩小报告候选集合与上下文后，实测一次报告 38.12 秒，模型完成两次调用。此样例与批量实验模型不同。
- Docker Engine 29.5.3、Compose 2.40.3。常规镜像在容器内访问 PyPI 时网络不可达。已改用 Dockerfile.offline 将相同 Linux 架构的已锁依赖复制到镜像内独立环境，成功完成 build、pip check、双服务健康检查及 MSFT API 诊股。复现命令为 `docker build -f Dockerfile.offline -t finresearch-agent:local .` 和 `bash scripts/docker-test.sh`。临时验证容器和测试卷已回收。实际使用可运行 `docker compose up --no-build`。
- [正式对照](artifacts/report.md) 三组均用 qwen2.5:7b 单次跑完固定的 46 题。A 通过 2 题，B 通过 28 题，C 通过 46 题。C 的模型工具提议命中 44 题，执行集合命中 46 题。两次超时分别重试成功。逐题评分见 [CSV](artifacts/scores.csv)，配置和快照见 [JSON](artifacts/summary.json)。从原始日志重算四份报告，内容一致。保留了 [提示词调整前的试跑](artifacts/pilot/README.md)。

## 未完成事项与边界

1. 未提供可用于 SEC 合规请求的真实联系信息，没有发送伪造请求。EDGAR 用固定结构样本验证解析与降级，未验证真实公司端到端结果。行情用官方 IBM 示例实际取得 100 条日线，日期从 2026-07-27 至 2026-12-15，未获取或分发三家公司需授权的真实价格。没有实时新闻流。在线不可用时明确降级。
2. 仅有 AAPL、MSFT、AMZN 三家公司。规则支持单一标的、三种筛选指标和有限同义表达。行情未复权，模拟工作日没有排除美股假期。知识库为小规模人工整理的资料，独立解析的文件不会改变共享语料。没有 OCR、实时公告正文理解或开放域知识保证。
3. C 使用确定性模板和受控摘取，完整报告的模型只选核查主题。满分来自已知题库，非盲测或实盘指标。B 与 C 的四个受控注入样本均没有触发标记，不能推断攻击成功率下降。内存与 CPU 统计仅覆盖评测客户端。
4. 本地访问码不等于面向公网的身份系统。审计副本和 SQLite 分开留存。线程超时无法强行终止运行中的请求。在线恢复与多用户并发仍需压力测试。未实现 P2 多 Agent、模拟持仓和异步队列。
5. 下一步先建立独立留出题和真实财报核对样本，再完善公告正文抽取、交易日历、权限与日志生命周期。优先验证数据可靠性和尾延迟，再扩大股票池。
