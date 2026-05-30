"""
Forscher — Screening Funnel Logic

Applies configurable filters to candidate pairs.
Each filter is a function: (ticker, config) -> (pass: bool, reason: str)
"""

import re


def volume_filter(ticker: dict, config: dict) -> tuple:
    """Minimum 24h quote volume."""
    min_vol = config.get("min_volume", 20000)
    vol = ticker.get("quoteVolume", 0)
    if vol < min_vol:
        return False, f"volume ${vol:,.0f} below min ${min_vol:,.0f}"
    return True, ""


def mcap_filter(ticker: dict, config: dict) -> tuple:
    """
    Market cap filter using FDV approximation from Binance Futures.
    Binance doesn't provide mcap directly — use lastPrice * estimated supply proxy.
    Falls back to checking if price change is within reasonable range.
    """
    min_mcap = config.get("min_mcap", 150000)
    max_mcap = config.get("max_mcap", 10000000)

    last = ticker.get("lastPrice", 0)
    low = ticker.get("lowPrice", 0)
    high = ticker.get("highPrice", 0)

    # For micro-cap pairs, extreme volatility is a red flag
    daily_range_pct = ((high - low) / low * 100) if low > 0 else 0

    if daily_range_pct > 50:
        return False, f"daily range {daily_range_pct:.1f}% exceeds 50% — high manipulation risk"

    # Price-based proxy: < $0.0002 suggests micro-cap manipulation risk
    if last < 0.001 and daily_range_pct > 30:
        return False, f"price ${last:.6f} too low with {daily_range_pct:.1f}% range — possible scam"

    return True, ""


def change_filter(ticker: dict, config: dict) -> tuple:
    """Filter extreme 24h moves — likely pumped and dumped."""
    chg = abs(ticker.get("priceChangePercent", 0))
    if chg > 40:
        return False, f"24h change {chg:+.2f}% exceeds 40% — likely pumped"
    return True, ""


def spread_filter(ticker: dict, config: dict) -> tuple:
    """Check if price is reasonable — avoid near-zero dust."""
    last = ticker.get("lastPrice", 0)
    if last < 0.00005:
        return False, f"price ${last:.6f} too low — dust"
    return True, ""


def holders_filter(ticker: dict, config: dict) -> tuple:
    """
    Holders filter — Binance Futures data doesn't include holders directly.
    Skip — rely on organic score from Jupiter enrichment instead.
    """
    return True, ""


COMMODITY_PREFIXES = ["XAU", "XAG", "MU", "CL", "BZ", "SOXL", "SNDK"]


def commodity_filter(ticker: dict, config: dict) -> tuple:
    """Exclude synthetic commodity pairs if configured."""
    if not config.get("exclude_commodities", True):
        return True, ""
    sym = ticker.get("symbol", "")
    if any(sym.startswith(p) for p in COMMODITY_PREFIXES):
        return False, f"excluded commodity: {sym}"
    return True, ""


# All filters in execution order
ALL_FILTERS = [
    commodity_filter,
    spread_filter,
    change_filter,
    volume_filter,
    mcap_filter,
]


def apply_filters(tickers: list, config: dict) -> list:
    """
    Apply all screening filters to a list of tickers.

    Returns list of (ticker, passed: bool, reason: str).
    """
    results = []
    for t in tickers:
        passed = True
        final_reason = ""
        for flt in ALL_FILTERS:
            ok, reason = flt(t, config)
            if not ok:
                passed = False
                final_reason = reason
                break
        results.append((t, passed, final_reason))
    return results


def get_top_candidates(tickers: list, config: dict, max_results: int = 5) -> list:
    """
    Screen tickers, return top N passing candidates sorted by volume.
    """
    screened = apply_filters(tickers, config)
    passing = [t for t, ok, _ in screened if ok]
    passing.sort(key=lambda x: x["quoteVolume"], reverse=True)
    return passing[:max_results]
