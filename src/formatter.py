"""
Forscher — Bloomberg Terminal Formatter

Formats analysis results into Bloomberg-terminal-style output
for Telegram delivery.
"""


def format_analysis(llm_result: dict, ticker: dict,
                    funding_rate: float, kline_summary: dict) -> str:
    """
    Format a single pair analysis into Bloomberg terminal style.

    Args:
        llm_result: parsed response from analyzer.analyze_pair()
        ticker: ticker dict from Binance API
        funding_rate: current funding rate percent
        kline_summary: dict with 4h candlestick summary

    Returns formatted string for Telegram.
    """
    symbol = ticker["symbol"].replace("USDT", "/USDT.P")
    price = ticker["lastPrice"]
    chg = ticker["priceChangePercent"]
    vol = ticker["quoteVolume"]
    high = ticker["highPrice"]
    low = ticker["lowPrice"]

    # Format price based on value
    price_str = _format_price(price)
    chg_sign = "+" if chg >= 0 else ""
    vol_str = f"${vol/1e6:.2f}M" if vol >= 1e6 else f"${vol/1e3:.1f}K"
    high_str = _format_price(high)
    low_str = _format_price(low)

    verdict = llm_result.get("structure_verdict", "N/A")
    verdict_icon = "🟢" if verdict == "BULLISH" else ("🔴" if verdict == "BEARISH" else "🟡")

    explanation = llm_result.get("explanation", "")
    key_levels = llm_result.get("key_levels", {})

    # Candle summary
    last_5 = kline_summary.get("last_5_candles", "")
    ema20 = kline_summary.get("ema20", 0)
    ema_dist = ((price - ema20) / ema20 * 100) if ema20 else 0

    # Swing structure
    swing_verdict = kline_summary.get("swing_verdict", "")

    lines = []
    lines.append("```")
    lines.append("┌─────────────────────────────────────────────────────────────────────────────┐")
    lines.append(f"│ {symbol:<15s} FUTURES  BINANCE  LAST: {price_str:>10s}  CHG: {chg_sign}{chg:.2f}%{'':6s}│")
    lines.append(f"│ 24H HIGH: {high_str:>10s}  LOW: {low_str:>10s}  VOL: {vol_str:>10s}              │")
    lines.append("└─────────────────────────────────────────────────────────────────────────────┘")
    lines.append("")
    lines.append(f"▌STRUCTURAL METRICS (4H)")
    lines.append(f"  VERDICT:  {verdict_icon} {verdict}")
    lines.append(f"  EMA20:    ${_format_price(ema20):>8s}    DIST: {ema_dist:+.1f}%")
    lines.append(f"  SWINGS:   {swing_verdict}")
    lines.append(f"  FUNDING:  {funding_rate:+.4f}%    {'NEUTRAL' if abs(funding_rate) < 0.02 else ('LONG-BIASED' if funding_rate > 0 else 'SHORT-BIASED')}")
    lines.append("")
    lines.append(f"▌RECENT CANDLE PROFILE (4H)")
    lines.append(f"  {last_5}")
    lines.append("")

    # Key levels
    support = key_levels.get("support", [])
    resistance = key_levels.get("resistance", [])
    if support or resistance:
        lines.append("▌KEY LEVELS")
        if support:
            lines.append(f"  SUPPORT:   ${_format_price(support[0])}" if len(support) == 1 else
                         f"  SUPPORT:   ${_format_price(support[0])} / ${_format_price(support[1])}")
        if resistance:
            lines.append(f"  RESISTANCE: ${_format_price(resistance[0])}" if len(resistance) == 1 else
                         f"  RESISTANCE: ${_format_price(resistance[0])} / ${_format_price(resistance[1])}")
        lines.append("")

    lines.append(f"▌ANALYST NOTE")
    lines.append(f"  {explanation}")
    lines.append("")

    alert = llm_result.get("alert", "observe")
    alert_icon = "🔥" if alert == "actionable" else ("👀" if alert == "observe" else "⏭️")
    lines.append(f"▌SIGNAL  {alert_icon} {alert.upper()}")
    lines.append("```")
    lines.append("")

    return "\n".join(lines)


def _format_price(price: float) -> str:
    """Format price with appropriate precision."""
    if price >= 1000:
        return f"{price:.2f}"
    elif price >= 1:
        return f"{price:.4f}"
    elif price >= 0.01:
        return f"{price:.6f}"
    else:
        return f"{price:.8f}"


def format_cycle_header(timestamp: str, pairs_analyzed: int,
                        total_screened: int, notes: str = "") -> str:
    """Format the cycle header message."""
    lines = []
    lines.append("```")
    lines.append("┌─────────────────────────────────────────────────────────────────────────────┐")
    lines.append(f"│ FORSCHER SCREENING CYCLE    {timestamp}              │")
    lines.append(f"│ SCREENED: {total_screened} pairs  ANALYZED: {pairs_analyzed} candidates                      │")
    lines.append("└─────────────────────────────────────────────────────────────────────────────┘")
    lines.append("```")
    if notes:
        lines.append(notes)
    return "\n".join(lines)


def format_summary(analyses: list) -> str:
    """Format end-of-cycle summary."""
    actionable = [a for a in analyses if a.get("alert") == "actionable"]
    observe = [a for a in analyses if a.get("alert") == "observe"]
    skipped = [a for a in analyses if a.get("alert") == "skip"]

    lines = []
    lines.append("```")
    lines.append("▌CYCLE SUMMARY")
    lines.append(f"  ACTIONABLE: {len(actionable)}")
    lines.append(f"  OBSERVE:    {len(observe)}")
    lines.append(f"  SKIPPED:    {len(skipped)}")
    if actionable:
        lines.append("")
        lines.append("  🔥 ACTIONABLE:")
        for a in actionable:
            lines.append(f"    {a.get('pair', '?')} — {a.get('explanation', '')[:80]}")
    lines.append("```")
    return "\n".join(lines)
