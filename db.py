"""SQLite deposu: kaynak başına yenileme + kaynaklar arası tekilleştirme."""
from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

from scrapers.base import Event

DB_PATH = Path(__file__).parent / "data" / "events.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    uid         TEXT NOT NULL,   -- kaynak içinde tekil seans
    key         TEXT NOT NULL,   -- başlık + gün: kaynaklar arası eşleştirme
    source      TEXT NOT NULL,
    title       TEXT NOT NULL,
    category    TEXT NOT NULL,
    venue       TEXT,
    start       TEXT,
    date_text   TEXT,
    url         TEXT,
    price_text  TEXT,
    image_url   TEXT,
    fetched_at  TEXT NOT NULL,
    PRIMARY KEY (source, uid)
);
CREATE INDEX IF NOT EXISTS idx_events_start ON events(start);
CREATE INDEX IF NOT EXISTS idx_events_key ON events(key);
"""

# Resmî kaynaklar seans düzeyinde veri verir; bilet platformu kaydı onlarla
# aynı etkinliği gösteriyorsa (aynı key) platform kaydı gizlenir.
OFFICIAL = {"devtiyatro", "operabale"}


def connect(path: Path = DB_PATH) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    cols = {r[1] for r in conn.execute("PRAGMA table_info(events)")}
    if cols and "uid" not in cols:  # eski şema: veri yeniden taranabilir, tabloyu yenile
        conn.execute("DROP TABLE events")
    conn.executescript(SCHEMA)
    return conn


def replace_source(conn: sqlite3.Connection, source: str, events: list[Event]) -> int:
    """Bir kaynağın kayıtlarını en son taramayla değiştirir (geçmiş/iptal olanlar düşer)."""
    now = datetime.now().isoformat(timespec="seconds")
    rows = {}
    for e in events:
        d = e.to_dict()
        d["fetched_at"] = now
        rows[d["uid"]] = d
    with conn:
        conn.execute("DELETE FROM events WHERE source = ?", (source,))
        conn.executemany(
            """INSERT INTO events (uid, key, source, title, category, venue, start, date_text,
                                   url, price_text, image_url, fetched_at)
               VALUES (:uid, :key, :source, :title, :category, :venue, :start, :date_text,
                       :url, :price_text, :image_url, :fetched_at)""",
            list(rows.values()),
        )
    return len(rows)


def upcoming(conn: sqlite3.Connection) -> list[dict]:
    """Bugünden itibaren etkinlikler (tarihi olmayan vizyondaki filmler dahil)."""
    today = datetime.now().date().isoformat()
    rows = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM events WHERE start = '' OR substr(start, 1, 10) >= ?", (today,)
        )
    ]
    official = {}
    for r in rows:
        if r["source"] in OFFICIAL:
            official.setdefault(r["key"], []).append(r)

    result = []
    for r in rows:
        r["sources"] = [r["source"]]
        if r["source"] not in OFFICIAL and r["key"] in official:
            for o in official[r["key"]]:  # bilet platformunu resmî kayda not düş
                o.setdefault("also", []).append(r["source"])
                o["price_text"] = o["price_text"] or r["price_text"]
            continue
        result.append(r)
    for r in result:
        r["sources"] += sorted(set(r.pop("also", [])))
    return sorted(result, key=lambda d: (d["start"] == "", d["start"], d["title"]))
