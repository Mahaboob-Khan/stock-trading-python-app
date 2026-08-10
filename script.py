import csv
import os
import requests
from dotenv import load_dotenv

load_dotenv()

POLYGON_API_KEY = os.getenv("POLYGON_API_KEY")
LIMIT = 1000

def run_stock_job():
    url = f'https://api.massive.com/v3/reference/tickers?market=stocks&active=true&order=asc&limit={LIMIT}&sort=ticker&apiKey={POLYGON_API_KEY}'
    response = requests.get(url)
    tickers = []
    COUNTER = 1

    data = response.json()
    for ticker in data['results']:
        tickers.append(ticker)

    fieldnames = list(tickers[0].keys())

    # COUNTER criteria to limit the number of API calls to avoid hitting the rate limit. Adjust as needed.
    while 'next_url' in data and COUNTER < 5:
        print('requesting next page.....' + data['next_url'])
        url = data['next_url'] + f'&apiKey={POLYGON_API_KEY}'
        response = requests.get(url)
        COUNTER += 1

        data = response.json()
        # print(data)
        for ticker in data['results']:
            tickers.append(ticker)


    with open('tickers.csv', 'w', newline='', encoding='utf-8') as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        for ticker in tickers:
            row = {key: ticker.get(key, '') for key in fieldnames}
            writer.writerow(row)

    print(f'Wrote {len(tickers)} tickers to tickers.csv')


if __name__ == "__main__":
    run_stock_job()