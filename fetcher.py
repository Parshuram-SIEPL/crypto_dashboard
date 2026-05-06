"""
fetcher.py — Exchange connector & raw data fetcher via ccxt
Supports: Binance, Bybit, OKX, KuCoin, Gate.io, Bitget, HTX (Huobi), MEXC
"""

import ccxt
import pandas as pd
import numpy as np
import time
from datetime import datetime
from typing import Optional

SUPPORTED_EXCHANGES = {
    "Binance":  "binance",
    "Bybit":    "bybit",
    "OKX":      "okx",
    "KuCoin":   "kucoin",
    "Gate.io":  "gateio",
    "Bitget":   "bitget",
    "HTX":      "htx",
    "MEXC":     "mexc",
}

QUOTE_CURRENCIES = ["USDT", "USDC", "BTC", "ETH"]

def get_exchange(name: str) -> ccxt.Exchange:
    """Instantiate a public (no-auth) ccxt exchange."""
    exchange_id = SUPPORTED_EXCHANGES.get(name, name.lower())
    exchange_class = getattr(ccxt, exchange_id)
    exchange = exchange_class({
        "enableRateLimit": True,
        "timeout": 15000,
        "options": {"defaultType": "spot"},
    })
    return exchange


def fetch_tickers(exchange: ccxt.Exchange, quote: str = "USDT") -> pd.DataFrame:
    """
    Fetch all tickers for a given quote currency from the exchange.
    Returns a DataFrame with columns:
      symbol, base, last, bid, ask, volume, quoteVolume, change24h, high24h, low24h, timestamp
    """
    try:
        tickers = exchange.fetch_tickers()
    except Exception as e:
        raise RuntimeError(f"Failed to fetch tickers from {exchange.id}: {e}")

    rows = []
    for sym, t in tickers.items():
        if not sym.endswith(f"/{quote}"):
            continue
        base = sym.split("/")[0]
        last      = t.get("last")    or 0
        bid       = t.get("bid")     or 0
        ask       = t.get("ask")     or 0
        vol       = t.get("baseVolume")  or 0
        qvol      = t.get("quoteVolume") or 0
        pct       = t.get("percentage")  or 0
        high      = t.get("high")    or 0
        low       = t.get("low")     or 0
        ts        = t.get("timestamp") or int(time.time() * 1000)

        if last <= 0 or vol <= 0:
            continue

        rows.append({
            "symbol":       sym,
            "base":         base,
            "last":         last,
            "bid":          bid,
            "ask":          ask,
            "spread_pct":   round((ask - bid) / last * 100, 4) if last > 0 else 0,
            "volume":       vol,
            "quoteVolume":  qvol,
            "change24h":    pct,
            "high24h":      high,
            "low24h":       low,
            "timestamp":    datetime.fromtimestamp(ts / 1000),
        })

    df = pd.DataFrame(rows)
    return df


def fetch_ohlcv(exchange: ccxt.Exchange, symbol: str,
                timeframe: str = "1h", limit: int = 100) -> pd.DataFrame:
    """
    Fetch OHLCV candles for a symbol.
    Returns DataFrame with: timestamp, open, high, low, close, volume
    """
    try:
        raw = exchange.fetch_ohlcv(symbol, timeframe=timeframe, limit=limit)
    except Exception as e:
        return pd.DataFrame()

    if not raw:
        return pd.DataFrame()

    df = pd.DataFrame(raw, columns=["timestamp", "open", "high", "low", "close", "volume"])
    df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms")
    df = df.astype({"open": float, "high": float, "low": float, "close": float, "volume": float})
    return df


def compute_volume_spike(df_ohlcv: pd.DataFrame, window: int = 20) -> dict:
    """
    Detect volume spike vs N-period average.
    Returns ratio (current_vol / avg_vol) and a boolean flag.
    """
    if df_ohlcv.empty or len(df_ohlcv) < window:
        return {"spike_ratio": 1.0, "is_spike": False}

    avg_vol     = df_ohlcv["volume"].iloc[:-1].tail(window).mean()
    current_vol = df_ohlcv["volume"].iloc[-1]

    ratio    = round(current_vol / avg_vol, 2) if avg_vol > 0 else 1.0
    is_spike = ratio >= 2.0

    return {"spike_ratio": ratio, "is_spike": is_spike}


def test_exchange_connection(name: str) -> bool:
    """Quick connectivity test — try loading markets."""
    try:
        ex = get_exchange(name)
        ex.load_markets()
        return True
    except Exception:
        return False
