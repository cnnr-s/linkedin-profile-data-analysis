# LinkedIn Analytics Dashboard

An end-to-end pipeline that turns LinkedIn's creator analytics export into a weekly Power BI dashboard for a marketing team.

**Flow:** LinkedIn export (.xlsx) → `pipeline.py` (pandas cleaning) → MySQL → SQL views → CSV → Power BI

## Dashboard
![Power BI dashboard overview: KPI cards, daily impressions, new followers by month](docs/dashboard-overview.png)

![Recent posts table with per-post engagement rate](docs/dashboard-recent-posts.png)

*Screenshots use dummy data.*

## What it does
- **Cleans a messy Excel export** with pandas: multi-row headers, title rows, text dates, percentages like `'< 1%'`, and durations like `'17m 1s'`.
- **Loads into MySQL with upserts** (`INSERT ... ON DUPLICATE KEY UPDATE`), so re-running overlapping weekly and yearly exports never duplicates rows and always keeps LinkedIn's latest revised numbers.
- **Builds post history over time.** LinkedIn only exports the most recent posts, so each post is stored per snapshot date (composite key `post_url + snapshot_date`), and a view picks each post's latest snapshot.
- **Calculates KPIs in SQL views** (divide-by-zero-safe engagement rate, total engagements per post), exported to CSV for Power BI.
- **Power BI report** with DAX measures: totals, engagement rate, month-over-month change (time intelligence), and current follower count.

## Files
| File | What it is |
|---|---|
| `pipeline.py` | The script: read → clean → validate (`assert` checks) → load to MySQL → export views to CSV |
| `schema.sql` | MySQL tables (`daily`, `posts`), views (`v_daily`, `v_posts_latest`) and practice queries |
| `requirements.txt` | Python packages |

Export data, the database contents, CSV outputs and the Power BI file are not included, as they contain private analytics data.

## KPIs
| KPI | Formula |
|---|---|
| Impressions | SUM(impressions) |
| Engagements | SUM(engagements) |
| Engagement rate | SUM(engagements) / SUM(impressions) |
| Impressions MoM % | (this month − last month) / last month |
| Followers gained | SUM(new_followers) |
| Total followers | latest value from the export |
| Post engagement | reactions + comments + reposts |
| Post engagement rate | post engagement / post impressions |

## Run it
1. Create the database: run `schema.sql` in MySQL 8.0.
2. Install packages: `pip install -r requirements.txt`
3. Download your creator analytics export from LinkedIn into `data/raw/`. The filename ends in `_<start-date>_<end-date>.xlsx`, which the script uses for the snapshot date.
4. Run: `python pipeline.py "data/raw/<export>.xlsx"` (it asks for the MySQL password).
5. Point Power BI at `output/v_daily.csv` and `output/v_posts_latest.csv`, then Refresh.

## Tools
Python (pandas) · MySQL 8.0 · Power BI (DAX) · VS Code
