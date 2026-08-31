"""
ingest.py
---------
This is STEP 1 of our data pipeline: INGESTION.

The job of this script is simple and narrow on purpose:
    1. Call a real financial API (Alpha Vantage)
    2. Save WHATEVER it gives us, exactly as-is, to a file

We do NOT clean, filter, or reshape the data here. That happens later,
in transform.py. This separation is a real data engineering principle
called "raw landing zone" — you always keep an untouched copy of what
the source actually sent you, because:
    - If your cleaning logic has a bug, you can re-run it against the
      raw data without calling the API again (APIs cost money/have
      rate limits — Alpha Vantage's free tier is only 25 calls/day!)
    - If the API changes its format, you have historical proof of
      what it used to look like.

Run this file with:  python ingest.py
"""

import os
import json
import requests
from datetime import datetime
from dotenv import load_dotenv  # reads variables from a .env file

# ---------------------------------------------------------------------
# STEP 1: Load our secret API key from the .env file (NOT hardcoded).
# ---------------------------------------------------------------------
# This line reads the .env file in this folder and loads its contents
# into "environment variables" that Python can read with os.getenv().
load_dotenv()

API_KEY = os.getenv("ALPHA_VANTAGE_API_KEY")

if not API_KEY:
    # Fail loudly and early if the key is missing, instead of getting a
    # confusing error later. This is called a "guard clause."
    raise ValueError(
        "No API key found! Copy .env.example to .env and add your real key."
    )

# ---------------------------------------------------------------------
# STEP 2: Decide what stock symbol(s) we want to track.
# ---------------------------------------------------------------------
# Start with just one symbol to keep things simple. You can expand this
# list later once the pipeline works end-to-end.
SYMBOLS = ["IBM"]  # IBM is a good starting example — Alpha Vantage's
                    # own docs use it, so it's reliably available.

# ---------------------------------------------------------------------
# STEP 3: Build the folder where raw files will be saved.
# ---------------------------------------------------------------------
RAW_DATA_FOLDER = "raw"
os.makedirs(RAW_DATA_FOLDER, exist_ok=True)  # exist_ok=True means:
                                              # "don't error if it already exists"


def fetch_daily_stock_data(symbol: str) -> dict:
    """
    Calls the Alpha Vantage API for one stock symbol and returns the
    raw JSON response as a Python dictionary.

    We use the "TIME_SERIES_DAILY" endpoint, which gives us daily
    open/high/low/close/volume data for a stock.
    """
    url = "https://www.alphavantage.co/query"

    # These are the parameters the API expects — check Alpha Vantage's
    # docs if you want to try a different endpoint later.
    params = {
        "function": "TIME_SERIES_DAILY",
        "symbol": symbol,
        "apikey": API_KEY,
        "outputsize": "compact",  # "compact" = last 100 days (saves your rate limit)
    }

    print(f"Fetching data for {symbol}...")
    response = requests.get(url, params=params, timeout=10)

    # This raises an error automatically if the API returns a bad status
    # code (like 404 or 500), instead of silently continuing with junk.
    response.raise_for_status()

    return response.json()


def save_raw_response(symbol: str, data: dict) -> str:
    """
    Saves the raw API response to a timestamped JSON file.

    Why timestamped? Because every time we run this script, we want a
    NEW file, not to overwrite the last one. This builds up a history
    of raw pulls over time — which is exactly what you want for a
    portfolio project (it proves the pipeline ran repeatedly).
    """
    timestamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    filename = f"{RAW_DATA_FOLDER}/{symbol}_{timestamp}.json"

    with open(filename, "w") as f:
        json.dump(data, f, indent=2)  # indent=2 makes it human-readable

    print(f"Saved raw data to {filename}")
    return filename


def main():
    """
    This is the "entry point" — the function that actually runs when
    you execute `python ingest.py`. Keeping this separate from the
    functions above makes the code easier to test and reuse later
    (for example, when we call this from an orchestrator in Phase 2).
    """
    for symbol in SYMBOLS:
        try:
            data = fetch_daily_stock_data(symbol)

            # Alpha Vantage doesn't always return an error status code
            # even when something's wrong — sometimes it returns a
            # 200 OK with an error message INSIDE the JSON. This is a
            # classic real-world API quirk. We check for it here.
            if "Error Message" in data:
                print(f"API returned an error for {symbol}: {data['Error Message']}")
                continue

            if "Note" in data:
                # This usually means we hit the rate limit.
                print(f"API rate limit warning for {symbol}: {data['Note']}")
                continue

            save_raw_response(symbol, data)

        except requests.exceptions.RequestException as e:
            # Catching network-level errors (timeout, connection refused,
            # etc.) so one bad request doesn't crash the whole script.
            print(f"Network error fetching {symbol}: {e}")


# This line means: "only run main() if this file is executed directly,
# not if it's imported by another script." It's a Python convention
# you'll see everywhere.
if __name__ == "__main__":
    main()
