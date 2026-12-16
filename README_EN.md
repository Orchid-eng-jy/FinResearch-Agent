# FinResearch-Agent

Local research lab for US equities, with a Chinese Streamlit UI and a FastAPI backend. All bundled statements and prices are synthetic. Announcements link to dated issuer releases. No trading, brokerage access or investment recommendations.

## Run

Use Linux x86_64 and Python 3.10. From the repository root run

```bash
bash scripts/install.sh
bash scripts/test.sh
bash scripts/start.sh
```

Open [Streamlit](http://127.0.0.1:8571) or [FastAPI](http://127.0.0.1:8765/docs). Keep your randomly generated workspace code private. Paste it back in the sidebar to access the same SQLite history later. API access requires a bearer token of 32–64 lowercase hex characters.

Try “分析苹果”, then “它的最大回撤呢？”. Filter with “筛选 PE 低于 25、ROE 高于 15% 的公司”. Check the trace for tool calls, inputs, evidence, retries and timing. The UI starts in deterministic mode. Enable Ollama planning from the sidebar. Copy .env.example to .env to set FIN_OLLAMA_URL and FIN_MODEL. The default model is qwen3.8:latest on loopback port 11500. Verify tool support in your own service. The API defaults to model planning and falls back to rules.

Use `FETCH_BGE=1 bash scripts/install.sh` for the optional verified BGE weights. Otherwise the retriever combines hashed vectors with BM25 via RRF. Online data needs a real SEC_USER_AGENT contact and a personal ALPHA_VANTAGE_KEY. Follow [EDGAR fair access](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data) and [Alpha Vantage terms](https://www.alphavantage.co/terms_of_service/). Provider failures are visible. Keep caches and keys private.

Run `docker compose up --build` for loopback-only containers. For a local build without package downloads inside Docker use `docker build -f Dockerfile.offline -t finresearch-agent:local .` after host installation, then `docker compose up --no-build`. Configure a model reachable inside the container or use the defaults for offline work.

Run `bash scripts/evaluate.sh` with a reachable qwen2.5:7b instance. The [results](artifacts/report.md) cover 46 fixed, deliberately narrow cases per group. A has no access to private synthetic values. B uses native calls and free generation. C adds constrained planning, retries and verified projections. The scores measure these complete configurations. They do not isolate a causal effect or establish financial accuracy in live markets.

[Architecture](docs/03-system-architecture.md) · [Chinese guide](README.md) · [Delivery notes](FINAL_REPORT.md)
