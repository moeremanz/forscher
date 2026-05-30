# Forscher

**Self-improving Quant & Crypto Intelligence Agent** — institutional research desk for Futures markets.

Forscher screens Binance Futures pairs, applies multi-layer quantitative filters, runs structural analysis (SMC, Elliott Wave, Fibonacci) via LLM, and delivers Bloomberg-terminal-style reports to Telegram. Analysis only — no trade execution.

## Architecture

```
fetch → screen → analyze (LLM) → format → notify (Telegram) → evaluate
  │         │          │            │            │               │
  │         │          │            │            │               └─ Track stats
  │         │          │            │            └─ Bot API
  │         │          │            └─ Bloomberg template
  │         │          └─ DeepSeek V4 Flash via OrcaRouter
  │         └─ 6-layer filter: volume, mcap, change, spread
  └─ Binance Futures API (public, no key required)
```

## Features

- **Automated screening** every 60 minutes
- **Configurable filters** — volume, market cap, price range, commodity exclusion
- **LLM-powered analysis** — structural (SMC, Elliott Wave, Fibonacci) via DeepSeek V4 Flash
- **Bloomberg-terminal format** — clean, structured output
- **Telegram delivery** — real-time notifications
- **Zero trade execution** — analysis and recommendations only
- **Self-evaluation** — tracks cycle performance over time

## Requirements

- Python 3.9+
- Binance Futures account (for reference — no API key needed for data)
- OrcaRouter or OpenAI-compatible API key
- Telegram Bot token (optional, for notifications)

## Installation

```bash
git clone https://github.com/moeremanz/forscher.git
cd forscher
pip install -r requirements.txt
```

## Configuration

Copy and edit `config.json`:

```json
{
  "llm": {
    "api_key": "your-orcarouter-key",
    "model": "deepseek/deepseek-v4-flash"
  },
  "telegram": {
    "bot_token": "your-bot-token",
    "chat_id": "your-chat-id"
  }
}
```

Or use environment variables:

```bash
export FORSCHER_LLM_API_KEY="sk-orc-..."
export FORSCHER_TELEGRAM_BOT_TOKEN="..."
export FORSCHER_TELEGRAM_CHAT_ID="..."
```

### Screening Parameters

| Parameter | Default | Description |
|-----------|---------|-------------|
| `min_volume` | 20000 | Minimum 24h volume (USD) |
| `min_mcap` | 150000 | Minimum market cap proxy |
| `exclude_commodities` | true | Filter XAU, XAG, CL, etc. |

## Usage

```bash
python run.py
```

Runs indefinitely. Cycles every 60 minutes by default. Each cycle:

1. Fetches top 50 USDT perpetual pairs from Binance Futures
2. Applies screening filters
3. Selects top 3-5 candidates
4. Runs LLM structural analysis on each
5. Formats as Bloomberg terminal report
6. Sends to Telegram
7. Logs cycle stats

### Background (Linux/Mac)

```bash
nohup python run.py > forscher.log 2>&1 &
```

### With systemd

See `contrib/forscher.service` for systemd integration.

## Output Format

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ BTC/USDT.P       FUTURES  BINANCE  LAST: $73,976.50  CHG: +0.63%          │
│ 24H HIGH: $74,078.60  LOW: $73,057.80  VOL: $5.17B                       │
└─────────────────────────────────────────────────────────────────────────────┘

▌STRUCTURAL METRICS (4H)
  VERDICT:  🟢 BULLISH
  EMA20:    $73,450.20    DIST: +0.7%
  SWINGS:   HH=2 HL=3
  FUNDING:  +0.0010%    NEUTRAL

▌RECENT CANDLE PROFILE (4H)
  [🟢 $73,976 v:$309M]  [🔴 $73,850 v:$280M]  ...

▌KEY LEVELS
  SUPPORT:   $73,057 / $72,500
  RESISTANCE: $74,078 / $75,000

▌ANALYST NOTE
  BTC consolidating above 20EMA with declining volatility.
  Structure intact but momentum fading — observe for catalyst.

▌SIGNAL  👀 OBSERVE
```

## Project Structure

```
forscher/
├── run.py              # Main entry point — daemon loop
├── config.json         # User configuration
├── requirements.txt    # Python dependencies
├── state.json          # Runtime state (auto-generated)
├── logs/               # Cycle logs (auto-generated)
├── src/
│   ├── fetcher.py      # Binance Futures data fetching
│   ├── screener.py     # Screening funnel logic
│   ├── analyzer.py     # LLM analysis (DeepSeek via OrcaRouter)
│   ├── formatter.py    # Bloomberg terminal template
│   ├── notifier.py     # Telegram Bot API
│   └── evaluator.py    # Cycle performance tracking
└── README.md
```

## License

MIT
