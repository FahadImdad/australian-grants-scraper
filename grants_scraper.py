#!/usr/bin/env python3
"""
GrantConnect Australia — grant scraper & exporter
==================================================

Pulls EVERY current Australian Government grant opportunity from GrantConnect's
official public data feed, filters them to the ones that fit a business by
keyword, and exports the matches to CSV (and optionally Google Sheets).

Why the RSS feed instead of scraping the website?
  GrantConnect (grants.gov.au) is an ASP.NET WebForms site with no HTML tables
  and a stateful search — brittle to scrape directly. The Department of Finance
  publishes the SAME data as a clean public XML feed:
      https://www.grants.gov.au/public_data/rss/rss.xml
  That feed is the government's intended machine-readable export, so reading it
  is reliable, complete, fast, and won't break when the site's markup changes.

Usage
-----
    # 1. Edit BUSINESS_KEYWORDS below to match the client's business/plan.
    # 2. Run:
    python grants_scraper.py                 # CSV only
    python grants_scraper.py --all           # don't filter; export every grant
    python grants_scraper.py --enrich        # also fetch close date / value / agency per grant
    python grants_scraper.py --sheet "<google-sheet-id>"   # also push to Google Sheets

Requirements
------------
    pip install requests
    # only if using --enrich:  pip install beautifulsoup4 lxml
    # only if using --sheet:   pip install gspread google-auth
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, asdict, field
from datetime import datetime, timezone

import requests

FEED_URL = "https://www.grants.gov.au/public_data/rss/rss.xml"
DETAIL_URL = "https://www.grants.gov.au/Go/Show?GoUuid={uuid}"

# GrantConnect rejects generic bot user-agents (403). Send standard browser
# headers so the public feed serves us the data it serves any browser.
BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "application/rss+xml, application/xml, text/xml, text/html;q=0.9, */*;q=0.8",
    "Accept-Language": "en-AU,en;q=0.9",
}

# ---------------------------------------------------------------------------
# EDIT THIS: keywords that describe the client's business / plan.
# A grant is kept if its title or description contains ANY of these (case-
# insensitive, word-boundary aware). Keep them broad but relevant.
# ---------------------------------------------------------------------------
BUSINESS_KEYWORDS = [
    "small business", "innovation", "technology", "digital", "startup",
    "manufacturing", "export", "research", "development", "sustainability",
    "energy", "regional", "training", "skills", "commercialisation",
]


@dataclass
class Grant:
    grant_id: str
    title: str
    description: str
    link: str
    uuid: str
    published: str
    # enrichment fields (filled only with --enrich)
    agency: str = ""
    close_date: str = ""
    grant_value: str = ""
    category: str = ""
    matched_keywords: list[str] = field(default_factory=list)


def fetch_feed(url: str = FEED_URL) -> bytes:
    """Download the GrantConnect RSS feed."""
    resp = requests.get(url, headers=BROWSER_HEADERS, timeout=30)
    resp.raise_for_status()
    return resp.content


def parse_feed(xml_bytes: bytes) -> list[Grant]:
    """Parse the RSS XML into a list of Grant objects."""
    root = ET.fromstring(xml_bytes)
    grants: list[Grant] = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        description = (item.findtext("description") or "").strip()
        published = (item.findtext("pubDate") or "").strip()

        # Title looks like "GO8474: Dorothea Mackellar Poetry Awards ..."
        grant_id = ""
        m = re.match(r"\s*([A-Z]{1,4}\d+)\s*:", title)
        if m:
            grant_id = m.group(1)

        # UUID is in the link: ...?GoUuid=<uuid>
        uuid = ""
        mu = re.search(r"GoUuid=([0-9a-fA-F-]+)", link)
        if mu:
            uuid = mu.group(1)

        grants.append(
            Grant(
                grant_id=grant_id,
                title=title,
                description=description,
                link=link,
                uuid=uuid,
                published=published,
            )
        )
    return grants


def keyword_filter(grants: list[Grant], keywords: list[str]) -> list[Grant]:
    """Keep grants whose title/description match any keyword. Records which matched."""
    patterns = [(kw, re.compile(r"\b" + re.escape(kw) + r"\b", re.I)) for kw in keywords]
    kept: list[Grant] = []
    for g in grants:
        haystack = f"{g.title}\n{g.description}"
        hits = [kw for kw, pat in patterns if pat.search(haystack)]
        if hits:
            g.matched_keywords = hits
            kept.append(g)
    return kept


def enrich(grants: list[Grant], delay: float = 1.0) -> None:
    """Fetch each grant's detail page to pull agency, close date, value, category.

    Polite: sequential with a delay. Only call when you need the extra columns.
    """
    try:
        from bs4 import BeautifulSoup
    except ImportError:
        print("  [enrich] beautifulsoup4 not installed — skipping enrichment.", file=sys.stderr)
        print("           pip install beautifulsoup4 lxml", file=sys.stderr)
        return

    label_map = {
        "agency": ["Agency", "Department"],
        "close_date": ["Close Date", "Closing Date", "Application Close"],
        "grant_value": ["Total Available", "Estimated Value", "Grant Value", "Total Amount"],
        "category": ["Category", "Grant Category"],
    }

    for i, g in enumerate(grants, 1):
        if not g.uuid:
            continue
        try:
            url = DETAIL_URL.format(uuid=g.uuid)
            resp = requests.get(url, headers=BROWSER_HEADERS, timeout=30)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "lxml")
            text_blocks = soup.get_text("\n", strip=True)
            for field_name, labels in label_map.items():
                for lbl in labels:
                    m = re.search(re.escape(lbl) + r"\s*[:\n]\s*(.+)", text_blocks, re.I)
                    if m:
                        setattr(g, field_name, m.group(1).strip()[:200])
                        break
        except Exception as e:  # noqa: BLE001
            print(f"  [enrich] {g.grant_id} failed: {e}", file=sys.stderr)
        if i % 10 == 0:
            print(f"  [enrich] {i}/{len(grants)} detail pages fetched...", file=sys.stderr)
        time.sleep(delay)


def write_csv(grants: list[Grant], path: str) -> None:
    """Write grants to a CSV file."""
    fields = [
        "grant_id", "title", "agency", "close_date", "grant_value",
        "category", "published", "matched_keywords", "description", "link",
    ]
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for g in grants:
            row = asdict(g)
            row["matched_keywords"] = ", ".join(g.matched_keywords)
            writer.writerow(row)


def push_to_sheet(grants: list[Grant], sheet_id: str, worksheet: str = "Grants") -> None:
    """Push grants to a Google Sheet. Requires gspread + a service-account key.

    Setup (one-time):
      1. pip install gspread google-auth
      2. Create a Google Cloud service account, download its JSON key as
         'service_account.json' next to this script.
      3. Share the target Google Sheet with the service account's email
         (found inside the JSON, looks like ...@...iam.gserviceaccount.com).
    """
    try:
        import gspread
        from google.oauth2.service_account import Credentials
    except ImportError:
        print("  [sheet] gspread not installed. pip install gspread google-auth", file=sys.stderr)
        return

    scopes = ["https://www.googleapis.com/auth/spreadsheets"]
    creds = Credentials.from_service_account_file("service_account.json", scopes=scopes)
    gc = gspread.authorize(creds)
    sh = gc.open_by_key(sheet_id)
    try:
        ws = sh.worksheet(worksheet)
        ws.clear()
    except gspread.WorksheetNotFound:
        ws = sh.add_worksheet(title=worksheet, rows=1000, cols=12)

    header = [
        "Grant ID", "Title", "Agency", "Close Date", "Value", "Category",
        "Published", "Matched Keywords", "Description", "Link",
    ]
    rows = [header]
    for g in grants:
        rows.append([
            g.grant_id, g.title, g.agency, g.close_date, g.grant_value,
            g.category, g.published, ", ".join(g.matched_keywords),
            g.description, g.link,
        ])
    ws.update(rows, value_input_option="RAW")
    print(f"  [sheet] pushed {len(grants)} grants to sheet {sheet_id} / {worksheet}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Scrape Australian grants from GrantConnect.")
    ap.add_argument("--all", action="store_true", help="export every grant (no keyword filter)")
    ap.add_argument("--enrich", action="store_true", help="fetch detail pages for agency/close/value")
    ap.add_argument("--sheet", metavar="SHEET_ID", help="also push results to this Google Sheet")
    ap.add_argument("--out", default="australian_grants.csv", help="CSV output path")
    args = ap.parse_args()

    print(f"Fetching GrantConnect feed: {FEED_URL}")
    grants = parse_feed(fetch_feed())
    print(f"  -> {len(grants)} current grant opportunities found.")

    if args.all:
        selected = grants
        print("  -> exporting ALL grants (no filter).")
    else:
        selected = keyword_filter(grants, BUSINESS_KEYWORDS)
        print(f"  -> {len(selected)} match business keywords: {', '.join(BUSINESS_KEYWORDS[:6])}...")

    if args.enrich:
        print(f"Enriching {len(selected)} grants with detail-page data (be patient)...")
        enrich(selected)

    write_csv(selected, args.out)
    print(f"  -> wrote {len(selected)} rows to {args.out}")

    if args.sheet:
        push_to_sheet(selected, args.sheet)

    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    print(f"Done at {stamp}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
