from scraper import search_user_tweets
from flask import Flask, render_template, request, jsonify
import requests
from datetime import datetime, timedelta
import yfinance as yf
import json

app = Flask(__name__)

# ============== KALSHI API ==============
KALSHI_API_BASE = "https://api.elections.kalshi.com/trade-api/v2"

def get_kalshi_markets(search_term=None, expiration_filter=None):
    """Fetch markets from Kalshi"""
    url = f"{KALSHI_API_BASE}/markets"
    params = {"status": "open", "limit": 1000}
    
    try:
        response = requests.get(url, params=params)
        if response.status_code == 200:
            markets = response.json().get("markets", [])
            if search_term:
                markets = [m for m in markets if search_term.lower() in m.get("title", "").lower()]
            
            now = datetime.now()
            cleaned = []
            for m in markets:
                yes_price = m.get("yes_ask") or m.get("last_price") or m.get("yes_bid") or 0
                if yes_price and yes_price < 1:
                    yes_price = int(yes_price * 100)
                
                exp_str = m.get("end_date") or m.get("close_time") or m.get("expiration_time") or m.get("expected_expiration_time") or ""
                days_until_exp = None
                exp_category = "unknown"
                
                if exp_str:
                    try:
                        if "T" in exp_str:
                            exp_date = datetime.fromisoformat(exp_str.replace("Z", "+00:00"))
                        else:
                            exp_date = datetime.strptime(exp_str[:10], "%Y-%m-%d")
                        days_until_exp = (exp_date.replace(tzinfo=None) - now).days
                        
                        if days_until_exp < 0:
                            continue
                        elif days_until_exp < 30:
                            exp_category = "< 1 month"
                        elif days_until_exp < 90:
                            exp_category = "1-3 months"
                        elif days_until_exp < 180:
                            exp_category = "3-6 months"
                        elif days_until_exp < 365:
                            exp_category = "6-12 months"
                        else:
                            exp_category = "> 1 year"
                    except:
                        pass
                
                if expiration_filter and expiration_filter != "all":
                    if exp_category != expiration_filter:
                        continue
                
                cleaned.append({
                    "ticker": m.get("ticker"),
                    "title": m.get("title"),
                    "yes_price": yes_price,
                    "volume": m.get("volume", 0),
                    "status": m.get("status"),
                    "days_until_exp": days_until_exp,
                    "exp_category": exp_category,
                    "close_time": exp_str,
                    "source": "kalshi"
                })
            
            cleaned.sort(key=lambda x: x.get("days_until_exp") if x.get("days_until_exp") is not None else 9999)
            return cleaned
        return []
    except Exception as e:
        print(f"Kalshi API error: {e}")
        return []

def get_kalshi_market_price(ticker):
    """Get current price for a specific market"""
    url = f"{KALSHI_API_BASE}/markets/{ticker}"
    try:
        response = requests.get(url)
        if response.status_code == 200:
            market = response.json().get("market", {})
            return {
                "ticker": ticker,
                "title": market.get("title"),
                "yes_price": market.get("yes_price"),
                "no_price": market.get("no_price"),
                "volume": market.get("volume")
            }
        return None
    except Exception as e:
        print(f"Kalshi price error: {e}")
        return None

# ============== POLYMARKET API ==============
def get_polymarket_markets(search_term=None, expiration_filter=None):
    """Fetch markets from Polymarket"""
    url = "https://gamma-api.polymarket.com/markets"
    params = {"closed": "false", "limit": 100}
    
    try:
        response = requests.get(url, params=params)
        if response.status_code == 200:
            markets = response.json()
            if search_term:
                markets = [m for m in markets if search_term.lower() in m.get("question", "").lower()]
            
            now = datetime.now()
            cleaned = []
            for m in markets:
                outcomes = m.get("outcomePrices", "[]")
                if isinstance(outcomes, str):
                    try:
                        outcomes = json.loads(outcomes)
                    except:
                        outcomes = []
                
                yes_price = 0
                if outcomes and len(outcomes) > 0:
                    try:
                        yes_price = int(float(outcomes[0]) * 100)
                    except:
                        pass
                
                exp_str = m.get("endDate") or m.get("end_date_iso") or ""
                days_until_exp = None
                exp_category = "unknown"
                
                if exp_str:
                    try:
                        exp_date = datetime.fromisoformat(exp_str.replace("Z", "+00:00"))
                        days_until_exp = (exp_date.replace(tzinfo=None) - now).days
                        
                        if days_until_exp < 0:
                            continue
                        elif days_until_exp < 30:
                            exp_category = "< 1 month"
                        elif days_until_exp < 90:
                            exp_category = "1-3 months"
                        elif days_until_exp < 180:
                            exp_category = "3-6 months"
                        elif days_until_exp < 365:
                            exp_category = "6-12 months"
                        else:
                            exp_category = "> 1 year"
                    except:
                        pass
                
                if expiration_filter and expiration_filter != "all":
                    if exp_category != expiration_filter:
                        continue
                
                cleaned.append({
                    "ticker": m.get("conditionId", "")[:20],
                    "title": m.get("question", "Unknown"),
                    "yes_price": yes_price,
                    "volume": int(float(m.get("volume", 0) or 0)),
                    "status": "open",
                    "days_until_exp": days_until_exp,
                    "exp_category": exp_category,
                    "close_time": exp_str,
                    "source": "polymarket"
                })
            
            cleaned.sort(key=lambda x: x.get("days_until_exp") if x.get("days_until_exp") is not None else 9999)
            return cleaned
        return []
    except Exception as e:
        print(f"Polymarket API error: {e}")
        return []

# ============== STOCK DATA ==============
def get_stock_data(ticker="TSLA", days=30):
    """Get stock price and volatility"""
    try:
        stock = yf.Ticker(ticker)
        hist = stock.history(period=f"{days}d")
        
        if hist.empty:
            return {"error": "No data found"}
        
        current = hist['Close'].iloc[-1]
        start = hist['Close'].iloc[0]
        pct_change = ((current - start) / start) * 100
        
        return {
            "ticker": ticker,
            "current_price": round(current, 2),
            "pct_change_30d": round(pct_change, 2)
        }
    except Exception as e:
        return {"error": str(e)}

# ============== MUSK MOOD MODEL ==============
def musk_mood_prediction(baseline_per_day=37, days_in_month=31, events=0, stock_drops=0, crisis_mode=False):
    """Predict Elon's monthly tweet count"""
    base = days_in_month * baseline_per_day
    event_boost = events * 50
    stock_boost = stock_drops * 30
    
    prediction = base + event_boost + stock_boost
    
    if crisis_mode:
        prediction = int(prediction * 1.5)
    
    low = int(prediction * 0.9)
    high = int(prediction * 1.1)
    
    return {
        "prediction": prediction,
        "low": low,
        "high": high,
        "breakdown": {
            "base": base,
            "event_boost": event_boost,
            "stock_boost": stock_boost,
            "crisis_multiplier": 1.5 if crisis_mode else 1.0
        }
    }

# ============== EDGE CALCULATOR ==============
def calculate_edge(your_probability, market_price):
    """Calculate your edge vs the market"""
    edge = your_probability - market_price
    
    if edge > 15:
        signal = "STRONG BUY"
    elif edge > 5:
        signal = "BUY"
    elif edge < -15:
        signal = "STRONG SELL"
    elif edge < -5:
        signal = "SELL"
    else:
        signal = "HOLD"
    
    return {
        "your_probability": your_probability,
        "market_price": market_price,
        "edge": round(edge, 1),
        "signal": signal
    }

# ============== ROUTES ==============
@app.route("/")
def home():
    return render_template("index.html")

@app.route("/api/kalshi/markets")
def api_kalshi_markets():
    search = request.args.get("search", "")
    expiration = request.args.get("expiration", "all")
    markets = get_kalshi_markets(search if search else None, expiration if expiration else None)
    return jsonify({"markets": markets[:50]})

@app.route("/api/kalshi/market/<ticker>")
def api_kalshi_market(ticker):
    market = get_kalshi_market_price(ticker)
    return jsonify(market if market else {"error": "Not found"})

@app.route("/api/polymarket/markets")
def api_polymarket_markets():
    search = request.args.get("search", "")
    expiration = request.args.get("expiration", "all")
    markets = get_polymarket_markets(search if search else None, expiration if expiration else None)
    return jsonify({"markets": markets[:50]})

@app.route("/api/stock/<ticker>")
def api_stock(ticker):
    data = get_stock_data(ticker)
    return jsonify(data)

@app.route("/api/predict/musk", methods=["POST"])
def api_predict_musk():
    data = request.json or {}
    
    baseline = data.get("baseline", 37)
    days = data.get("days", 31)
    events = data.get("events", 0)
    stock_drops = data.get("stock_drops", 0)
    crisis = data.get("crisis", False)
    
    prediction = musk_mood_prediction(baseline, days, events, stock_drops, crisis)
    return jsonify(prediction)

@app.route("/api/edge", methods=["POST"])
def api_edge():
    data = request.json or {}
    
    your_prob = data.get("your_probability", 50)
    market_price = data.get("market_price", 50)
    
    edge = calculate_edge(your_prob, market_price)
    return jsonify(edge)

@app.route("/api/scrape/<username>")
def api_scrape_user(username):
    result = search_user_tweets(username, 100)
    return jsonify(result)

if __name__ == "__main__":
    app.run(debug=True, port=5000)