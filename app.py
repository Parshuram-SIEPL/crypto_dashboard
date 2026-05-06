"""
app.py — Streamlit Crypto Market Intelligence Dashboard
Run with: streamlit run app.py
"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime
import time

from fetcher import SUPPORTED_EXCHANGES, get_exchange, fetch_ohlcv, test_exchange_connection
from screener import screen_exchange
from indicators import compute_all_indicators

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Crypto Intelligence",
    page_icon="🔭",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Mono:wght@400;700&family=Inter:wght@300;400;600&display=swap');

html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
h1, h2, h3 { font-family: 'Space Mono', monospace; }

.stMetric { background: #0d1117; border: 1px solid #21262d; border-radius: 10px; padding: 12px; }
.bull-score-high  { color: #39d353; font-weight: bold; font-size: 1.1em; }
.bull-score-mid   { color: #f0c060; font-weight: bold; }
.bull-score-low   { color: #f85149; font-weight: bold; }

.header-bar {
    background: linear-gradient(90deg, #0d1117 0%, #161b22 100%);
    border-bottom: 1px solid #21262d;
    padding: 1rem 0;
    margin-bottom: 1.5rem;
}
</style>
""", unsafe_allow_html=True)

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 🔭 Crypto Intelligence")
    st.markdown("---")

    selected_exchange = st.selectbox(
        "Exchange",
        list(SUPPORTED_EXCHANGES.keys()),
        index=0,
    )

    quote_currency = st.selectbox(
        "Quote Currency",
        ["USDT", "USDC", "BTC", "ETH"],
        index=0,
    )

    timeframes = st.multiselect(
        "Timeframes for analysis",
        ["1h", "4h", "1d"],
        default=["1h", "4h", "1d"],
    )

    st.markdown("---")
    run_btn = st.button("🚀 Run Screener", use_container_width=True, type="primary")

    st.markdown("---")
    auto_refresh = st.checkbox("Auto-refresh (5 min)")

    st.markdown("---")
    st.markdown("**Deep Coin Analysis**")
    custom_coin = st.text_input("Coin symbol (e.g. BTC)", "").upper().strip()
    deep_btn    = st.button("🔍 Analyze Coin", use_container_width=True)

    st.markdown("---")
    st.caption("📌 Data is for informational purposes only. Not financial advice.")


# ── Helper: color score ───────────────────────────────────────────────────────
def score_color(score):
    if score >= 65: return "🟢"
    if score >= 40: return "🟡"
    return "🔴"


def fmt_change(val):
    try:
        val = float(val)
        return f"+{val:.2f}%" if val >= 0 else f"{val:.2f}%"
    except:
        return str(val)


def color_df(df: pd.DataFrame, col: str):
    """Apply conditional color styling to a column."""
    def _style(val):
        try:
            v = float(val)
            if v >= 0: return "color: #39d353"
            return "color: #f85149"
        except:
            return ""
    return df.style.applymap(_style, subset=[col])


# ── Main area ─────────────────────────────────────────────────────────────────
st.markdown("# 🔭 Crypto Market Intelligence")
st.caption(f"Exchange: **{selected_exchange}** | Quote: **{quote_currency}** | {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

# Tabs
tab_overview, tab_gainers, tab_losers, tab_spikes, tab_predict, tab_deep = st.tabs([
    "📈 Overview", "🟢 Gainers", "🔴 Losers", "⚡ Vol Spikes", "🤖 Predictions", "🔍 Deep Dive"
])


# ── Run screener ──────────────────────────────────────────────────────────────
if "result" not in st.session_state:
    st.session_state["result"] = None

if run_btn:
    if not timeframes:
        st.error("Please select at least one timeframe.")
    else:
        progress = st.progress(0)
        status   = st.empty()

        msgs = []
        def update_progress(msg):
            msgs.append(msg)
            status.info(msg)
            progress.progress(min(len(msgs) / 6, 0.95))

        with st.spinner("Running screener..."):
            result = screen_exchange(
                exchange_name=selected_exchange,
                quote=quote_currency,
                timeframes=timeframes,
                progress_cb=update_progress,
            )

        progress.progress(1.0)
        time.sleep(0.3)
        progress.empty()
        status.empty()

        if "error" in result:
            st.error(result["error"])
        else:
            st.session_state["result"] = result
            st.success(f"✅ Screener complete — {len(result['tickers'])} {quote_currency} pairs analyzed.")


result = st.session_state.get("result")

# ── Overview tab ──────────────────────────────────────────────────────────────
with tab_overview:
    if result is None:
        st.info("👈 Select an exchange and click **Run Screener** to start.")
    else:
        df_t = result["tickers"]

        col1, col2, col3, col4, col5 = st.columns(5)
        col1.metric("Total Pairs",      len(df_t))
        col2.metric("Top Gainer 24h",   fmt_change(result["gainers"]["change24h"].iloc[0]) if not result["gainers"].empty else "-",
                    result["gainers"]["base"].iloc[0] if not result["gainers"].empty else "")
        col3.metric("Top Loser 24h",    fmt_change(result["losers"]["change24h"].iloc[-1]) if not result["losers"].empty else "-",
                    result["losers"]["base"].iloc[-1] if not result["losers"].empty else "")
        col4.metric("Vol Spike Coins",  len(result["vol_spikes"]))
        col5.metric("Strong Buy Coins",
                    len(result["predictions"][result["predictions"]["signal_combined"] == "🟢 Strong Buy"])
                    if not result["predictions"].empty else 0)

        st.markdown("---")

        # 24h change distribution
        st.subheader("📊 24h Change Distribution")
        fig_hist = px.histogram(
            df_t, x="change24h", nbins=60,
            color_discrete_sequence=["#58a6ff"],
            labels={"change24h": "24h Change (%)"},
            template="plotly_dark",
        )
        fig_hist.update_layout(
            paper_bgcolor="#0d1117", plot_bgcolor="#0d1117",
            font=dict(family="Space Mono", color="#c9d1d9"),
            height=300,
        )
        st.plotly_chart(fig_hist, use_container_width=True)

        # Volume vs Price change scatter
        st.subheader("💧 Volume vs Price Change")
        df_scatter = df_t[df_t["quoteVolume"] > 0].copy()
        df_scatter["logVol"] = df_scatter["quoteVolume"].apply(lambda x: round(x, 0))
        fig_sc = px.scatter(
            df_scatter.head(200), x="change24h", y="logVol",
            hover_name="base",
            color="change24h",
            color_continuous_scale="RdYlGn",
            labels={"change24h": "24h %", "logVol": "Quote Volume"},
            template="plotly_dark",
            size_max=15,
        )
        fig_sc.update_layout(
            paper_bgcolor="#0d1117", plot_bgcolor="#0d1117",
            font=dict(family="Space Mono", color="#c9d1d9"),
            height=350, coloraxis_showscale=False,
        )
        st.plotly_chart(fig_sc, use_container_width=True)


# ── Gainers tab ───────────────────────────────────────────────────────────────
with tab_gainers:
    if result is None:
        st.info("Run screener first.")
    else:
        st.subheader(f"🟢 Top 20 Gainers — {quote_currency} pairs on {selected_exchange}")
        df_g = result["gainers"].copy()
        df_g["change24h"] = df_g["change24h"].apply(lambda x: f"+{x:.2f}%")
        df_g["quoteVolume"] = df_g["quoteVolume"].apply(lambda x: f"${x:,.0f}")
        df_g["spread_pct"]  = df_g["spread_pct"].apply(lambda x: f"{x:.3f}%")
        df_g["last"]        = df_g["last"].apply(lambda x: f"{x:.6f}" if x < 1 else f"{x:.4f}")

        st.dataframe(
            df_g[["base", "last", "change24h", "quoteVolume", "spread_pct"]].rename(columns={
                "base": "Coin", "last": "Price", "change24h": "24h Change",
                "quoteVolume": "Volume (USDT)", "spread_pct": "Spread",
            }),
            use_container_width=True, height=600,
        )

        # Bar chart
        df_g_raw = result["gainers"].copy().head(15)
        fig_bar = px.bar(
            df_g_raw, x="base", y="change24h",
            color="change24h", color_continuous_scale="Greens",
            template="plotly_dark",
            labels={"base": "Coin", "change24h": "24h %"},
        )
        fig_bar.update_layout(
            paper_bgcolor="#0d1117", plot_bgcolor="#0d1117",
            font=dict(family="Space Mono", color="#c9d1d9"),
            height=320, coloraxis_showscale=False,
        )
        st.plotly_chart(fig_bar, use_container_width=True)


# ── Losers tab ────────────────────────────────────────────────────────────────
with tab_losers:
    if result is None:
        st.info("Run screener first.")
    else:
        st.subheader(f"🔴 Top 20 Losers — {quote_currency} pairs on {selected_exchange}")
        df_l = result["losers"].copy().sort_values("change24h")
        df_l["change24h"]   = df_l["change24h"].apply(lambda x: f"{x:.2f}%")
        df_l["quoteVolume"] = df_l["quoteVolume"].apply(lambda x: f"${x:,.0f}")
        df_l["last"]        = df_l["last"].apply(lambda x: f"{x:.6f}" if x < 1 else f"{x:.4f}")

        st.dataframe(
            df_l[["base", "last", "change24h", "quoteVolume"]].rename(columns={
                "base": "Coin", "last": "Price", "change24h": "24h Change",
                "quoteVolume": "Volume (USDT)",
            }),
            use_container_width=True, height=600,
        )

        df_l_raw = result["losers"].copy().sort_values("change24h").head(15)
        fig_bar2 = px.bar(
            df_l_raw, x="base", y="change24h",
            color="change24h", color_continuous_scale="Reds_r",
            template="plotly_dark",
        )
        fig_bar2.update_layout(
            paper_bgcolor="#0d1117", plot_bgcolor="#0d1117",
            font=dict(family="Space Mono", color="#c9d1d9"),
            height=320, coloraxis_showscale=False,
        )
        st.plotly_chart(fig_bar2, use_container_width=True)


# ── Volume Spikes tab ─────────────────────────────────────────────────────────
with tab_spikes:
    if result is None:
        st.info("Run screener first.")
    else:
        df_sp = result["vol_spikes"]
        if df_sp.empty:
            st.warning("No volume spikes detected in current scan. Try more timeframes.")
        else:
            st.subheader(f"⚡ Volume Spike Coins (2x+ above 20-period avg)")
            cols_show = ["base", "last", "change24h", "quoteVolume", "spike_ratio", "signal_combined"]
            cols_available = [c for c in cols_show if c in df_sp.columns]
            df_show = df_sp[cols_available].copy()
            if "spike_ratio" in df_show:
                df_show["spike_ratio"] = df_show["spike_ratio"].apply(lambda x: f"{x:.1f}x")
            if "change24h" in df_show:
                df_show["change24h"] = df_show["change24h"].apply(lambda x: f"{x:+.2f}%")
            if "quoteVolume" in df_show:
                df_show["quoteVolume"] = df_show["quoteVolume"].apply(lambda x: f"${x:,.0f}")

            st.dataframe(df_show.rename(columns={
                "base": "Coin", "last": "Price", "change24h": "24h %",
                "quoteVolume": "Volume", "spike_ratio": "Vol Spike",
                "signal_combined": "Signal"
            }), use_container_width=True, height=500)


# ── Predictions tab ───────────────────────────────────────────────────────────
with tab_predict:
    if result is None:
        st.info("Run screener first.")
    else:
        df_pr = result["predictions"]
        if df_pr.empty:
            st.warning("Prediction data not available.")
        else:
            st.subheader("🤖 Bull Score Predictions — Short & Medium Term")
            st.caption("Bull Score: combined weighted signal from RSI, MACD, EMA, Bollinger Bands, Stochastic, Volume across timeframes.")

            # Filter selector
            filter_sig = st.multiselect(
                "Filter by signal",
                ["🟢 Strong Buy", "🟡 Watch", "🔴 Bearish"],
                default=["🟢 Strong Buy", "🟡 Watch"],
            )
            df_filtered = df_pr[df_pr["signal_combined"].isin(filter_sig)].copy() if filter_sig else df_pr.copy()

            # Display cols
            display_cols = ["base", "last", "change24h", "quoteVolume", "bull_score_combined", "signal_combined"]
            tf_score_cols = [c for c in df_pr.columns if c.endswith("_score") and c != "bull_score_combined"]
            tf_sig_cols   = [c for c in df_pr.columns if c.endswith("_signal")]

            all_display = display_cols + tf_score_cols
            all_display = [c for c in all_display if c in df_filtered.columns]

            df_show = df_filtered[all_display].copy()
            if "change24h" in df_show.columns:
                df_show["change24h"] = df_show["change24h"].apply(lambda x: f"{x:+.2f}%" if isinstance(x, (int, float)) else x)
            if "quoteVolume" in df_show.columns:
                df_show["quoteVolume"] = df_show["quoteVolume"].apply(lambda x: f"${x:,.0f}" if isinstance(x, (int, float)) else x)

            rename_map = {
                "base": "Coin", "last": "Price", "change24h": "24h %",
                "quoteVolume": "Volume", "bull_score_combined": "Bull Score",
                "signal_combined": "Signal",
            }
            df_show = df_show.rename(columns=rename_map)

            st.dataframe(df_show, use_container_width=True, height=600)

            # Bull score bar chart
            top_pred = df_filtered.head(20).copy()
            fig_pred = go.Figure(go.Bar(
                x=top_pred["base"],
                y=top_pred["bull_score_combined"],
                marker_color=[
                    "#39d353" if s >= 65 else "#f0c060" if s >= 40 else "#f85149"
                    for s in top_pred["bull_score_combined"]
                ],
                text=top_pred["bull_score_combined"].apply(lambda x: f"{x}"),
                textposition="outside",
            ))
            fig_pred.update_layout(
                title="Top Coins by Bull Score",
                paper_bgcolor="#0d1117", plot_bgcolor="#0d1117",
                font=dict(family="Space Mono", color="#c9d1d9"),
                yaxis=dict(range=[0, 105]),
                height=380,
            )
            st.plotly_chart(fig_pred, use_container_width=True)


# ── Deep Dive tab ─────────────────────────────────────────────────────────────
with tab_deep:
    st.subheader("🔍 Deep Coin Analysis")

    # Auto-populate from prediction table click
    selected_coin = custom_coin

    if result and not result["predictions"].empty and not selected_coin:
        top_coin = result["predictions"].iloc[0]["base"] if not result["predictions"].empty else ""
        st.caption(f"Tip: Top predicted coin is **{top_coin}** — enter it above for deep analysis.")

    if deep_btn and selected_coin:
        q = quote_currency
        sym = f"{selected_coin}/{q}"

        st.markdown(f"### {selected_coin}/{q} — Multi-timeframe Analysis")

        try:
            exchange = get_exchange(selected_exchange)
            tf_results = {}

            for tf in (timeframes if timeframes else ["1h", "4h", "1d"]):
                df_ohlcv = fetch_ohlcv(exchange, sym, timeframe=tf, limit=150)
                if not df_ohlcv.empty:
                    sigs = compute_all_indicators(df_ohlcv)
                    tf_results[tf] = (df_ohlcv, sigs)

            if not tf_results:
                st.error(f"Could not fetch OHLCV data for {sym}. Check if this pair exists.")
            else:
                # Show candlestick for first timeframe
                tf_main = list(tf_results.keys())[0]
                df_c, sigs_main = tf_results[tf_main]

                fig_candle = go.Figure(data=[go.Candlestick(
                    x=df_c["timestamp"],
                    open=df_c["open"], high=df_c["high"],
                    low=df_c["low"], close=df_c["close"],
                    increasing_line_color="#39d353",
                    decreasing_line_color="#f85149",
                )])
                fig_candle.add_trace(go.Bar(
                    x=df_c["timestamp"], y=df_c["volume"],
                    name="Volume", opacity=0.3,
                    marker_color="#58a6ff", yaxis="y2",
                ))
                fig_candle.update_layout(
                    title=f"{sym} — {tf_main} Candlestick",
                    paper_bgcolor="#0d1117", plot_bgcolor="#0d1117",
                    font=dict(family="Space Mono", color="#c9d1d9"),
                    xaxis_rangeslider_visible=False,
                    yaxis2=dict(overlaying="y", side="right", showgrid=False),
                    height=420,
                )
                st.plotly_chart(fig_candle, use_container_width=True)

                # Indicator table per timeframe
                st.markdown("#### 📋 Indicator Summary")
                rows_ind = []
                for tf, (_, sigs) in tf_results.items():
                    rows_ind.append({
                        "Timeframe": tf,
                        "RSI":       f"{sigs['rsi']:.1f} — {sigs['rsi_label']}",
                        "MACD":      sigs["macd_label"],
                        "EMA":       sigs["ema_label"],
                        "BB":        sigs["bb_label"],
                        "Stoch":     f"{sigs['stoch_k']:.1f} — {sigs['stoch_label']}",
                        "Vol Ratio": f"{sigs['vol_ratio']:.1f}x",
                        "Bull Score":f"{sigs['bull_score']} — {sigs['signal']}",
                    })
                st.dataframe(pd.DataFrame(rows_ind).set_index("Timeframe"), use_container_width=True)

                # RSI + close price chart
                tf2 = list(tf_results.keys())[0]
                df_rsi_plot, _ = tf_results[tf2]
                import ta as _ta
                rsi_series = _ta.momentum.RSIIndicator(close=df_rsi_plot["close"], window=14).rsi()
                fig_rsi = go.Figure()
                fig_rsi.add_trace(go.Scatter(x=df_rsi_plot["timestamp"], y=rsi_series, name="RSI", line=dict(color="#58a6ff")))
                fig_rsi.add_hline(y=70, line_dash="dot", line_color="#f85149", annotation_text="Overbought")
                fig_rsi.add_hline(y=30, line_dash="dot", line_color="#39d353", annotation_text="Oversold")
                fig_rsi.update_layout(
                    title=f"RSI (14) — {tf2}",
                    paper_bgcolor="#0d1117", plot_bgcolor="#0d1117",
                    font=dict(family="Space Mono", color="#c9d1d9"),
                    height=250, yaxis=dict(range=[0, 100]),
                )
                st.plotly_chart(fig_rsi, use_container_width=True)

        except Exception as e:
            st.error(f"Error: {e}")
    elif deep_btn and not selected_coin:
        st.warning("Enter a coin symbol in the sidebar first.")
    else:
        st.info("Enter a coin symbol in the sidebar and click **Analyze Coin**.")

# ── Auto-refresh ──────────────────────────────────────────────────────────────
if auto_refresh:
    st.caption("⏱ Auto-refresh active — page will reload every 5 minutes.")
    time.sleep(300)
    st.rerun()
