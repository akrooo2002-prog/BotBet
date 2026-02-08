import requests, time, json, os

ODDS_API_KEY = os.getenv("ODDS_API_KEY")
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("CHAT_ID")

CHECK_INTERVAL = 300  # 5 minutes

DROP_RESULT = 10   # % résultat
DROP_SCORE = 15    # % score exact

PRIORITY_BOOKS = ["pinnacle", "bet365"]
MIN_BOOKS_RESULT = 2

SPORTS = {
    "soccer": ["soccer_epl", "soccer_france_ligue_one"],
    "basket": ["basketball_nba"],
    "tennis": ["tennis_atp"],
    "hockey": ["icehockey_nhl"],
    "badminton": ["badminton_bwf"]
}

DATA_FILE = "odds.json"

def send(msg):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    requests.post(url, data={"chat_id": CHAT_ID, "text": msg})

def load():
    if not os.path.exists(DATA_FILE):
        return {}
    return json.load(open(DATA_FILE))

def save(data):
    json.dump(data, open(DATA_FILE, "w"))

def fetch_odds(sport, market):
    url = f"https://api.the-odds-api.com/v4/sports/{sport}/odds"
    params = {
        "apiKey": ODDS_API_KEY,
        "regions": "eu",
        "markets": market,
        "oddsFormat": "decimal"
    }
    return requests.get(url, params=params).json()

def process_result(sport):
    data = fetch_odds(sport, "h2h")
    stored = load()

    for match in data:
        match_name = f"{match['home_team']} vs {match['away_team']}"
        drops = {}

        for book in match["bookmakers"]:
            for market in book["markets"]:
                for outcome in market["outcomes"]:
                    k = f"{match['id']}-{outcome['name']}-{book['key']}-h2h"
                    new = outcome["price"]

                    if k in stored:
                        old = stored[k]
                        drop = ((old - new) / old) * 100
                        if drop >= DROP_RESULT:
                            drops.setdefault(outcome["name"], []).append(book["key"])

                    stored[k] = new

        for team, books in drops.items():
            if len(books) >= MIN_BOOKS_RESULT and any(b in PRIORITY_BOOKS for b in books):
                send(
                    f"🚨 RESULTAT — DROP CONFIRMÉ\n"
                    f"{match_name}\n"
                    f"Sélection: {team}\n"
                    f"Books: {', '.join(books)}\n"
                    f"Signal FORT"
                )

    save(stored)

def process_score_exact(sport):
    data = fetch_odds(sport, "correct_score")
    stored = load()

    for match in data:
        match_name = f"{match['home_team']} vs {match['away_team']}"

        for book in match["bookmakers"]:
            for market in book["markets"]:
                for outcome in market["outcomes"]:
                    score = outcome["name"]
                    k = f"{match['id']}-{score}-{book['key']}-cs"
                    new = outcome["price"]

                    if k in stored:
                        old = stored[k]
                        drop = ((old - new) / old) * 100

                        if drop >= DROP_SCORE:
                            send(
                                f"🎯 SCORE EXACT — DROP ANORMAL\n"
                                f"{match_name}\n"
                                f"Score: {score}\n"
                                f"Book: {book['key']}\n"
                                f"{old} → {new} (-{drop:.1f}%)\n"
                                f"⚠️ Signal RARE"
                            )

                    stored[k] = new

    save(stored)

while True:
    for sport, leagues in SPORTS.items():
        for league in leagues:
            process_result(league)
            if sport in ["soccer", "hockey"]:
                process_score_exact(league)

    time.sleep(CHECK_INTERVAL)