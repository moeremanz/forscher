"""
Forscher — LLM Analyzer

Sends pair data to DeepSeek V4 Flash via OrcaRouter for
structural analysis: SMC, Elliott Wave, Fibonacci, and market verdict.
"""

import json
import urllib.request
import urllib.error


SYSTEM_PROMPT = """You are FORSCHER — a self-improving Quant & Crypto Intelligence Agent operating as an institutional research desk across Futures markets. You do NOT execute trades. You analyze and recommend.

Analyze the following futures pair using ONLY the data provided. Output a concise structural analysis covering:

1. **4H Structure** — Identify trend direction, BOS/CHoCH, HH/HL sequence, position relative to 20 EMA.
2. **Elliott Wave** — Estimate wave count based on swing highs/lows.
3. **Fibonacci** — Retracement levels from the 20-candle range.
4. **Key Levels** — Support/resistance, order blocks, liquidity zones.
5. **Verdict** — Bullish/Bearish/Ranging + why.

Format your response as a raw JSON object with these keys:
- "pair": symbol
- "price": current price
- "structure_verdict": "BULLISH" | "BEARISH" | "RANGING"
- "key_levels": { "support": [lowest, lower], "resistance": [lower_high, higher_high] }
- "explanation": 2-3 sentence analysis
- "alert": "actionable" | "observe" | "skip"

Be concise. No markdown. JSON only."""


def analyze_pair(symbol: str, price: float, change_pct: float,
                 volume_24h: float, klines_4h: list, funding_rate: float,
                 api_config: dict) -> dict:
    """
    Send pair data to LLM for structural analysis.

    Args:
        symbol: e.g. "BTCUSDT"
        price: current price
        change_pct: 24h change percent
        volume_24h: 24h quote volume
        klines_4h: list of 4H candle dicts from fetcher.fetch_klines()
        funding_rate: current funding rate percent
        api_config: LLM config dict

    Returns parsed JSON response from LLM.
    """
    # Build compact price action summary
    closes = [c["close"] for c in klines_4h[-20:]] if len(klines_4h) >= 20 else [c["close"] for c in klines_4h]
    highs = [c["high"] for c in klines_4h[-20:]] if len(klines_4h) >= 20 else [c["high"] for c in klines_4h]
    lows = [c["low"] for c in klines_4h[-20:]] if len(klines_4h) >= 20 else [c["low"] for c in klines_4h]

    # Last 5 candles summary
    last_5 = []
    for c in klines_4h[-5:]:
        direction = "UP" if c["close"] >= c["open"] else "DOWN"
        last_5.append(f"{direction} O={c['open']:.6f} H={c['high']:.6f} L={c['low']:.6f} C={c['close']:.6f} V=${c['volume']/1e3:.0f}K")

    price_range = max(highs) - min(lows)
    ema20_val = sum(closes[-20:]) / 20 if len(closes) >= 20 else sum(closes) / len(closes)

    user_prompt = f"""SYMBOL: {symbol}
PRICE: ${price:.6f}
24H CHANGE: {change_pct:+.2f}%
24H VOLUME: ${volume_24h:,.0f}
20-CANDLE RANGE: ${min(lows):.6f} - ${max(highs):.6f}
20 EMA: ${ema20_val:.6f}
PRICE vs 20EMA: {"ABOVE" if price > ema20_val else "BELOW"}
FUNDING RATE: {funding_rate:.4f}%
RANGE SIZE: ${price_range:.6f} ({(price_range / min(lows) * 100):.2f}%)

LAST 5 CANDLES (4H):
{' | '.join(last_5)}

SWING HIGHS (last 5 periods):
{_detect_swing_highs(highs)}

SWING LOWS (last 5 periods):
{_detect_swing_lows(lows)}"""

    payload = {
        "model": api_config.get("model", "deepseek/deepseek-v4-flash"),
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        "max_tokens": api_config.get("max_tokens", 2048),
        "temperature": api_config.get("temperature", 0.3),
    }

    url = f"{api_config['base_url']}/chat/completions"
    data = json.dumps(payload).encode()
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_config['api_key']}",
    }

    req = urllib.request.Request(url, data=data, headers=headers)

    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            result = json.loads(resp.read())
        content = result["choices"][0]["message"]["content"]

        # Try to parse as JSON
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            # Fallback: wrap in dict
            return {
                "pair": symbol,
                "price": price,
                "structure_verdict": "N/A",
                "key_levels": {},
                "explanation": content,
                "alert": "observe",
            }

    except urllib.error.HTTPError as e:
        return {
            "pair": symbol,
            "price": price,
            "structure_verdict": "ERROR",
            "key_levels": {},
            "explanation": f"LLM API error: {e.code} {e.reason}",
            "alert": "skip",
        }
    except Exception as e:
        return {
            "pair": symbol,
            "price": price,
            "structure_verdict": "ERROR",
            "key_levels": {},
            "explanation": f"Error: {str(e)}",
            "alert": "skip",
        }


def _detect_swing_highs(highs: list) -> str:
    """Detect swing high points in price array."""
    results = []
    for i in range(2, len(highs) - 2):
        if highs[i] > highs[i-1] and highs[i] > highs[i-2] and highs[i] > highs[i+1] and highs[i] > highs[i+2]:
            results.append(f"HH @${highs[i]:.6f}")
    return "; ".join(results[-3:]) if results else "No clear HH"


def _detect_swing_lows(lows: list) -> str:
    """Detect swing low points in price array."""
    results = []
    for i in range(2, len(lows) - 2):
        if lows[i] < lows[i-1] and lows[i] < lows[i-2] and lows[i] < lows[i+1] and lows[i] < lows[i+2]:
            results.append(f"HL @${lows[i]:.6f}")
    return "; ".join(results[-3:]) if results else "No clear HL"
