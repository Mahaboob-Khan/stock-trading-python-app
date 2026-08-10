import csv
import os
import requests
import snowflake.connector
import tempfile
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

POLYGON_API_KEY = os.getenv("POLYGON_API_KEY")
LIMIT = 1000


def run_stock_job_stg():
    url = f'https://api.massive.com/v3/reference/tickers?market=stocks&active=true&order=asc&limit={LIMIT}&sort=ticker&apiKey={POLYGON_API_KEY}'
    response = requests.get(url)
    tickers = []
    COUNTER = 1

    data = response.json()
    DS = datetime.now().strftime("%Y-%m-%d")
    for ticker in data['results']:
        ticker['DS'] = DS
        tickers.append(ticker)

    if not tickers:
        print('No tickers fetched; exiting')
        return

    fieldnames = list(tickers[0].keys())

    # page through a few pages to avoid rate limits
    while 'next_url' in data and COUNTER < 5:
        print('requesting next page.....' + data['next_url'])
        url = data['next_url'] + f'&apiKey={POLYGON_API_KEY}'
        response = requests.get(url)
        COUNTER += 1

        data = response.json()
        for ticker in data['results']:
            ticker['DS'] = DS
            tickers.append(ticker)

    # write to a temporary CSV file
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix='.csv')
    try:
        with open(tmp.name, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames, extrasaction='ignore')
            writer.writeheader()
            for t in tickers:
                row = {k: ('' if t.get(k) is None else str(t.get(k))) for k in fieldnames}
                writer.writerow(row)

        print(f'Wrote CSV to {tmp.name}')

        load_to_snowflake_stage(tmp.name, fieldnames)

    finally:
        try:
            os.remove(tmp.name)
        except Exception:
            pass

    print(f'Staged and loaded {len(tickers)} tickers to Snowflake')


def load_to_snowflake_stage(csv_path, fieldnames):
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
        # create table if needed
        cols_sql = ",\n        ".join([f'{col} VARCHAR' for col in fieldnames])
        create_sql = f'CREATE TABLE IF NOT EXISTS STOCK_TICKERS (\n        {cols_sql}\n    )'
        cur.execute(create_sql)

        # PUT the file into the table stage (table-stage @%STOCK_TICKERS)
        # Use forward slashes for the file URI
        file_uri = 'file://' + os.path.abspath(csv_path).replace('\\', '/')
        put_sql = f"PUT '{file_uri}' @%STOCK_TICKERS AUTO_COMPRESS=TRUE OVERWRITE=TRUE"
        print('Uploading file to table stage...')
        cur.execute(put_sql)

        filename = os.path.basename(csv_path)

        # COPY INTO the table from the staged file
        copy_sql = (
            f"COPY INTO STOCK_TICKERS FROM @%STOCK_TICKERS/{filename} "
            "FILE_FORMAT=(TYPE=CSV FIELD_DELIMITER=',' SKIP_HEADER=1 NULL_IF=('') FIELD_OPTIONALLY_ENCLOSED_BY='\"') "
            "ON_ERROR='ABORT_STATEMENT'"
        )
        print('Running COPY INTO...')
        cur.execute(copy_sql)

        # optional: remove file from stage
        try:
            cur.execute(f"REMOVE @%STOCK_TICKERS/{filename}")
        except Exception:
            pass

        conn.commit()
    finally:
        cur.close()
        conn.close()


if __name__ == '__main__':
    run_stock_job_stg()
