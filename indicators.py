"""
indicators.py — Technical indicator computation (RSI, MACD, EMA, BB, Stoch)
Uses the `ta` library for all calculations.
"""

import pandas as pd
import numpy as np
import ta
from ta.trend import EMAIndicator, MACD
from ta.momentum import RSIIndicator, StochasticOscillator
from ta.volatility import BollingerBands


def compute_all_indicators(df: pd.DataFrame) -> dict:
    """
    Given an OHLCV DataFrame, compute all key indicators.
    Returns a flat dict of signal values + interpretation labels.
    """
    if df.empty or len(df) < 26:
        return _empty_signals()

    close = df["close"]
    high  = df["high"]
    low   = df["low"]
    vol   = df["volume"]

    result = {}

    # ── RSI ──────────────────────────────────────────────────────────────────
    rsi_ind = RSIIndicator(close=close, window=14)
    rsi_val = rsi_ind.rsi().iloc[-1]
    result["rsi"]       = round(rsi_val, 2)
    result["rsi_label"] = (
        "Oversold 🟢"   if rsi_val < 35 else
        "Overbought 🔴" if rsi_val > 65 else
        "Neutral ⚪"
    )
    result["rsi_score"] = (
        30 if rsi_val < 30 else   # strong oversold = bullish signal
        20 if rsi_val < 45 else
        10 if rsi_val < 55 else
        5  if rsi_val < 65 else
        0                         # overbought = bearish
    )

    # ── MACD ─────────────────────────────────────────────────────────────────
    macd_ind  = MACD(close=close, window_fast=12, window_slow=26, window_sign=9)
    macd_line = macd_ind.macd().iloc[-1]
    macd_sig  = macd_ind.macd_signal().iloc[-1]
    macd_hist = macd_ind.macd_diff().iloc[-1]
    macd_prev = macd_ind.macd_diff().iloc[-2] if len(df) > 2 else macd_hist

    result["macd"]       = round(macd_line, 6)
    result["macd_hist"]  = round(macd_hist, 6)
    result["macd_label"] = (
        "Bullish crossover 🟢" if macd_hist > 0 and macd_prev <= 0 else
        "Bearish crossover 🔴" if macd_hist < 0 and macd_prev >= 0 else
        "Bullish 🟢"           if macd_hist > 0 else
        "Bearish 🔴"
    )
    result["macd_score"] = (
        25 if macd_hist > 0 and macd_prev <= 0 else  # fresh crossover = strongest
        15 if macd_hist > 0 else
        0
    )

    # ── EMA 9 / 21 Cross ─────────────────────────────────────────────────────
    ema9  = EMAIndicator(close=close, window=9).ema_indicator()
    ema21 = EMAIndicator(close=close, window=21).ema_indicator()
    ema9_now  = ema9.iloc[-1];  ema9_prev  = ema9.iloc[-2]
    ema21_now = ema21.iloc[-1]; ema21_prev = ema21.iloc[-2]

    result["ema9"]       = round(ema9_now, 6)
    result["ema21"]      = round(ema21_now, 6)
    result["ema_label"]  = (
        "Golden cross 🟢" if ema9_now > ema21_now and ema9_prev <= ema21_prev else
        "Death cross 🔴"  if ema9_now < ema21_now and ema9_prev >= ema21_prev else
        "EMA Bullish 🟢"  if ema9_now > ema21_now else
        "EMA Bearish 🔴"
    )
    result["ema_score"]  = (
        20 if ema9_now > ema21_now and ema9_prev <= ema21_prev else
        12 if ema9_now > ema21_now else
        0
    )

    # ── Bollinger Bands ───────────────────────────────────────────────────────
    bb = BollingerBands(close=close, window=20, window_dev=2)
    bb_upper = bb.bollinger_hband().iloc[-1]
    bb_lower = bb.bollinger_lband().iloc[-1]
    bb_mid   = bb.bollinger_mavg().iloc[-1]
    bb_width = (bb_upper - bb_lower) / bb_mid if bb_mid > 0 else 0
    price_now = close.iloc[-1]

    result["bb_upper"]   = round(bb_upper, 6)
    result["bb_lower"]   = round(bb_lower, 6)
    result["bb_width"]   = round(bb_width * 100, 2)
    result["bb_label"]   = (
        "Near Lower Band 🟢" if price_now <= bb_lower * 1.01 else
        "Near Upper Band 🔴" if price_now >= bb_upper * 0.99 else
        "Squeeze ⚡"         if bb_width < 0.05 else
        "Mid Range ⚪"
    )
    result["bb_score"]   = (
        15 if price_now <= bb_lower * 1.01 else   # bouncing from bottom = bullish
        10 if bb_width < 0.05 else                # squeeze = breakout incoming
        0  if price_now >= bb_upper * 0.99 else
        5
    )

    # ── Stochastic ───────────────────────────────────────────────────────────
    stoch = StochasticOscillator(high=high, low=low, close=close, window=14, smooth_window=3)
    stoch_k = stoch.stoch().iloc[-1]
    stoch_d = stoch.stoch_signal().iloc[-1]

    result["stoch_k"]    = round(stoch_k, 2)
    result["stoch_d"]    = round(stoch_d, 2)
    result["stoch_label"]= (
        "Oversold 🟢"   if stoch_k < 20 else
        "Overbought 🔴" if stoch_k > 80 else
        "Neutral ⚪"
    )
    result["stoch_score"]= (
        10 if stoch_k < 20 else
        0  if stoch_k > 80 else
        5
    )

    # ── Volume trend ─────────────────────────────────────────────────────────
    vol_now  = vol.iloc[-1]
    vol_avg  = vol.tail(20).mean()
    vol_ratio = vol_now / vol_avg if vol_avg > 0 else 1.0
    result["vol_ratio"]  = round(vol_ratio, 2)
    result["vol_label"]  = (
        "🔥 Huge Spike"  if vol_ratio > 3 else
        "⬆ High Volume" if vol_ratio > 1.5 else
        "Normal"
    )
    result["vol_score"]  = (
        20 if vol_ratio > 3 else
        10 if vol_ratio > 1.5 else
        0
    )

    # ── Bull Score (0–100) ────────────────────────────────────────────────────
    raw_score = (
        result["rsi_score"]   +
        result["macd_score"]  +
        result["ema_score"]   +
        result["bb_score"]    +
        result["stoch_score"] +
        result["vol_score"]
    )
    # Max possible = 30+25+20+15+10+20 = 120 → normalize to 100
    bull_score = min(100, round(raw_score / 120 * 100))
    result["bull_score"] = bull_score
    result["signal"]     = (
        "🟢 Strong Buy"  if bull_score >= 65 else
        "🟡 Watch"       if bull_score >= 40 else
        "🔴 Bearish"
    )

    return result


def _empty_signals() -> dict:
    return {
        "rsi": 50, "rsi_label": "N/A", "rsi_score": 0,
        "macd": 0, "macd_hist": 0, "macd_label": "N/A", "macd_score": 0,
        "ema9": 0, "ema21": 0, "ema_label": "N/A", "ema_score": 0,
        "bb_upper": 0, "bb_lower": 0, "bb_width": 0, "bb_label": "N/A", "bb_score": 0,
        "stoch_k": 50, "stoch_d": 50, "stoch_label": "N/A", "stoch_score": 0,
        "vol_ratio": 1.0, "vol_label": "N/A", "vol_score": 0,
        "bull_score": 0, "signal": "⚪ No Data",
    }
