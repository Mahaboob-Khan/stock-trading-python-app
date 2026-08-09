import csv
import os

import requests

from dotenv import load_dotenv

load_dotenv()

POLYGON_API_KEY = os.getenv("POLYGON_API_KEY")

LIMIT = 1000

url = f'https://api.massive.com/v3/reference/tickers?market=stocks&active=true&order=asc&limit={LIMIT}&sort=ticker&apiKey={POLYGON_API_KEY}'

response = requests.get(url)

tickers = []

data = response.json()

for ticker in data['results']:
    tickers.append(ticker)

# while 'next_url' in data:
#     print('requesting next page.....' + data['next_url'])
#     url = data['next_url'] + f'&apiKey={POLYGON_API_KEY}'
#     response = requests.get(url)

#     data = response.json()
#     # print(data)
#     for ticker in data['results']:
#         tickers.append(ticker)


# print(len(tickers))

example_ticker = {
    'ticker': 'PIPR', 
    'name': 'Piper Sandler Companies', 
    'market': 'stocks', 
    'locale': 'us', 
    'primary_exchange': 'XNYS', 
    'type': 'CS', 
    'active': True, 
    'currency_name': 'usd', 
    'cik': '0001230245', 
    'composite_figi': 'BBG000FQXC75', 
    'share_class_figi': 'BBG001SGY6K8', 
    'last_updated_utc': '2026-08-08T06:10:22.783632904Z'
}

fieldnames = list(example_ticker.keys())

with open('tickers.csv', 'w', newline='', encoding='utf-8') as csvfile:
    writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
    writer.writeheader()
    for ticker in tickers:
        row = {key: ticker.get(key, '') for key in fieldnames}
        writer.writerow(row)

print(f'Wrote {len(tickers)} tickers to tickers.csv')