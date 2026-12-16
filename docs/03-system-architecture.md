# 03　系统结构与代码入口

```mermaid
flowchart TD
  UI[Streamlit + Plotly] -->|本地 HTTP| API[FastAPI]
  API -->|显式设置| DB[(SQLite)]
  API --> G[LangGraph · Harness]
  G <-->|会话与检查点| DB
  G --> P[意图识别与规划]
  P <-->|原生工具提议| L[Ollama]
  P --> C[上下文与工具选择]
  C --> A[白名单与 Pydantic]
  A --> T[LangChain StructuredTool × 8]
  MCP[可选 MCP stdio] -->|只读离线| T
  T --> R[Router + 数值计算]
  T --> I[BGE / FAISS + BM25 → RRF]
  R --> F[本地模拟快照]
  R --> S[SEC Company Facts / Submissions]
  R --> H[Alpha Vantage 日线]
  I --> D[知识卡与历史披露]
  T --> O[观察与状态更新]
  O -->|继续或补证| C
  O --> V[来源与数值核验]
  V -->|结构化报告| API
  V --> J[JSONL 审计记录]
  E[评测任务] --> G
  E --> X[原始记录与评分]
  X --> UI
```

[app/ui.py](../app/ui.py) 只通过 HTTP 请求研究结果，首页的演示曲线直接读取固定模拟数据。[backend/main.py](../backend/main.py) 将访问码散列后作为用户命名空间。研究入口为 POST /research，设置、历史、恢复分别使用 /memory、/history/{job} 和 /resume/{job}。每次请求创建独立 Harness、模型调用记录和 Router，避免跨任务共享瞬时变量。

## 数据契约

[providers/data.py](../providers/data.py) 的 FinancialDataProvider 协议只规定 read(symbol, field)。Record 携带代码、币种、报告期、数据时间、类别、来源、值和警告。Fixture 生成模拟序列和带发布日期的真实历史摘要。Router 按字段路由，并在同一任务内复用已获取的 Record。在线取数失败会带回降级原因，禁止真实与模拟价格混算估值。全池筛选遇到混合来源会统一改用演示池。

[SEC 官方 API](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) 提供 companyfacts 和 submissions。年度流量只使用 US GAAP、USD、10-K、FY，期间长度限定 330 至 380 天，存量按期末配对，比较期同样检查日期间距。同一结束日取较新披露值。复述后的历史序列可能引入未来信息，不能直接回测。公告接口只读取最近匹配的提交元数据。未解析发行人自定义 XBRL 标签，部分字段会缺失。

[Alpha Vantage](https://www.alphavantage.co/documentation/) 使用 TIME_SERIES_DAILY，按日期排序、校验正收盘价和股票代码。IBM 仅可在 Provider 层用官方示例验证。抓取采用单进程互斥、请求前等待 1.1 秒、成功响应缓存 24 小时。未实现多机全局配额，运行者需遵守实际许可和账户限制。

## 检索与信任边界

[rag/bge.py](../rag/bge.py) 用 NumPy 与 SciPy 执行四层 BERT 前向传播，从本地 safetensors 加载参数，取归一化 CLS 向量。FAISS IndexFlatIP 与 BM25 分别排序。RRF 累加 1/(60+名次)，按已标注术语门控后返回最多三条。[rag/index.py](../rag/index.py) 按页和字符片段保存文档位置，每段最多 380 字符，步长 330。CLI 文档不进入预置查询库。

## 可替换边界

扩展市场时需同步处理代码白名单、币种、交易日历、年度口径和数据许可。只改股票代码不能解决可比性问题。跨进程调用可用 [tools/mcp_server.py](../tools/mcp_server.py)，与原生工具共用输入校验，独立进程没有会话写权限。默认 Web 路径直接使用 LangChain，免去 stdio 初始化成本。
