"""
Forscher — Binance Futures Data Fetcher

Fetches real-time market data from Binance Futures API.
No API key required for public endpoints.
"""

import json
import time
import urllib.request
import urllib.error


FAPI_BASE = "https://fapi.binance.com"


def fetch_all_tickers() -> list:
    """
    Fetch 24hr ticker data for all USDT perpetual pairs.

    Returns list of dicts with symbol, lastPrice, priceChangePercent,
    quoteVolume, highPrice, lowPrice.
    """
    url = f"{FAPI_BASE}/fapi/v1/ticker/24hr"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})

    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read())

    # Filter USDT pairs only
    usdt = [t for t in data if t["symbol"].endswith("USDT")]

    # Parse numeric fields
    for t in usdt:
        t["lastPrice"] = float(t["lastPrice"])
        t["priceChangePercent"] = float(t["priceChangePercent"])
        t["quoteVolume"] = float(t["quoteVolume"])
        t["highPrice"] = float(t["highPrice"])
        t["lowPrice"] = float(t["lowPrice"])

    return usdt


def fetch_klines(symbol: str, interval: str = "4h", limit: int = 50) -> list:
    """
    Fetch kline/candlestick data for a symbol.

    Args:
        symbol: e.g. "BTCUSDT"
        interval: "4h", "1h", "15m"
        limit: number of candles

    Returns list of dicts with o, h, l, c, v, time.
    """
    url = f"{FAPI_BASE}/fapi/v1/klines?symbol={symbol}&interval={interval}&limit={limit}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})

    with urllib.request.urlopen(req, timeout=15) as resp:
        raw = json.loads(resp.read())

    candles = []
    for c in raw:
        candles.append({
            "time": c[0],
            "open": float(c[1]),
            "high": float(c[2]),
            "low": float(c[3]),
            "close": float(c[4]),
            "volume": float(c[7]),
        })
    return candles


def fetch_funding_rate(symbol: str) -> dict:
    """
    Fetch current funding rate and open interest for a symbol.
    """
    url = f"{FAPI_BASE}/fapi/v1/premiumIndex?symbol={symbol}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})

    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read())

    return {
        "funding_rate": float(data["lastFundingRate"]) * 100,
        "mark_price": float(data["markPrice"]),
        "open_interest": float(data.get("openInterest", 0)),
    }


# Commodity symbols to exclude from screening
COMMODITY_PREFIXES = ["XAU", "XAG", "MU", "CL", "BZ", "SOXL", "SNDK"]


def is_commodity(symbol: str) -> bool:
    """Check if a symbol is a synthetic commodity, not crypto."""
    return any(symbol.startswith(p) for p in COMMODITY_PREFIXES)


def get_top_volume_pairs(min_volume: float = 20000, max_results: int = 50) -> list:
    """
    Fetch all tickers, filter, sort by volume, return top N.

    Args:
        min_volume: minimum 24h quote volume in USD
        max_results: maximum number of pairs to return

    Returns sorted list of tickers (highest volume first).
    """
    tickers = fetch_all_tickers()

    # Filter: USDT pairs, non-commodity, minimum volume
    filtered = [
        t for t in tickers
        if not is_commodity(t["symbol"])
        and t["quoteVolume"] >= min_volume
    ]

    # Sort by volume descending
    filtered.sort(key=lambda x: x["quoteVolume"], reverse=True)

    return filtered[:max_results]
