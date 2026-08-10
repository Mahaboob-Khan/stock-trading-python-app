import csv
import os
import requests
import snowflake.connector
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

    if not tickers:
        print('No tickers fetched; exiting')
        return

    fieldnames = list(tickers[0].keys())

    # COUNTER criteria to limit the number of API calls to avoid hitting the rate limit. Adjust as needed.
    while 'next_url' in data and COUNTER < 5:
        print('requesting next page.....' + data['next_url'])
        url = data['next_url'] + f'&apiKey={POLYGON_API_KEY}'
        response = requests.get(url)
        COUNTER += 1

        data = response.json()
        for ticker in data['results']:
            tickers.append(ticker)

    load_to_snowflake(tickers, fieldnames)

    print(f'Loaded {len(tickers)} tickers to Snowflake')


def load_to_snowflake(tickers, fieldnames):
    """Create table if needed and insert the fetched tickers into Snowflake.

    All columns are created as VARCHAR to preserve incoming values.
    """
    conn = snowflake.connector.connect(
        user=os.getenv("SNOWFLAKE_USER"),
        password=os.getenv("SNOWFLAKE_PASSWORD"),
        account=os.getenv("SNOWFLAKE_ACCOUNT"),
        warehouse=os.getenv("SNOWFLAKE_WAREHOUSE"),
        database=os.getenv("SNOWFLAKE_DATABASE"),
        schema=os.getenv("SNOWFLAKE_SCHEMA"),
        role=os.getenv("SNOWFLAKE_ROLE")
    )

    cur = conn.cursor()
    try:
        # create table with VARCHAR columns based on fetched keys
        cols_sql = ",\n        ".join([f'{col} VARCHAR' for col in fieldnames])
        create_sql = f'CREATE TABLE IF NOT EXISTS STOCK_TICKERS (\n        {cols_sql}\n    )'
        cur.execute(create_sql)

        # prepare insert statement
        columns = ", ".join([f'{col}' for col in fieldnames])
        placeholders = ", ".join(['%s'] * len(fieldnames))
        insert_sql = f'INSERT INTO STOCK_TICKERS ({columns}) VALUES ({placeholders})'

        # build rows (convert non-string simple types to string)
        rows = []
        for t in tickers:
            row = []
            for col in fieldnames:
                val = t.get(col)
                if isinstance(val, bool):
                    row.append(str(val))
                elif val is None:
                    row.append(None)
                else:
                    row.append(str(val))
            rows.append(tuple(row))

        # execute in batches to avoid huge single queries
        BATCH_SIZE = 1000
        for i in range(0, len(rows), BATCH_SIZE):
            batch = rows[i:i+BATCH_SIZE]
            cur.executemany(insert_sql, batch)

        conn.commit()
    except Exception as e:
        print('Error loading to Snowflake:', e)
        raise
    finally:
        cur.close()
        conn.close()


if __name__ == "__main__":
    run_stock_job()