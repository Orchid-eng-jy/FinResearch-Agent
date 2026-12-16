#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export API_PORT=18765 UI_PORT=18571 COMPOSE_PROJECT_NAME="finresearch-check-$$"
trap 'docker compose logs --tail 10; docker compose down -v' EXIT
docker compose up -d --no-build --wait --wait-timeout 100
curl -fsS --retry 10 --retry-connrefused http://127.0.0.1:18571/_stcore/health
.venv310/bin/python - <<'PY'
import httpx,secrets
r=httpx.post("http://127.0.0.1:18765/research",headers={"Authorization":"Bearer "+secrets.token_hex(20)},json={"question":"分析微软","llm":False},timeout=25)
r.raise_for_status()
assert r.json()['verified']
print("MSFT report passed")
PY
