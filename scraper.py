import requests
from datetime import datetime, timedelta

# Your X API Bearer Token
BEARER_TOKEN = "AAAAAAAAAAAAAAAAAAAAACOR6QEAAAAAEtVmdLuLbEylGD7oY4dQg%2BxHSD8%3DR71dG8Uzmx1EWl5wCrDKavtjwZWMFkVU3HJnMBZthWTPbbLGh2"

def search_user_tweets(username, max_results=100):
    """Search for recent tweets from a user via X API"""
    
    url = "https://api.twitter.com/2/tweets/search/recent"
    headers = {"Authorization": f"Bearer {BEARER_TOKEN}"}
    
    query = f"from:{username}"
    params = {
        "query": query,
        "max_results": min(max_results, 100),
        "tweet.fields": "created_at,public_metrics"
    }
    
    try:
        response = requests.get(url, headers=headers, params=params)
        
        if response.status_code == 429:
            return {"success": False, "error": "Rate limited - wait 15 minutes"}
        
        if response.status_code != 200:
            return {"success": False, "error": f"API Error: {response.status_code}"}
        
        data = response.json()
        tweets = data.get("data", [])
        
        if not tweets:
            return {"success": False, "error": "No tweets found"}
        
        tweet_count = len(tweets)
        
        dates = [t.get("created_at", "")[:10] for t in tweets]
        if dates:
            first_date = min(dates)
            last_date = max(dates)
        else:
            first_date = last_date = datetime.now().strftime("%Y-%m-%d")
        
        try:
            d1 = datetime.strptime(first_date, "%Y-%m-%d")
            d2 = datetime.strptime(last_date, "%Y-%m-%d")
            days_spanned = max((d2 - d1).days, 1)
        except:
            days_spanned = 1
        
        avg_per_day = round(tweet_count / days_spanned, 1)
        
        return {
            "success": True,
            "username": username,
            "tweet_count": tweet_count,
            "days_spanned": days_spanned,
            "first_date": first_date,
            "last_date": last_date,
            "avg_per_day": avg_per_day,
            "projected_monthly": round(avg_per_day * 31)
        }
        
    except Exception as e:
        return {"success": False, "error": str(e)}

def get_elon_stats():
    return search_user_tweets("elonmusk", 100)

def get_trump_stats():
    return search_user_tweets("realDonaldTrump", 100)

if __name__ == "__main__":
    print("Testing Elon tweet search...")
    result = get_elon_stats()
    print(result)
