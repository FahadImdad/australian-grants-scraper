#!/usr/bin/env python3
"""Generate a clean portfolio preview image from the grant data."""
import csv
from PIL import Image, ImageDraw, ImageFont

W, H = 1400, 900
BG = (15, 23, 42)        # slate-900
CARD = (30, 41, 59)      # slate-800
ACCENT = (56, 189, 248)  # sky-400
GREEN = (74, 222, 128)   # green-400
TEXT = (226, 232, 240)   # slate-200
MUTE = (148, 163, 184)   # slate-400
ROW_ALT = (24, 33, 52)


def font(size, bold=False):
    names = (["arialbd.ttf", "Arial Bold.ttf"] if bold else ["arial.ttf", "Arial.ttf"])
    for n in names:
        try:
            return ImageFont.truetype(n, size)
        except Exception:
            continue
    return ImageFont.load_default()


def main():
    rows = list(csv.DictReader(open("SAMPLE_australian_grants.csv", encoding="utf-8-sig")))[:9]

    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    # Header
    d.text((50, 40), "Australian Grants Scraper", font=font(46, True), fill=TEXT)
    d.text((52, 100), "Live data from the official GrantConnect government feed  →  Google Sheets",
            font=font(22), fill=MUTE)

    # Stat cards
    stats = [("133", "Grants found", ACCENT), ("72", "Business matches", GREEN),
             ("< 5s", "Run time", ACCENT), ("Auto", "Refresh schedule", GREEN)]
    cx, cy, cw, ch, gap = 50, 160, 312, 110, 20
    for i, (big, small, col) in enumerate(stats):
        x = cx + i * (cw + gap)
        d.rounded_rectangle([x, cy, x + cw, cy + ch], radius=14, fill=CARD)
        d.text((x + 24, cy + 18), big, font=font(40, True), fill=col)
        d.text((x + 24, cy + 70), small, font=font(20), fill=MUTE)

    # Table card
    tx, ty, tw, th = 50, 310, W - 100, H - 360
    d.rounded_rectangle([tx, ty, tx + tw, ty + th], radius=16, fill=CARD)

    cols = [("Grant ID", 90), ("Title", 720), ("Relevant To", 480)]
    colx = [tx + 30]
    for _, w in cols[:-1]:
        colx.append(colx[-1] + w)

    # header row
    hy = ty + 24
    for (name, _), x in zip(cols, colx):
        d.text((x, hy), name.upper(), font=font(18, True), fill=ACCENT)
    d.line([tx + 20, hy + 38, tx + tw - 20, hy + 38], fill=(51, 65, 85), width=2)

    ry = hy + 54
    rh = 56
    for idx, r in enumerate(rows):
        if idx % 2 == 1:
            d.rounded_rectangle([tx + 12, ry - 6, tx + tw - 12, ry + rh - 12], radius=8, fill=ROW_ALT)
        gid = r["Grant ID"]
        title = r["Title"].split(":", 1)[-1].strip()
        if len(title) > 58:
            title = title[:57] + "…"
        rel = r["Relevant To"]
        if len(rel) > 36:
            rel = rel[:35] + "…"
        d.text((colx[0], ry), gid, font=font(20, True), fill=GREEN)
        d.text((colx[1], ry), title, font=font(20), fill=TEXT)
        d.text((colx[2], ry), rel, font=font(18), fill=MUTE)
        ry += rh

    # footer
    d.text((50, H - 42), "Python  •  GrantConnect API  •  Google Sheets API  •  Keyword Filtering",
            font=font(20), fill=MUTE)

    img.save("portfolio_grants_preview.png")
    print("Saved portfolio_grants_preview.png", img.size)


if __name__ == "__main__":
    main()
