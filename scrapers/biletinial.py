"""Biletinial — Ankara kategori sayfaları (HTML kartları)."""
from __future__ import annotations

import re
import time
from datetime import date

from selectolax.lexbor import LexborHTMLParser

from scrapers.base import Event, client

SOURCE = "biletinial"
BASE = "https://biletinial.com"
# biletinial kategori yolu -> bizim kategori
PAGES = {
    "tiyatro": "tiyatro",
    "muzik": "konser",
    "opera-bale": "opera-bale",
    "sinema": "sinema",
    "etkinlik": "diger",
}

MONTHS = {
    "ocak": 1, "şubat": 2, "mart": 3, "nisan": 4, "mayıs": 5, "haziran": 6,
    "temmuz": 7, "ağustos": 8, "eylül": 9, "ekim": 10, "kasım": 11, "aralık": 12,
}
_DATE_RE = re.compile(r"(\d{1,2})(?:[,\s]+\d{1,2})*\s+(" + "|".join(MONTHS) + r")(?:\s+(\d{4}))?", re.I)


def first_date(text: str, today: date | None = None) -> str:
    """'16, 17 Aralık, 18 Ocak 2027' -> '2026-12-16'. Yıl yoksa en yakın gelecek tarih alınır."""
    today = today or date.today()
    m = _DATE_RE.search(text)
    if not m:
        return ""
    day, month = int(m.group(1)), MONTHS[m.group(2).lower().replace("i̇", "i")]
    year = int(m.group(3)) if m.group(3) else today.year
    try:
        d = date(year, month, day)
    except ValueError:
        return ""
    if not m.group(3) and d < today.replace(day=1):
        d = d.replace(year=year + 1)
    return d.isoformat()


def parse(html: str, category: str) -> list[Event]:
    events = []
    for card in LexborHTMLParser(html).css("li.hpv2-event-card"):
        link = card.css_first("h3 a")
        if link is None:
            continue
        metas = [m.text(separator=" ", strip=True) for m in card.css(".hpv2-event-card__meta")]
        venue = card.css_first("address")
        venue_text = venue.text(strip=True) if venue else ""
        date_text = next((m for m in metas if m != venue_text and _DATE_RE.search(m)), "")
        price = re.search(r"₺\s?[\d.,]+", card.text())
        img = card.css_first("img")
        events.append(
            Event(
                source=SOURCE,
                title=link.text(strip=True),
                category=category,
                url=BASE + link.attributes.get("href", ""),
                venue=venue_text,
                start=first_date(date_text),
                date_text=date_text,
                price_text=price.group(0) if price else "",
                image_url=img.attributes.get("src", "") if img else "",
            )
        )
    return events


def fetch() -> list[Event]:
    events: list[Event] = []
    with client() as c:
        for path, category in PAGES.items():
            r = c.get(f"{BASE}/tr-tr/{path}/ankara")
            if r.status_code == 200 and "aspxerrorpath" not in str(r.url):
                events.extend(parse(r.text, category))
            time.sleep(1)  # nazik tarama
    return events


if __name__ == "__main__":
    from scrapers import cli

    cli(fetch)
