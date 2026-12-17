"""Devlet Tiyatroları — Ankara sahneleri (JSON API)."""
from __future__ import annotations

from scrapers.base import Event, client, tr_title

SOURCE = "devtiyatro"
API = "https://devtiyatro.gov.tr/api/v1/program/schedule"
PLAY_URL = "https://devtiyatro.gov.tr/oyunlar/{slug}"


def fetch() -> list[Event]:
    with client() as c:
        data = c.get(API).raise_for_status().json()["data"]

    events: list[Event] = []
    seen: set[tuple] = set()
    for city in data:
        if city.get("city", "").strip().lower() != "ankara":
            continue
        for stage in city.get("stages", []):
            for p in stage.get("performances", []):
                play = p.get("play") or {}
                if not play.get("name"):
                    continue
                dedupe = (play["id"], p["date"], p["time"], stage["id"])
                if dedupe in seen:  # API aynı seansı iki ayrı id ile döndürebiliyor
                    continue
                seen.add(dedupe)
                events.append(
                    Event(
                        source=SOURCE,
                        title=tr_title(play["name"]),
                        category="tiyatro",
                        url=PLAY_URL.format(slug=play["slug"]),
                        venue=tr_title(stage["name"]),
                        start=f"{p['date']}T{p['time']}" if p.get("time") else p["date"],
                        date_text=p.get("formatted_date", ""),
                    )
                )
    return events


if __name__ == "__main__":
    from scrapers import cli

    cli(fetch)
