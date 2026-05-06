"""
screener.py — Main screening engine.
Fetches tickers, computes volume spikes, runs indicators on top candidates,
and returns ranked gainer/loser/prediction DataFrames.
"""

import pandas as pd
import numpy as np
import concurrent.futures
import time
from fetcher import get_exchange, fetch_tickers, fetch_ohlcv, compute_volume_spike
from indicators import compute_all_indicators


# How many top coins to deep-analyze (OHLCV + indicators) — heavier API load
TOP_N_DEEP = 40


def screen_exchange(exchange_name: str, quote: str = "USDT",
                    timeframes: list = None, progress_cb=None) -> dict:
    """
    Full screening pipeline for one exchange.

    Returns dict with keys:
      tickers     - full ticker DataFrame
      gainers     - top 20 by 24h change
      losers      - bottom 20 by 24h change
      vol_spikes  - coins with volume ratio >= 2x
      predictions - coins ranked by Bull Score (short + medium term)
      exchange    - exchange name
      quote       - quote currency used
      timestamp   - run time
    """
    if timeframes is None:
        timeframes = ["1h", "4h", "1d"]

    if progress_cb:
        progress_cb(f"🔌 Connecting to {exchange_name}...")

    exchange = get_exchange(exchange_name)

    if progress_cb:
        progress_cb(f"📊 Fetching all {quote} tickers from {exchange_name}...")

    df_tickers = fetch_tickers(exchange, quote)

    if df_tickers.empty:
        return {"error": f"No {quote} tickers found on {exchange_name}"}

    # ── Sort gainers / losers ────────────────────────────────────────────────
    df_sorted = df_tickers.sort_values("change24h", ascending=False)
    gainers   = df_sorted.head(20).copy()
    losers    = df_sorted.tail(20).copy()

    # ── Volume spike list (simple, no OHLCV needed) ──────────────────────────
    df_tickers["vol_24h_rank"] = df_tickers["quoteVolume"].rank(ascending=False)
    vol_spikes_simple = df_tickers[df_tickers["quoteVolume"] > 0].copy()
    vol_spikes_simple = vol_spikes_simple.sort_values("quoteVolume", ascending=False).head(30)

    # ── Select top candidates for deep analysis ───────────────────────────────
    # Blend: top gainers + high-volume + some from full list
    top_gainers_syms = gainers["symbol"].tolist()[:15]
    top_vol_syms     = vol_spikes_simple["symbol"].tolist()[:15]
    top_mktcap_syms  = df_tickers.sort_values("quoteVolume", ascending=False)["symbol"].tolist()[:15]

    candidate_syms = list(dict.fromkeys(
        top_gainers_syms + top_vol_syms + top_mktcap_syms
    ))[:TOP_N_DEEP]

    if progress_cb:
        progress_cb(f"🕯 Fetching OHLCV candles for {len(candidate_syms)} coins...")

    # ── Deep analysis: OHLCV + indicators per candidate ──────────────────────
    prediction_rows = []

    def _analyze_one(sym):
        ticker_row = df_tickers[df_tickers["symbol"] == sym]
        if ticker_row.empty:
            return None

        tr = ticker_row.iloc[0]
        row = {
            "symbol":      sym,
            "base":        tr["base"],
            "last":        tr["last"],
            "change24h":   tr["change24h"],
            "quoteVolume": tr["quoteVolume"],
            "spread_pct":  tr["spread_pct"],
        }

        # Fetch multiple timeframes
        signals_by_tf = {}
        for tf in timeframes:
            df_ohlcv = fetch_ohlcv(exchange, sym, timeframe=tf, limit=100)
            if df_ohlcv.empty:
                continue

            spike = compute_volume_spike(df_ohlcv, window=20)
            sigs  = compute_all_indicators(df_ohlcv)
            signals_by_tf[tf] = {**sigs, **spike}

        if not signals_by_tf:
            return None

        # Combined bull score: weight 1h(30%) + 4h(40%) + 1d(30%)
        tf_weights = {"1h": 0.30, "4h": 0.40, "1d": 0.30}
        combined_score = 0.0
        weight_sum = 0.0
        for tf, sigs in signals_by_tf.items():
            w = tf_weights.get(tf, 0.33)
            combined_score += sigs["bull_score"] * w
            weight_sum += w
        combined_score = round(combined_score / weight_sum if weight_sum > 0 else 0)

        row["bull_score_combined"] = combined_score
        row["signal_combined"] = (
            "🟢 Strong Buy"  if combined_score >= 65 else
            "🟡 Watch"       if combined_score >= 40 else
            "🔴 Bearish"
        )

        # Attach per-timeframe signals
        for tf in timeframes:
            s = signals_by_tf.get(tf, {})
            prefix = tf.replace("h", "H").replace("d", "D")
            row[f"{prefix}_rsi"]        = s.get("rsi", "-")
            row[f"{prefix}_macd_label"] = s.get("macd_label", "-")
            row[f"{prefix}_ema_label"]  = s.get("ema_label", "-")
            row[f"{prefix}_bb_label"]   = s.get("bb_label", "-")
            row[f"{prefix}_vol_ratio"]  = s.get("vol_ratio", "-")
            row[f"{prefix}_signal"]     = s.get("signal", "-")
            row[f"{prefix}_score"]      = s.get("bull_score", 0)

        # Volume spike from 1h data if available
        if "1h" in signals_by_tf:
            row["spike_ratio"] = signals_by_tf["1h"].get("spike_ratio", 1.0)
            row["is_spike"]    = signals_by_tf["1h"].get("is_spike", False)
        else:
            row["spike_ratio"] = 1.0
            row["is_spike"]    = False

        return row

    # Run in parallel (thread pool, safe with ccxt)
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as executor:
        futures = {executor.submit(_analyze_one, sym): sym for sym in candidate_syms}
        for future in concurrent.futures.as_completed(futures):
            r = future.result()
            if r:
                prediction_rows.append(r)

    df_pred = pd.DataFrame(prediction_rows)
    if not df_pred.empty:
        df_pred = df_pred.sort_values("bull_score_combined", ascending=False).reset_index(drop=True)

    # Volume spike list enriched
    vol_spike_rows = []
    if not df_pred.empty:
        for _, row in df_pred.iterrows():
            if row.get("is_spike"):
                vol_spike_rows.append(row)
    df_spikes = pd.DataFrame(vol_spike_rows)

    return {
        "exchange":    exchange_name,
        "quote":       quote,
        "tickers":     df_tickers,
        "gainers":     gainers,
        "losers":      losers,
        "vol_spikes":  df_spikes,
        "predictions": df_pred,
        "timestamp":   pd.Timestamp.now(),
    }
