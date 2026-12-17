"""Ankara Devlet Opera ve Balesi (JSON API, sayfalı)."""
from __future__ import annotations

from scrapers.base import Event, client, tr_title

SOURCE = "operabale"
API = "https://apimain.operabale.gov.tr/v1/web/temsil/program/listele"
WORK_URL = "https://www.operabale.gov.tr/eser/{seo}"


def _category(rec: dict) -> str:
    group = (rec.get("eserAnaGrupAdi") or rec.get("eserGrupAdi") or "").lower()
    title = (rec.get("eserAdi") or "").lower()
    if "konser" in group or "konser" in title or "resital" in title:
        return "konser"
    return "opera-bale"


def fetch() -> list[Event]:
    events: list[Event] = []
    page, last = 1, 1
    with client() as c:
        while page <= last:
            params = {"sehir": "ANKARA", "sahne": "", "grup": "", "tur": "", "page": page, "limit": 50}
            d = c.get(API, params=params).raise_for_status().json()
            last = d.get("sonSayfaNo") or 1
            for rec in d.get("data", []):
                when = rec.get("oyunTarihi", "")[:16]  # 2026-12-16T20:00
                posters = rec.get("afisler") or []
                events.append(
                    Event(
                        source=SOURCE,
                        title=tr_title(rec["eserAdi"]),
                        category=_category(rec),
                        url=WORK_URL.format(seo=rec["seoUrl"]),
                        venue=tr_title(rec.get("sahneAdi") or ""),
                        start=when,
                        image_url=posters[0] if posters else "",
                        extra={"ticket_url": rec.get("seoFullUrl")},
                    )
                )
            page += 1
    return events


if __name__ == "__main__":
    from scrapers import cli

    cli(fetch)
