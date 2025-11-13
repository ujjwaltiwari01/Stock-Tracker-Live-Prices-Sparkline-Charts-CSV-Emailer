import yfinance as yf

def get_yahoo(ticker: str):
    try:
        t = yf.Ticker(ticker)
        hist = t.history(period="1d")

        if hist.empty:
            return None, None

        close = float(hist["Close"].iloc[-1])
        open_ = float(hist["Open"].iloc[-1])
        pct = ((close - open_) / open_) * 100

        return close, pct
    except:
        return None, None
