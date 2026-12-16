import math

import pytest

from providers import data
from providers.data import Daily, Edgar, Fixture, Router
from providers.metrics import fundamentals, performance, ratio
from tools.registry import build, filters


@pytest.mark.parametrize(
    "a,b", [(0, 0), (None, 2), (3, None), (2, float("nan")), (float("inf"), 1), (1, -2)]
)
def test_ratio(a, b):
    assert ratio(a, b) is None


@pytest.mark.parametrize("p", [[], [2], [2, None], [2, -1], [2, float("nan")], [1, 0]])
def test_bad_window(p):
    assert all(v is None for v in performance(p).values())


def test_window():
    v = performance([100, 120, 90, 99])
    assert v["total"] == pytest.approx(-0.01)
    assert v["drawdown"] == pytest.approx(-0.25)
    assert v["vol"] == pytest.approx(
        math.sqrt(252 * ((0.2 - 1 / 60) ** 2 + (-0.25 - 1 / 60) ** 2 + (0.1 - 1 / 60) ** 2) / 2)
    )
    assert performance([100, 110])["vol"] is None


def test_fundamentals():
    f = dict(revenue=30, prior=20, equity=120, opening=80, shares=20, profit=10)
    assert fundamentals(f, 5) == dict(pe=10, pb=100 / 120, roe=0.1, growth=0.5)
    f.update(profit=-20, opening=0, prior=0)
    assert fundamentals(f, 5) == dict(pe=None, pb=100 / 120, roe=None, growth=None)


def test_annual():
    def row(end, val, start=None):
        d = dict(form="10-K", fp="FY", filed="2025-02-12", end=end, val=val)
        if start:
            d["start"] = start
        return d

    annual = row("2024-12-31", 3000000, "2024-01-01")
    prior = row("2023-12-31", 2000000, "2023-01-01")
    quarter = row("2024-12-31", 1500000, "2024-10-01")
    period, r = Edgar.annual(
        dict(
            Revenues={"units": {"USD": [prior, quarter, annual]}},
            StockholdersEquity={"units": {"USD": [row("2024-12-31", 1000000)]}},
        )
    )
    assert period == "2024-12-31"
    assert (r["revenue"], r["prior"], r["equity"], r["profit"]) == (3, 2, 1, None)


@pytest.mark.parametrize("s", ["AAPL", "AMZN", "MSFT"])
def test_downgrade(s, monkeypatch):
    for k in ("SEC_USER_AGENT", "ALPHA_VANTAGE_KEY"):
        monkeypatch.delenv(k, raising=False)
    r = Router(True)
    assert r.read(s, "price").warning
    assert r.read(s, "financial").kind == "模拟"
    assert r.read(s, "news").kind == "历史公告"
    assert Fixture().read(s, "price").values["dates"] == r.read(s, "price").values["dates"]


def test_daily(monkeypatch):
    monkeypatch.setattr(
        data,
        "fetch",
        lambda *a, **kw: (
            {
                "Meta Data": {"2. Symbol": "IBM"},
                "Time Series (Daily)": {
                    "2024-01-02": {"4. close": "2"},
                    "2024-01-01": {"4. close": "1"},
                },
            },
            "2025-01-01",
            True,
        ),
    )
    r = Daily().read("IBM", "price")
    assert r.values["close"] == [1, 2] and r.kind == "历史缓存"
    assert "apikey" not in r.source


def test_mixed(monkeypatch):
    monkeypatch.setattr(
        Edgar, "read", lambda self, s, f: Fixture().read(s, f).model_copy(update={"kind": "公开披露"})
    )
    monkeypatch.delenv("ALPHA_VANTAGE_KEY", raising=False)
    r = build(Router(True))
    assert r["get_financial_ratios"].tool.invoke({"symbol": "MSFT"})["data"]["pe"] is None
    out = r["screen_stocks"].tool.invoke(filters("PE不高于22"))
    assert out["data"]["matches"] == ["AAPL"] and out["warnings"]


@pytest.mark.parametrize(
    "q",
    [
        "PE低于25或ROE高于15%",
        "市盈率低于25市净率较小",
        "PB<15%",
        "ROE低于25",
        "PE低于25，营收超过500",
        "PE=25",
    ],
)
def test_invalid_filter(q):
    with pytest.raises(ValueError):
        filters(q)


@pytest.mark.parametrize(
    "q,hit",
    [
        ("PE低于22", []),
        ("PB<=8", ["MSFT", "AMZN"]),
        ("市盈率低于 25、ROE 高于 15%", ["AAPL"]),
        ("ROE大于等于0.2", ["AAPL", "MSFT"]),
    ],
)
def test_filter(q, hit):
    out = build(Router())["screen_stocks"].tool.invoke(filters(q))["data"]
    assert out["matches"] == hit
    assert out["rows"][2]["missing"] == ["pe", "roe"]
