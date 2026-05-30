"""
Forscher — Quant & Crypto Intelligence Agent
Main loop: fetch → screen → analyze → format → notify → evaluate
"""

import json
import os
import sys
import time
from datetime import datetime

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

from fetcher import get_top_volume_pairs, fetch_klines, fetch_funding_rate
from screener import get_top_candidates
from analyzer import analyze_pair
from formatter import format_analysis, format_cycle_header, format_summary
from notifier import send_split_message
from evaluator import load_state, save_state, record_cycle, get_summary


def load_config() -> dict:
    """Load configuration from config.json."""
    config_path = os.path.join(os.path.dirname(__file__), "config.json")
    with open(config_path) as f:
        return json.load(f)


def get_klines_summary(symbol: str) -> dict:
    """Build a candle summary for a symbol."""
    try:
        klines = fetch_klines(symbol, "4h", 20)
        if not klines:
            return {"last_5_candles": "No data", "ema20": 0, "swing_verdict": "N/A"}

        closes = [c["close"] for c in klines]
        highs = [c["high"] for c in klines]
        lows = [c["low"] for c in klines]

        ema20_val = sum(closes[-20:]) / 20 if len(closes) >= 20 else sum(closes) / len(closes)

        # Last 5 candle summary string (compact)
        last_5_parts = []
        for c in klines[-5:]:
            direction = "🟢" if c["close"] >= c["open"] else "🔴"
            vol_str = f"${c['volume']/1e3:.0f}K" if c['volume'] < 1e6 else f"${c['volume']/1e6:.1f}M"
            last_5_parts.append(f"[{direction} {c['close']:.6f} v:{vol_str}]")
        last_5_str = "  ".join(last_5_parts)

        # Swing detection
        hh_count = 0
        hl_count = 0
        for i in range(2, len(highs) - 2):
            if highs[i] > highs[i-1] and highs[i] > highs[i-2] and highs[i] > highs[i+1] and highs[i] > highs[i+2]:
                hh_count += 1
            if lows[i] < lows[i-1] and lows[i] < lows[i-2] and lows[i] < lows[i+1] and lows[i] < lows[i+2]:
                hl_count += 1

        swing_verdict = f"HH={hh_count} HL={hl_count}"

        return {
            "last_5_candles": last_5_str,
            "ema20": ema20_val,
            "swing_verdict": swing_verdict,
        }

    except Exception as e:
        return {"last_5_candles": f"Error: {e}", "ema20": 0, "swing_verdict": "N/A"}


def main():
    """Main screening loop."""
    config = load_config()
    schedule = config.get("schedule", {})
    interval = schedule.get("interval_minutes", 60) * 60
    max_pairs = schedule.get("max_pairs_per_cycle", 3)
    screening_cfg = config.get("screening", {})
    llm_cfg = config.get("llm", {})
    tg_cfg = config.get("telegram", {})
    paths_cfg = config.get("paths", {})

    # Resolve paths
    base_dir = os.path.dirname(os.path.abspath(__file__))
    state_path = os.path.join(base_dir, paths_cfg.get("state_file", "state.json"))
    log_dir = os.path.join(base_dir, paths_cfg.get("log_dir", "logs"))
    os.makedirs(log_dir, exist_ok=True)

    # Validate LLM config
    if not llm_cfg.get("api_key"):
        print("[FATAL] LLM API key not configured. Set api_key in config.json or use FORSCHER_LLM_API_KEY env.")
        api_key = os.environ.get("FORSCHER_LLM_API_KEY")
        if api_key:
            llm_cfg["api_key"] = api_key
        else:
            sys.exit(1)

    # Validate Telegram config
    bot_token = tg_cfg.get("bot_token") or os.environ.get("FORSCHER_TELEGRAM_BOT_TOKEN")
    chat_id = tg_cfg.get("chat_id") or os.environ.get("FORSCHER_TELEGRAM_CHAT_ID")

    state = load_state(state_path)
    cycle_count = 0

    print(f"[FORSCHER] Starting daemon — interval: {schedule.get('interval_minutes')}m")
    print(f"[FORSCHER] LLM: {llm_cfg.get('model')} via {llm_cfg.get('provider')}")
    print(f"[FORSCHER] Telegram: {'Connected' if bot_token else 'Not configured'}")
    print(f"[FORSCHER] Screening: vol≥${screening_cfg.get('min_volume', 20000):,}")
    print()

    while True:
        cycle_start = time.time()
        cycle_count += 1
        now = datetime.utcnow()
        timestamp = now.strftime("%d %b %Y %H:%M UTC")
        log_file = os.path.join(log_dir, f"cycle_{now.strftime('%Y%m%d_%H%M%S')}.log")

        print(f"\n{'='*60}")
        print(f"[CYCLE {cycle_count}] {timestamp}")
        print(f"{'='*60}")

        cycle_log = []

        try:
            # STEP 1: Fetch
            print("[1/5] Fetching top pairs...")
            min_vol = screening_cfg.get("min_volume", 20000)
            all_pairs = get_top_volume_pairs(min_volume=min_vol, max_results=50)
            print(f"  → {len(all_pairs)} pairs with vol ≥ ${min_vol:,}")

            # STEP 2: Screen
            print("[2/5] Applying screening filters...")
            candidates = get_top_candidates(all_pairs, screening_cfg, max_results=max_pairs)
            print(f"  → {len(candidates)} candidates passed")

            # STEP 3: Analyze
            print(f"[3/5] LLM analyzing {len(candidates)} candidates...")
            analyses = []
            for i, pair in enumerate(candidates):
                symbol = pair["symbol"]
                print(f"  [{i+1}/{len(candidates)}] {symbol}...")

                # Fetch klines + funding
                try:
                    klines = fetch_klines(symbol, "4h", 50)
                except Exception:
                    klines = []

                try:
                    funding = fetch_funding_rate(symbol)
                    funding_rate = funding.get("funding_rate", 0)
                except Exception:
                    funding_rate = 0

                kline_summary = get_klines_summary(symbol)

                # LLM analysis
                result = analyze_pair(
                    symbol=symbol,
                    price=pair["lastPrice"],
                    change_pct=pair["priceChangePercent"],
                    volume_24h=pair["quoteVolume"],
                    klines_4h=klines,
                    funding_rate=funding_rate,
                    api_config=llm_cfg,
                )
                analyses.append(result)

                # Brief delay between LLM calls
                if i < len(candidates) - 1:
                    time.sleep(2)

            # STEP 4: Format + Notify
            print("[4/5] Formatting and sending...")

            # Cycle header
            header = format_cycle_header(
                timestamp=timestamp,
                pairs_analyzed=len(analyses),
                total_screened=len(all_pairs),
            )

            if bot_token and chat_id:
                send_split_message(bot_token, chat_id, header)
                time.sleep(1)

            # Individual analysis per pair
            for result in analyses:
                pair_symbol = result.get("pair", "")
                ticker = next((t for t in candidates if t["symbol"] == pair_symbol), None)
                if not ticker:
                    continue

                try:
                    funding = fetch_funding_rate(pair_symbol)
                    funding_rate = funding.get("funding_rate", 0)
                except Exception:
                    funding_rate = 0

                kline_summary = get_klines_summary(pair_symbol)

                msg = format_analysis(
                    llm_result=result,
                    ticker=ticker,
                    funding_rate=funding_rate,
                    kline_summary=kline_summary,
                )

                cycle_log.append(f"=== {pair_symbol} === {result.get('alert', 'N/A')}")

                if bot_token and chat_id:
                    send_split_message(bot_token, chat_id, msg)
                    time.sleep(1)

            # Summary
            actionable = len([a for a in analyses if a.get("alert") == "actionable"])
            observe = len([a for a in analyses if a.get("alert") == "observe"])
            skipped = len([a for a in analyses if a.get("alert") == "skip"])

            summary = format_summary(analyses)
            if bot_token and chat_id:
                send_split_message(bot_token, chat_id, summary)

            # STEP 5: Evaluate
            print("[5/5] Recording cycle...")
            state = record_cycle(
                state,
                screened=len(all_pairs),
                analyzed=len(analyses),
                actionable=actionable,
                observe=observe,
                skipped=skipped,
            )
            save_state(state_path, state)

            # Write cycle log
            cycle_log.insert(0, f"CYCLE {cycle_count} | {timestamp} | Pairs: {len(all_pairs)} | Candidates: {len(analyses)}")
            with open(log_file, "w") as f:
                f.write("\n".join(cycle_log))

            print(f"  ✓ Cycle complete — {actionable} actionable, {observe} observe, {skipped} skipped")

        except Exception as e:
            error_msg = f"[ERROR] Cycle failed: {str(e)}"
            print(error_msg)

            if bot_token and chat_id:
                send_split_message(bot_token, chat_id,
                                   f"```\n⚠️ FORSCHER CYCLE FAILED\n{timestamp}\n{str(e)}\n```")

            # Save state despite error
            save_state(state_path, state)

        # Sleep until next cycle
        elapsed = time.time() - cycle_start
        sleep_time = max(60, interval - elapsed)
        print(f"[SLEEP] {sleep_time/60:.0f}m until next cycle")

        # Save state before sleeping
        save_state(state_path, state)

        time.sleep(sleep_time)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[FORSCHER] Shutting down.")
        sys.exit(0)
