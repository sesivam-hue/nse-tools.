# ---------- Nifty 200 universe: one symbol per line, no .NS needed. Edit freely. ----------
UNIVERSE_TEXT = """
360ONE
ABB
APLAPOLLO
AUBANK
ADANIENSOL
ADANIENT
ADANIGREEN
ADANIPORTS
ADANIPOWER
ATGL
ABCAPITAL
AMBUJACEM
APARINDS
APOLLOHOSP
ASHOKLEY
ASIANPAINT
ASTRAL
AUROPHARMA
DMART
AXISBANK
BSE
BAJAJ-AUTO
BAJFINANCE
BAJAJFINSV
BAJAJHLDNG
BANKBARODA
BANKINDIA
MAHABANK
BDL
BEL
BHARATFORG
BHEL
BPCL
BHARTIARTL
GROWW
BIOCON
BLUESTARCO
BOSCHLTD
BRITANNIA
CGPOWER
CANBK
CHOLAFIN
CIPLA
COALINDIA
COCHINSHIP
COFORGE
COLPAL
CONCOR
CUMMINSIND
DLF
DABUR
DIVISLAB
DIXON
DRREDDY
EICHERMOT
ETERNAL
EXIDEIND
NYKAA
FEDERALBNK
FORTIS
GAIL
GVT&D
GMRAIRPORT
GLENMARK
GODFRYPHLP
GODREJCP
GODREJPROP
GRASIM
HCLTECH
HDFCAMC
HDFCBANK
HDFCLIFE
HAVELLS
HEROMOTOCO
HINDALCO
HAL
HINDCOPPER
HINDPETRO
HINDUNILVR
HINDZINC
POWERINDIA
HYUNDAI
ICICIBANK
ICICIGI
ICICIAMC
IDFCFIRSTB
ITC
INDIANB
INDHOTEL
IOC
IRCTC
IRFC
IREDA
INDUSTOWER
INDUSINDBK
NAUKRI
INFY
INDIGO
JSWENERGY
JSWSTEEL
JINDALSTEL
JIOFIN
JUBLFOOD
KEI
KALYANKJIL
KOTAKBANK
LTF
LGEINDIA
LICHSGFIN
LTM
LT
LAURUSLABS
LENSKART
LICI
LODHA
LUPIN
MRF
M&MFIN
M&M
MANKIND
MARICO
MARUTI
MFSL
MAXHEALTH
MAZDOCK
MEESHO
MOTILALOFS
MPHASIS
MCX
MUTHOOTFIN
NHPC
NLCINDIA
NMDC
NTPC
NATIONALUM
NESTLEIND
OBEROIRLTY
ONGC
OIL
PAYTM
OFSS
POLICYBZR
PIIND
PAGEIND
PATANJALI
PERSISTENT
PHOENIXLTD
PIDILITIND
POLYCAB
PFC
POWERGRID
PREMIERENE
PRESTIGE
PNB
RECLTD
RADICO
RVNL
RELIANCE
SBICARD
SBILIFE
SRF
MOTHERSON
SHRIRAMFIN
ENRIN
SIEMENS
SOLARINDS
SBIN
SAIL
SUNPHARMA
SUPREMEIND
SUZLON
SWIGGY
TVSMOTOR
TATACAP
TATACOMM
TCS
TATACONSUM
TMCV
TMPV
TATAPOWER
TATASTEEL
TECHM
TITAN
TORNTPHARM
TRENT
TIINDIA
UPL
ULTRACEMCO
UNIONBANK
UNITDSPR
VBL
VAML
VEDL
VMM
IDEA
VOLTAS
WAAREEENER
WIPRO
YESBANK
ZYDUSLIFE
"""
UNIVERSE = [s.strip().upper() for s in UNIVERSE_TEXT.split() if s.strip()]

import datetime as dt
import numpy as np
import pandas as pd
import streamlit as st
import yfinance as yf


@st.cache_data(ttl=1800, show_spinner=False)
def fetch_all(symbols, period="2y"):
    """One bulk download. Returns (dict symbol -> DataFrame, pulled_at_text, error_text)."""
    try:
        raw = yf.download([s + ".NS" for s in symbols], period=period, interval="1d",
                          group_by="ticker", auto_adjust=False, threads=True,
                          progress=False)
    except Exception as e:
        return {}, "", "Download failed: %s" % e
    out = {}
    try:
        for s in symbols:
            try:
                d = raw[s + ".NS"][["Open", "High", "Low", "Close", "Volume"]].dropna(subset=["Close"])
                if len(d) > 30:
                    out[s] = d
            except Exception:
                continue
    except Exception as e:
        return {}, "", "Could not read download: %s" % e
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30)))
    return out, now.strftime("%a %d %b %Y, %H:%M IST"), ""

st.set_page_config(page_title="NSE momentum screener", layout="wide")
st.title("NSE momentum screener (Nifty 200)")
st.caption("Screener only. No broker connection, no orders, no code that can place one. Not investment advice.")

try:
    with st.spinner("Downloading Nifty 200 prices (one request)..."):
        data, pulled, err = fetch_all(tuple(UNIVERSE))
except Exception as e:
    data, pulled, err = {}, "", "Unexpected error: %s" % e
if err or not data:
    st.error("Could not get market data right now (%s). Try again in a few minutes." % (err or "no symbols returned"))
    st.stop()
last_session = max(d.index[-1] for d in data.values())
st.caption("Data pulled: %s. Last NSE session in data: %s." % (pulled, last_session.strftime("%a %d %b %Y")))

vol_mult = st.slider("Volume vs 20-day average (rule says 2.0)", 1.0, 3.0, 2.0, 0.1)

rows, skipped = [], []
funnel = {"scanned": 0, "close > Rs 50": 0, "> 200-day average": 0, "> 50-week average": 0, "within 5% of 52-week high": 0, "volume rule": 0}
for s, d in data.items():
    try:
        if len(d) < 200:
            skipped.append(s); continue
        c = d["Close"]; close = float(c.iloc[-1])
        funnel["scanned"] += 1
        if not close > 50: continue
        funnel["close > Rs 50"] += 1
        if not close > c.rolling(200).mean().iloc[-1]: continue
        funnel["> 200-day average"] += 1
        wk = c.resample("W").last().dropna()
        if len(wk) < 50 or not float(wk.iloc[-1]) > wk.rolling(50).mean().iloc[-1]: continue
        funnel["> 50-week average"] += 1
        hi = float(d["High"].iloc[-252:].max())
        pct = (hi - close) / hi * 100
        if pct > 5: continue
        funnel["within 5% of 52-week high"] += 1
        ratio = float(d["Volume"].iloc[-1] / d["Volume"].iloc[-21:-1].mean())
        if not ratio >= vol_mult: continue
        funnel["volume rule"] += 1
        rows.append({"Symbol": s, "Close": round(close, 2), "% from 52w high": round(pct, 2),
                     "Volume ratio": round(ratio, 2), "Entry (next open)": round(close, 2),
                     "Stop (-5%)": round(close * 0.95, 2), "Target (+15%)": round(close * 1.15, 2)})
    except Exception:
        skipped.append(s)

st.write("Funnel: " + " -> ".join("%s: %d" % kv for kv in funnel.items()) + ". Skipped (too little history or bad data): %s." % (", ".join(skipped) or "none"))
if rows:
    st.dataframe(pd.DataFrame(rows).sort_values("Volume ratio", ascending=False), width='stretch', hide_index=True)
else:
    st.info("No stock passes every rule on the last session. That is normal on many days. Try lowering the volume slider to 1.5.")
st.caption("Entry uses the last close as a stand-in for the next open.")
