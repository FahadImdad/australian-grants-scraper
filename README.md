# Australian Grants Scraper

A Python automation that pulls **every current Australian Government grant** from the
official [GrantConnect](https://www.grants.gov.au) data feed, filters them to the ones
that fit a business by keyword, and exports a clean, structured list to **CSV and
Google Sheets**.

Built for businesses that need to track relevant grant opportunities without manually
checking government portals.

![preview](docs/preview.png)

## Why this approach

GrantConnect is an ASP.NET WebForms site with no HTML tables and a stateful search,
which is brittle to scrape directly. The Department of Finance publishes the same data
as a clean public XML feed:

```
https://www.grants.gov.au/public_data/rss/rss.xml
```

This feed is the government's intended machine-readable export, so reading it is
reliable, complete, fast, and won't break when the site's markup changes.

## Features

- Pulls **all current grant opportunities** from the official feed (133+ live)
- **Keyword filtering** to match grants to a specific business or plan
- Clean export to **CSV** and **Google Sheets**
- Optional **detail-page enrichment** (agency, close date, value, category)
- Can run on a **schedule** to keep a sheet continuously up to date

## Quick start

```bash
pip install requests

# 1. Edit BUSINESS_KEYWORDS in grants_scraper.py to match your business.
# 2. Run:
python grants_scraper.py                    # CSV only
python grants_scraper.py --all              # export every grant (no filter)
python grants_scraper.py --enrich           # add agency / close date / value
python grants_scraper.py --sheet "<id>"     # also push to a Google Sheet
```

## Output columns

| Column | Description |
|---|---|
| `grant_id` | Official grant ID (e.g. GO8474) |
| `title` | Grant opportunity title |
| `agency` | Issuing agency (with `--enrich`) |
| `close_date` | Application close date (with `--enrich`) |
| `grant_value` | Total available / estimated value (with `--enrich`) |
| `published` | Date the grant was published |
| `matched_keywords` | Which business keywords matched |
| `description` | Grant description |
| `link` | Direct link to the grant page |

## Google Sheets setup (optional)

```bash
pip install gspread google-auth
```

1. Create a Google Cloud service account and download its key as `service_account.json`.
2. Share the target Google Sheet with the service account's email.
3. Run with `--sheet "<your-sheet-id>"`.

## Tech

Python · requests · GrantConnect public data feed · Google Sheets API (gspread) ·
BeautifulSoup (enrichment)

## License

MIT
