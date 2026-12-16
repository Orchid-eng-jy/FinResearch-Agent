# FinResearch-Agent

面向个人学习的本地美股研究助手。可查公司、筛选股票、追溯公告、学习财报术语，逐步查看工具输入和依据。**不交易，不接入证券账户。所有内置财务数值和价格均为模拟数据，公告为历史摘要。**

![工作台](artifacts/screens/home.png)

## 快速启动

在项目根目录使用 Linux x86_64、Python 3.10。安装脚本优先使用 uv，缺少时在本地引导环境安装。首次安装需要能访问 Python 包源。

```bash
bash scripts/install.sh
bash scripts/test.sh
bash scripts/start.sh
```

打开 [本机工作台](http://127.0.0.1:8571) 或 [API 文档](http://127.0.0.1:8765/docs)。远程服务器可在个人电脑运行 `ssh -L 8571:127.0.0.1:8571 用户名@服务器`。服务仅绑定本机。侧栏的随机研究空间访问码相当于本地口令，复制后可在新会话恢复。请勿发送给模型或他人。

1. 首页输入「分析苹果」，再问「它的最大回撤呢？」。在执行轨迹页打开该任务。
2. AI 选股输入「筛选演示股票池中市盈率低于 25、ROE 高于 15% 的公司」。模拟结果只有 AAPL。AMZN 缺少利润，PE 和 ROE 不参与匹配。
3. 查看市场洞察的历史原文链接，再在知识库输入「什么是 ROE？」。无证据的问题会拒答。
4. 关注与历史页可编辑偏好和关注列表，重新打开任务或清除会话。清除不影响独立的本地审计日志，详见 [安全说明](docs/05-ai-safety.md)。

## 可选模型与数据

默认界面使用规则规划，API 默认开启模型。开启侧栏「本地模型规划」前，在自己的 Ollama 服务用 `ollama list` 和 `ollama show qwen3.8:latest` 确认模型支持 tools。复制 .env.example 为 .env 后，按实际情况设置 FIN_OLLAMA_URL、FIN_MODEL。此服务器使用 11500，通用 Ollama 地址常为 11434。FIN_GPU 默认为 0。仅在你有权使用的设备上运行，应用不会自动拉取模型。模型不可用时提示并回退。

运行 `FETCH_BGE=1 bash scripts/install.sh` 安装并校验 BAAI/bge-small-zh-v1.5 的两个文件，或将已验证文件放入 .local/bge。没有权重时使用哈希向量和 BM25，界面显示降级。预置语料为编辑过的中文知识卡和三家公司的历史公告摘要。

在线模式使用 [SEC EDGAR](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) 和 [Alpha Vantage 日线](https://www.alphavantage.co/documentation/)。请按 [SEC 公平访问要求](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data) 在 SEC_USER_AGENT 写入自己的真实组织与联系邮箱。个人研究行情使用自己的 ALPHA_VANTAGE_KEY，须符合 [许可](https://www.alphavantage.co/terms_of_service/) 和账户限额。不要提交 .env 或转发缓存。两项都缺失时也能演示。缓存保留原获取时间，服务不提供实时报价。

## 实验与部署

- `bash scripts/evaluate.sh` 使用本地 qwen2.5:7b 从头运行 3 × 46 题，先归档旧输出。使用项目根目录的 .venv310。模型地址通过进程环境变量传入。仅重新评分可用 `.venv310/bin/python -m evaluation.report`。
- 服务启动后运行 `.venv310/bin/python scripts/smoke.py` 检查端到端请求并更新示例轨迹。浏览器回归需另装 Playwright 和 Chrome，运行 `python scripts/browser.py`，可用 CHROME 指定浏览器。
- 常规部署使用 `docker compose up --build`。若容器内无法联网，先在同架构 Linux 安装依赖，再运行 `docker build -f Dockerfile.offline -t finresearch-agent:local .` 和 `docker compose up --no-build`。不要与本机进程同时占用相同端口。容器默认使用规则与哈希向量，模型地址必须从容器可达。可用 `docker compose exec api python scripts/bge.py` 在常规镜像下载权重后重启 api。SQLite 持久化在命名卷。
- 本地演示只在单用户、受信任环境中运行。API 需要随机 32 至 64 位小写十六进制 Bearer 访问码。不要公开部署。

[English](README_EN.md) · [架构](docs/03-system-architecture.md) · [评测](artifacts/report.md) · [学习指南](docs/01-finance-basics.md) · [交付记录](FINAL_REPORT.md) · [简历](RESUME.md)

## 本地文档与可选工具协议

通过标准输入单独核查受信任文档，支持 txt、html 和有文本层的 pdf，单文件上限 4 MB。此命令不写入共享知识库。

```bash
source .venv310/bin/activate
python -m rag.inspect_file txt '最大回撤的定义' --date 2026-12-16 < docs/01-finance-basics.md
python -m tools.mcp_server
```

第二条 Python 命令供 MCP 客户端以 stdio 启动，只暴露 8 个离线只读工具。通过 `python -m evaluation.mcp_compare` 比较原生调用与 stdio 调用。

在当前用户已经安装 Ollama 且有本地模型的前提下，可单独运行 `bash scripts/ollama.sh` 启动低优先级本机实例。如已有服务，只设置地址即可。项目源码使用 [MIT 许可](LICENSE)，模型、外部公告和第三方数据遵守各自许可。
