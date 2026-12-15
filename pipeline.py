"""LinkedIn export -> clean tables -> MySQL -> CSVs for Power BI.

Run:  .venv\\Scripts\\python pipeline.py "data/raw/<export>.xlsx"

"""
import sys
from pathlib import Path
import re
from getpass import getpass
import pandas as pd
import mysql.connector


def read_export(path):
    return pd.read_excel(path, sheet_name=None, header=None, dtype=str)

# Turn the raw ENGAGEMENT sheet into date, impressions, engagements
def clean_engagement(raw):
    engagement = raw.iloc[1:].copy()
    engagement.columns = [r.lower().strip() for r in raw.iloc[0]]
    engagement = engagement.reset_index(drop=True)
    engagement['date'] = pd.to_datetime(engagement['date'], format = '%m/%d/%Y')
    engagement[['engagements', 'impressions']] = engagement[['engagements', 'impressions']].astype('int64')

    return engagement

# Skip the title and blank rows of the FOLLOWERS sheet, return a date + new_followers DataFrame
def clean_followers(raw):    
    followers = raw.iloc[3:].copy()
    followers.columns = [f.lower().strip().replace(' ','_') for f in raw.iloc[2]]
    followers = followers.reset_index(drop=True)
    followers['date'] = pd.to_datetime(followers['date'], format = '%m/%d/%Y')
    followers['new_followers'] = followers['new_followers'].astype('int64')

    total_followers = int(raw.iloc[0, 1])

    return followers, total_followers

# Merge engagement and followers on date and add total followers, filled only to the export's last date.
def build_daily(engagement, followers, total_followers):
    df = pd.merge(engagement, followers, on = 'date', how = 'left')
    df['total_followers'] = pd.NA
    df.loc[df['date'].idxmax(), 'total_followers'] = total_followers
    df['total_followers'] = df['total_followers'].astype('Int64')

    return df

# Turn the percentage strings into a decimal
def parse_pct(text):
    if not isinstance(text, str):
        return None
    m = re.fullmatch(r'(\d+(\.\d+)?)%', text.strip())
    if m is None:
        return None
    return float(m.group(1)) / 100

# Turn a time duration string into total seconds
def parse_duration(text):
    t = pd.to_timedelta(text)
    if pd.isna(t) is True:
        return None
    t = int(t.total_seconds())

    return t

# Pull the export's end date out of the filename
def snapshot_date(path):
    snap = Path(path).stem
    snap = snap.split('_')[-1]
    snap = pd.to_datetime(snap, format = '%Y-%m-%d').date()

    return snap

# Clean the MOST RECENT POSTS sheet
def clean_posts(raw, snap_date):
    df = raw.iloc[1:].copy()
    df.columns = [p.strip().lower().replace(' ', '_').replace('(','').replace(')', '').replace('-','_') for p in raw.iloc[0]]
    df = df.reset_index(drop=True)

    df['post_publish_date'] = pd.to_datetime(df['post_publish_date'], format = '%m/%d/%Y')
    df['post_type'] = df['post_type'].str.lower()

    df['impressions_in_network'] = df['impressions_in_network'].map(lambda x: parse_pct(x))
    df['impressions_out_of_network'] = df['impressions_out_of_network'].map(lambda x: parse_pct(x))
    df['watch_time'] = df['watch_time'].map(lambda x: parse_duration(x))
    df['avg_watch_time'] = df['avg_watch_time'].map(lambda x: parse_duration(x))

    str_columns = df[[c for c in df.columns if df[c].dtype =='str' and c not in ['post_url', 'post_type']]].columns.tolist()
    for column in str_columns:
        df[column] = pd.to_numeric(df[column])

    df['snapshot_date'] = snap_date


    return df


# ---- Loading (3.2.2) --------------------------------------------------------
def connect():
    return mysql.connector.connect(
        host='localhost',
        user='root',
        password=getpass('MySQL root password: '),
        database='linkedin_analytics',
    )

# Turn a DataFrame into plain Python tuples MySQL understands: dates as date, blanks as None
def to_rows(df):
    df = df.copy()
    for c in df.select_dtypes('datetime').columns:
        df[c] = df[c].dt.date
    return [tuple(None if pd.isna(v) else v for v in row)
            for row in df.astype(object).itertuples(index=False)]

# Insert new rows, overwrite existing ones
def upsert(conn, table, df, keys):
    cols = df.columns.tolist()
    col_list = ', '.join(f'`{c}`' for c in cols)
    placeholders = ', '.join(['%s'] * len(cols))
    updates = ', '.join(f'`{c}` = new.`{c}`' for c in cols if c not in keys)
    sql = (f'INSERT INTO `{table}` ({col_list}) VALUES ({placeholders}) AS new '
           f'ON DUPLICATE KEY UPDATE {updates}')
    cur = conn.cursor()
    cur.executemany(sql, to_rows(df))
    conn.commit()
    cur.close()

def load(daily, posts):
    conn = connect()
    upsert(conn, 'daily', daily, keys=['date'])
    upsert(conn, 'posts', posts, keys=['post_url', 'snapshot_date'])
    cur = conn.cursor()
    for table in ['daily', 'posts']:
        cur.execute(f'SELECT COUNT(*) FROM `{table}`')
        print(f'{table}: {cur.fetchone()[0]} rows in MySQL')
    cur.close()
    export_views(conn)
    conn.close()


# ---- CSV export (3.3.4) -----------------------------------------------------
OUTPUT_DIR = Path(__file__).parent / 'output'

# Write each view to output/<view>.csv for Power BI
def export_views(conn):
    OUTPUT_DIR.mkdir(exist_ok=True)
    cur = conn.cursor()
    for view in ['v_daily', 'v_posts_latest']:
        cur.execute(f'SELECT * FROM `{view}`')
        df = pd.DataFrame(cur.fetchall(), columns=cur.column_names)

        cur.execute(f'SELECT COUNT(*) FROM `{view}`')
        assert len(df) == cur.fetchone()[0]

        path = OUTPUT_DIR / f'{view}.csv'
        df.to_csv(path, index=False)
        print(f'{view}: {len(df)} rows -> {path}')
    cur.close()


# Assert added to stop the run if formatting is wrong
def main(path):
    sheets = read_export(path)

    engagement = clean_engagement(sheets['ENGAGEMENT'])
    followers, total_followers = clean_followers(sheets['FOLLOWERS'])
    daily = build_daily(engagement = engagement, followers = followers, total_followers = total_followers)
    snap_date = snapshot_date(path)
    posts = clean_posts(sheets['MOST RECENT POSTS'], snap_date)

    
    start_date = pd.to_datetime(Path(path).stem.split('_')[-2], format = '%Y-%m-%d').date()
    expected_days = (snap_date - start_date).days +1
    assert len(daily) == expected_days
    assert daily.columns.tolist() == ['date', 'impressions', 'engagements', 'new_followers', 'total_followers']
    assert daily['date'].nunique() == len(daily)
    assert len(daily['total_followers'].dropna()) == 1
    assert all(daily[['impressions', 'engagements','new_followers']].dtypes == 'int64')
    assert len(posts) == 3
    text_cols = [s for s in posts.columns if posts[s].dtype == 'str']
    assert text_cols == ['post_url', 'post_type']
    assert parse_pct('7%') == 0.07
    assert parse_pct('93%') == 0.93
    assert parse_pct('< 1%') is None
    assert parse_pct('') is None
    assert parse_duration('17m 1s') == 1021
    assert parse_duration('10s') == 10
    assert parse_duration('1h 2m 3s') == 3723
    assert parse_duration('') is None

    load(daily, posts)

    return daily, posts


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit('Usage: python pipeline.py "data/raw/<export>.xlsx"')
    main(Path(sys.argv[1]))
