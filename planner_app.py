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

import math
from concurrent.futures import ThreadPoolExecutor

st.set_page_config(page_title="Target planner (Nifty 200)", layout="wide")


def atr_pct(d, n=20):
    prev = d["Close"].shift(1)
    tr = pd.concat([d["High"] - d["Low"], (d["High"] - prev).abs(), (d["Low"] - prev).abs()], axis=1).max(axis=1)
    a = tr.rolling(n).mean().iloc[-1]
    c = d["Close"].iloc[-1]
    return float(a / c * 100) if c and not np.isnan(a) else np.nan


@st.cache_data(ttl=3600, show_spinner=False)
def fundamentals(symbols):
    """Per-symbol yfinance info for the shown names only. Missing stays blank."""
    def one(s):
        try:
            i = yf.Ticker(s + ".NS").info or {}
        except Exception:
            i = {}
        mc = i.get("marketCap")
        return s, {
            "Market cap (Rs cr)": round(mc / 1e7) if isinstance(mc, (int, float)) else None,
            "P/E": round(i["trailingPE"], 1) if isinstance(i.get("trailingPE"), (int, float)) else None,
            "52w high": i.get("fiftyTwoWeekHigh"),
            "52w low": i.get("fiftyTwoWeekLow"),
            "Sector": i.get("sector") or "",
        }
    try:
        with ThreadPoolExecutor(8) as ex:
            return dict(ex.map(one, symbols))
    except Exception:
        return {}


st.title("Target planner: what does your goal need from the market?")
st.caption("Planning and information only. This page has no broker connection and no code that can place an order. Not investment advice.")

c1, c2, c3, c4 = st.columns(4)
capital = c1.number_input("Capital (Rs)", min_value=1000.0, value=10000.0, step=1000.0)
target = c2.number_input("Target profit (Rs)", min_value=1.0, value=2000.0, step=500.0)
days = c3.number_input("Trading days", min_value=1, max_value=250, value=2, step=1)
mode = c4.selectbox("Mode", ["intraday", "swing", "option"])

try:
    with st.spinner("Downloading Nifty 200 prices (one request)..."):
        data, pulled, err = fetch_all(tuple(UNIVERSE))
except Exception as e:
    data, pulled, err = {}, "", "Unexpected error: %s" % e

if err or not data:
    st.error("Could not get market data right now (%s). Nothing is shown below because it would be guesswork. Try again in a few minutes." % (err or "no symbols returned"))
    st.stop()

last_session = max(d.index[-1] for d in data.values())
st.caption("Data pulled: %s. Last NSE session in data: %s. Symbols loaded: %d of %d." % (
    pulled, last_session.strftime("%a %d %b %Y"), len(data), len(UNIVERSE)))

# ---------- Required return ----------
R = target / capital
r_day = (1 + R) ** (1.0 / days) - 1
st.subheader("1. What your target requires")
m1, m2, m3 = st.columns(3)
m1.metric("Total return needed", "%.2f%%" % (R * 100))
m2.metric("Needed per day, compounded", "%.3f%%" % (r_day * 100))
m3.metric("Over", "%d trading day%s" % (days, "" if days == 1 else "s"))
st.caption("Per day = (1 + %.4f)^(1/%d) - 1 = %.4f%%, assuming all gains are reinvested each day and costs, taxes and slippage are zero." % (R, days, r_day * 100))

# ---------- Honest odds ----------
cc, hh = [], []
atrs = {}
for s, d in data.items():
    pc = d["Close"].shift(1)
    cc.append((d["Close"] / pc - 1).dropna().iloc[-250:])
    hh.append((d["High"] / pc - 1).dropna().iloc[-250:])
    atrs[s] = atr_pct(d)
cc = pd.concat(cc)
hh = pd.concat(hh)
p_close = float((cc >= r_day).mean())
p_touch = float((hh >= r_day).mean())
p_streak = p_close ** days
med_abs = float(cc.abs().median() * 100)
atr_s = pd.Series(atrs).dropna()
st.subheader("2. The honest odds")
st.markdown(
    "Over the last year of Nifty 200 stocks, a stock closed up **%.3f%% or more on just %.1f%% of stock-days**; "
    "it touched that level at some point during the day %.1f%% of the time. The typical stock moves %.2f%% a day. "
    "Needing that every day for %d days, in a row, on one stock, has odds of roughly %s by the closing-move count, "
    "and that ignores brokerage, taxes and the fact that you cannot pick the right stock in advance."
    % (r_day * 100, p_close * 100, p_touch * 100, med_abs, days,
       ("%.2g%%" % (p_streak * 100)) if p_streak > 0 else "zero"))
cap_msg = None
if r_day * 100 > atr_s.max():
    cap_msg = "A cash equity cannot do this: no Nifty 200 stock has a recent daily range big enough to cover %.2f%% a day, and making Rs %s on Rs %s in %d day%s is not something cash-market trading delivers." % (
        r_day * 100, format(int(target), ","), format(int(capital), ","), days, "" if days == 1 else "s")
elif r_day * 100 > 5:
    cap_msg = "Cash equity can rarely do this: a %.2f%% gain every day is far beyond what even the wildest Nifty 200 names deliver day after day." % (r_day * 100)
elif R > 0.5:
    cap_msg = "A %.0f%% gain on capital in %d day%s is a lottery ticket, not a plan." % (R * 100, days, "" if days == 1 else "s")
if cap_msg:
    st.error(cap_msg)
if mode == "option":
    st.warning("Option mode: option premium, greeks, expiry and time decay are NOT modelled here. Below is only the move the underlying share would need to make.")

# ---------- Candidates ----------
st.subheader("3. Names whose real daily range could cover it")
rows = []
need_pct = r_day * 100
for s, d in data.items():
    a = atrs.get(s)
    if a is None or np.isnan(a):
        continue
    close = float(d["Close"].iloc[-1])
    dn = math.ceil(math.log(1 + R) / math.log(1 + a / 100)) if a > 0 else None
    rows.append({"Symbol": s, "Close": round(close, 2), "Avg daily range %": round(a, 2), "Days needed at that range": dn})
df = pd.DataFrame(rows)
if df.empty:
    st.error("No usable symbols.")
    st.stop()
df = df.sort_values("Avg daily range %", ascending=False)
ok = df[df["Avg daily range %"] >= need_pct]
closest = ok.empty
show = (df.head(10) if closest else ok.head(15)).copy()
if closest:
    st.info("Nothing has a 20-day average range of %.2f%% or more. Showing the 10 widest-ranging names instead; they would need more than one day's average range." % need_pct)

entry = show["Close"]
if mode == "option":
    show["Required underlying move (target) %"] = round(need_pct, 2)
    show["Underlying move over all days %"] = round(R * 100, 2)
    show["Note"] = "premium/greeks not modelled"
    cols_extra = []
else:
    if mode == "intraday":
        tgt_pct = need_pct
        stop_pct = (show["Avg daily range %"] * 0.5).round(2)
    else:
        tgt_pct = R * 100
        stop_pct = show["Avg daily range %"].round(2)
    show["Entry"] = entry
    show["Stop"] = (entry * (1 - stop_pct / 100)).round(2)
    show["Target"] = (entry * (1 + tgt_pct / 100)).round(2)
    show["Stop %"] = -stop_pct
    show["Target %"] = round(tgt_pct, 2)
    st.caption("Entry is the last close (a proxy for the next open). Intraday: target = the needed daily move, stop = half the average daily range. Swing: target = the whole needed return, stop = one average daily range. Rules of thumb for sizing, not predictions.")

fund = fundamentals(tuple(show["Symbol"]))
for k in ["Market cap (Rs cr)", "P/E", "52w high", "52w low", "Sector"]:
    show[k] = [fund.get(s, {}).get(k) for s in show["Symbol"]]
show = show.reset_index(drop=True)
st.dataframe(show, width='stretch', hide_index=True)
st.caption("Fundamentals come straight from Yahoo Finance via yfinance. A blank means Yahoo returned nothing. Entry, stop and target are mechanical levels, not recommendations.")
