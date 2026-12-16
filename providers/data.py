import json
import math
import os
import threading
import time
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Protocol

import httpx
import numpy as np
import pandas as pd
from pydantic import BaseModel, ConfigDict

ROOT = Path(__file__).resolve().parents[1]
POOL = json.loads((ROOT / "data/pool.json").read_text())
ASOF = "2025-03-31"
CACHE = ROOT / ".local/cache"


class Record(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    symbol: str
    currency: str = "USD"
    period: str
    asof: str
    kind: str
    source: str
    values: dict
    warning: str = ""


class FinancialDataProvider(Protocol):
    def read(self, symbol: str, field: str) -> Record: ...


def demo_prices(s: str) -> dict:
    dates = pd.bdate_range(end=ASOF, periods=64)
    rng = np.random.default_rng(42 + list(POOL).index(s))
    curve = np.exp(np.cumsum(rng.normal(0.001, 0.015, len(dates))))
    return dict(
        dates=dates.strftime("%Y-%m-%d").tolist(),
        close=(curve / curve[-1] * POOL[s]["close"]).round(2).tolist(),
    )


class Fixture:
    def read(self, symbol: str, field: str) -> Record:
        row = POOL[symbol]
        keys = {
            "profile": "cn name sector risk",
            "financial": "revenue prior profit cash equity opening shares",
            "news": "event impact unknown risk",
        }
        v = demo_prices(symbol) if field == "price" else {k: row[k] for k in keys[field].split()}
        news = field == "news"
        return Record(
            symbol=symbol,
            period=v["dates"][0] + " ~ " + ASOF if field == "price" else row["end"],
            asof=row["date"] if news else ASOF,
            kind="历史公告" if news else "模拟",
            source=row["url"] if news else "fixture://2025-03-31/" + symbol + "/" + field,
            values=v,
        )


_lock = threading.Lock()


def fetch(key: str, url: str, **kwargs) -> tuple[dict, str, bool]:
    CACHE.mkdir(exist_ok=True, parents=True)
    path = CACHE / (key + ".json")
    with _lock:
        if path.exists() and time.time() - path.stat().st_mtime < 86400:
            item = json.loads(path.read_text())
            return item["body"], item["date"], True
        time.sleep(1.1)
        r = httpx.get(url, timeout=6, **kwargs)
        r.raise_for_status()
        body = r.json()
        if not {"facts", "Time Series (Daily)", "filings"}.intersection(body):
            raise ValueError("invalid provider response")
        stamp = datetime.now(timezone.utc).isoformat()
        path.write_text(json.dumps(dict(body=body, date=stamp)))
        return body, stamp, False


class Daily:
    def read(self, symbol: str, field: str) -> Record:
        if field != "price" or symbol not in (*POOL, "IBM"):
            raise ValueError("unsupported")
        token = os.getenv("ALPHA_VANTAGE_KEY") or ("demo" if symbol == "IBM" else None)
        if not token:
            raise RuntimeError("ALPHA_VANTAGE_KEY missing")
        url = "https://www.alphavantage.co/query"
        body, stamp, hit = fetch(
            "daily_" + symbol,
            url,
            params=dict(function="TIME_SERIES_DAILY", symbol=symbol, apikey=token),
        )
        if body["Meta Data"]["2. Symbol"] != symbol:
            raise ValueError("symbol")
        series = body["Time Series (Daily)"]
        dates = sorted(series)
        close = [float(series[d]["4. close"]) for d in dates]
        if (
            len(close) < 2
            or not all(date.fromisoformat(d) <= date.today() for d in dates)
            or not all(x > 0 and math.isfinite(x) for x in close)
        ):
            raise ValueError("bad series")
        return Record(
            symbol=symbol,
            period=dates[0] + " ~ " + dates[-1],
            asof=stamp,
            kind="历史缓存" if hit else "历史日线",
            source=url + "?function=TIME_SERIES_DAILY&symbol=" + symbol,
            values=dict(dates=dates, close=close),
        )


class Edgar:
    def read(self, symbol: str, field: str) -> Record:
        ua = os.getenv("SEC_USER_AGENT", "")
        if "@" not in ua:
            raise RuntimeError("SEC_USER_AGENT missing")
        cik = POOL[symbol]["cik"]
        if field not in ("financial", "news"):
            raise ValueError("unsupported")
        api = "api/xbrl/companyfacts" if field == "financial" else "submissions"
        url = f"https://data.sec.gov/{api}/CIK{cik}.json"
        body, stamp, hit = fetch("sec_" + field + symbol, url, headers={"User-Agent": ua})
        if int(body["cik"]) != int(cik):
            raise ValueError("CIK mismatch")
        if field == "financial":
            end, v = self.annual(body["facts"]["us-gaap"])
        else:
            recent = body["filings"]["recent"]
            i = next(i for i, x in enumerate(recent["form"]) if x in ("8-K", "10-K", "10-Q"))
            end = recent["filingDate"][i]
            v = dict(
                event=f"{symbol} 提交 {recent['form'][i]}，编号 {recent['accessionNumber'][i]}",
                impact="仅获取提交元数据，无法推断影响。",
                unknown="文件内容与经营影响",
                risk=POOL[symbol]["risk"],
            )
        return Record(
            symbol=symbol,
            source=url,
            period=end,
            asof=stamp,
            kind="历史缓存" if hit else "公开披露",
            values=v,
        )

    @staticmethod
    def annual(facts: dict) -> tuple[str, dict]:
        def rows(tags, instant=False, unit="USD"):
            result = {}
            for tag in tags.split():
                for r in facts.get(tag, {}).get("units", {}).get(unit, []):
                    if r["form"] != "10-K" or r.get("fp") != "FY":
                        continue
                    if instant and "start" in r:
                        continue
                    if not instant and not (
                        330
                        <= (date.fromisoformat(r["end"]) - date.fromisoformat(r["start"])).days
                        <= 380
                    ):
                        continue
                    if not math.isfinite(r["val"]):
                        continue
                    if r["end"] not in result or result[r["end"]]["filed"] < r["filed"]:
                        result[r["end"]] = r
            return result

        revenue = rows("RevenueFromContractWithCustomerExcludingAssessedTax Revenues SalesRevenueNet")
        end = max(revenue)
        prev = next(
            (
                d
                for d in sorted(revenue, reverse=True)
                if 330 <= (date.fromisoformat(end) - date.fromisoformat(d)).days <= 380
            ),
            None,
        )
        eq = rows("StockholdersEquity", True)

        def val(series, d=end):
            return series[d]["val"] / 1e6 if d in series else None

        return end, dict(
            revenue=val(revenue),
            prior=val(revenue, prev),
            profit=val(rows("NetIncomeLoss")),
            cash=val(rows("NetCashProvidedByUsedInOperatingActivities")),
            equity=val(eq),
            opening=val(eq, prev),
            shares=val(rows("CommonStockSharesOutstanding", True, "shares")),
        )


class Router:
    def __init__(self, online: bool = False):
        self.online = online
        self.cache = {}

    def read(self, symbol: str, field: str) -> Record:
        if (symbol, field) in self.cache:
            return self.cache[symbol, field]
        if self.online and field != "profile":
            try:
                r = (Daily() if field == "price" else Edgar()).read(symbol, field)
            except Exception as e:
                r = Fixture().read(symbol, field)
                r.warning = f"{field} 在线请求不可用 ({type(e).__name__})，降级至离线演示"
        else:
            r = Fixture().read(symbol, field)
        self.cache[symbol, field] = r
        return r
