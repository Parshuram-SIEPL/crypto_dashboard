# 🔭 Crypto Market Intelligence Dashboard

A multi-exchange crypto screener with technical indicator-based predictions,
volume spike detection, and short/medium-term Bull Score ranking.

---

## 📦 Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Run the dashboard

```bash
streamlit run app.py
```

The dashboard opens at `http://localhost:8501`

---

## 📁 Project Structure

```
crypto_dashboard/
├── app.py           # Streamlit UI — all tabs and charts
├── screener.py      # Main screening engine (orchestrates everything)
├── fetcher.py       # ccxt exchange connector + OHLCV fetcher
├── indicators.py    # RSI, MACD, EMA, Bollinger Bands, Stochastic
├── requirements.txt
└── README.md
```

---

## 🔧 How It Works

### Exchanges Supported
Binance, Bybit, OKX, KuCoin, Gate.io, Bitget, HTX (Huobi), MEXC
(No API keys needed — public data only)

### Data Fetched
- All tickers for your chosen quote currency (USDT / USDC / BTC / ETH)
- OHLCV candles for top-40 candidates across 1h, 4h, 1d timeframes

### Indicators Computed
| Indicator | Signal |
|---|---|
| RSI (14) | Oversold / Overbought zones |
| MACD (12/26/9) | Crossover detection |
| EMA 9/21 | Golden cross / Death cross |
| Bollinger Bands | Squeeze + band touch |
| Stochastic (14,3) | Momentum |
| Volume Ratio | Spike vs 20-period avg |

### Bull Score (0–100)
Each indicator contributes points. Weighted across timeframes:
- 1h → 30%
- 4h → 40%  ← Most weight (medium-term momentum)
- 1d → 30%

Score Bands:
- 🟢 65–100 = Strong Buy
- 🟡 40–64 = Watch
- 🔴 0–39 = Bearish

---

## 🖥 Dashboard Tabs

| Tab | Description |
|---|---|
| 📈 Overview | Market-wide stats, change distribution, volume scatter |
| 🟢 Gainers | Top 20 movers by 24h % |
| 🔴 Losers | Bottom 20 by 24h % |
| ⚡ Vol Spikes | Coins with 2x+ volume vs average |
| 🤖 Predictions | Full Bull Score table + chart, filterable by signal |
| 🔍 Deep Dive | Candlestick + RSI + full indicator breakdown for any coin |

---

## ⚠️ Disclaimer

This tool is for **educational and informational purposes only**.
It does not constitute financial advice. Crypto markets are highly volatile.
Always do your own research before trading.
