# app.py
import streamlit as st
import pandas as pd
import yfinance as yf
import os
import io
from datetime import datetime
from dotenv import load_dotenv
import smtplib
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email import encoders
import matplotlib.pyplot as plt
import base64
import time

load_dotenv()

EMAIL_USER = os.getenv("EMAIL_USER")
EMAIL_PASS = os.getenv("EMAIL_PASS")
EMAIL_HOST = os.getenv("EMAIL_HOST", "smtp.gmail.com")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", 587))


# -----------------------------------------------------------
# PAGE SETTINGS
# -----------------------------------------------------------
st.set_page_config(page_title="Stock Tracker", page_icon="📈", layout="wide")
st.title("📈 Stock Tracker — Live Prices + Sparkline Charts")


# -----------------------------------------------------------
# INPUT SECTION
# -----------------------------------------------------------
col1, col2 = st.columns([3, 1])

with col1:
    typed = st.text_area(
        "Enter stock symbols:",
        placeholder="AAPL, TSLA, RELIANCE.NS, TCS.NS"
    )
    uploaded_file = st.file_uploader("Upload CSV of tickers", type=["csv"])
    header_row = st.checkbox("CSV has header row", value=True)

with col2:
    auto_refresh = st.checkbox("Auto-refresh", value=False)
    interval = st.number_input("Refresh interval (sec)", 10, 3600, 60)
    st.write("---")

    sample = pd.DataFrame({"symbol": ["AAPL", "TSLA", "RELIANCE.NS", "TCS.NS"]})
    st.download_button(
        "Download sample CSV",
        sample.to_csv(index=False),
        "sample_stock_list.csv"
    )


# -----------------------------------------------------------
# HELPERS
# -----------------------------------------------------------
def parse_symbols(typed_str, file, has_header):
    symbols = []

    if file:
        df = pd.read_csv(file, header=0 if has_header else None)
        col = df.columns[0] if has_header else None
        csv_syms = df[col].tolist() if has_header else df.iloc[:, 0].tolist()
        symbols.extend([str(s).strip() for s in csv_syms])

    if typed_str:
        typed_list = [s.strip() for s in typed_str.split(",")]
        for s in typed_list:
            if s and s not in symbols:
                symbols.append(s)

    return symbols


def fetch_price_and_history(symbol):
    try:
        t = yf.Ticker(symbol)
        hist = t.history(period="10d")

        if hist.empty:
            return None, None, None

        hist = hist.tail(7)

        closes = hist["Close"]
        last = float(closes.iloc[-1])
        prev = float(closes.iloc[-2]) if len(closes) > 1 else last

        pct = ((last - prev) / prev * 100) if prev else 0

        return round(last, 4), round(pct, 4), hist

    except:
        return None, None, None


def sparkline(series):
    fig, ax = plt.subplots(figsize=(2.5, 0.7))
    ax.plot(series.index, series.values)
    ax.axis("off")
    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", pad_inches=0)
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode()


def send_email(to_list, df):
    if df.empty:
        return False, "No data to send."

    csv_data = df.to_csv(index=False).encode()
    csv_buf = io.BytesIO(csv_data)

    msg = MIMEMultipart()
    msg["From"] = EMAIL_USER
    msg["To"] = ", ".join(to_list)
    msg["Subject"] = "Your Stock Price Report"
    msg.attach(MIMEText("Attached: Stock update CSV."))

    part = MIMEBase("application", "octet-stream")
    part.set_payload(csv_buf.read())
    encoders.encode_base64(part)
    part.add_header("Content-Disposition", "attachment; filename=stock_report.csv")
    msg.attach(part)

    try:
        server = smtplib.SMTP(EMAIL_HOST, EMAIL_PORT)
        server.starttls()
        server.login(EMAIL_USER, EMAIL_PASS)
        server.sendmail(EMAIL_USER, to_list, msg.as_string())
        server.quit()
        return True, "Email sent!"
    except Exception as e:
        return False, str(e)


# -----------------------------------------------------------
# AUTO REFRESH
# -----------------------------------------------------------
if "last_refresh" not in st.session_state:
    st.session_state["last_refresh"] = time.time()

if auto_refresh:
    elapsed = time.time() - st.session_state["last_refresh"]
    if elapsed > interval:
        st.session_state["last_refresh"] = time.time()
        st.rerun()


# -----------------------------------------------------------
# PARSE SYMBOLS
# -----------------------------------------------------------
symbols = parse_symbols(typed, uploaded_file, header_row)
st.write(f"**Parsed symbols:** {symbols}")

placeholder = st.empty()


# -----------------------------------------------------------
# FETCH + RENDER
# -----------------------------------------------------------
def run_fetch():
    if not symbols:
        placeholder.info("Please enter symbols first.")
        return None

    rows = []
    spark_map = {}
    history_map = {}

    progress = st.progress(0)

    for i, sym in enumerate(symbols):
        last, pct, hist = fetch_price_and_history(sym)

        rows.append({"symbol": sym, "last_price": last, "pct_change": pct})

        if hist is not None:
            spark_map[sym] = sparkline(hist["Close"])
            history_map[sym] = hist
        else:
            spark_map[sym] = None

        progress.progress((i + 1) / len(symbols))

    df = pd.DataFrame(rows)

    with placeholder.container():
        st.subheader("📊 Live Results")
        st.dataframe(df, use_container_width=True)

        st.subheader("📈 7-day Sparklines")
        cols = st.columns(4)
        for i, sym in enumerate(symbols):
            with cols[i % 4]:
                st.write(sym)
                if spark_map[sym]:
                    st.image(base64.b64decode(spark_map[sym]))
                else:
                    st.write("No data")

    return df, history_map


# -----------------------------------------------------------
# BUTTONS
# -----------------------------------------------------------
if st.button("🔄 Fetch Stock Data"):
    st.session_state["data"] = run_fetch()

if st.button("⬇ Download CSV"):
    if "data" not in st.session_state:
        st.warning("Fetch data first.")
    else:
        df, _ = st.session_state["data"]
        st.download_button("Download CSV", df.to_csv(index=False), "stock_report.csv")


email_to = st.text_input("Email CSV to:")
if st.button("✉ Send Email"):
    if "data" not in st.session_state:
        st.warning("Fetch data first.")
    else:
        df, _ = st.session_state["data"]
        emails = [e.strip() for e in email_to.split(",") if e.strip()]
        ok, msg = send_email(emails, df)

        # FIXED
        if ok:
            st.success(msg)
        else:
            st.error(msg)


# -----------------------------------------------------------
# FULL CHART VIEWER
# -----------------------------------------------------------
st.write("---")
st.subheader("📈 Full 7-Day Chart Viewer")

if "data" in st.session_state:
    df, history = st.session_state["data"]
    sym = st.selectbox("Select symbol:", df["symbol"])

    if history.get(sym) is not None:
        fig, ax = plt.subplots(figsize=(8, 3))
        ax.plot(history[sym]["Close"])
        ax.grid(True)
        st.pyplot(fig)
    else:
        st.warning("No history available.")

st.caption("⚡ Data from Yahoo Finance (delayed up to 15 min)")
