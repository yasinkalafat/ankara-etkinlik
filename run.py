"""Tüm etkin kaynakları tarar, veritabanını günceller ve web/index.html üretir.

Kullanım:  python run.py            (tara + sayfa üret)
           python run.py --no-fetch (yalnızca sayfayı yeniden üret)
"""
from __future__ import annotations

import argparse
import importlib
import json
import logging
import sys
from datetime import datetime
from pathlib import Path

import yaml

import db

ROOT = Path(__file__).parent
log = logging.getLogger("ankara-etkinlik")


def active_sources() -> list[dict]:
    data = yaml.safe_load((ROOT / "sources.yaml").read_text(encoding="utf-8"))
    return [s for s in data["sources"] if s.get("status") == "active"]


def fetch_all(conn) -> dict[str, str]:
    report = {}
    for src in active_sources():
        try:
            module = importlib.import_module(f"scrapers.{src['id']}")
            events = module.fetch()
            if not events:
                # Boş sonuç genelde site yapısının değiştiği anlamına gelir; eski veriyi silme.
                report[src["id"]] = "UYARI: 0 etkinlik, eski kayıtlar korundu"
                continue
            n = db.replace_source(conn, src["id"], events)
            report[src["id"]] = f"{n} etkinlik"
        except Exception as exc:  # bir kaynağın hatası diğerlerini durdurmasın
            log.exception("%s başarısız", src["id"])
            report[src["id"]] = f"HATA: {type(exc).__name__}: {exc}"
    return report


def render(conn) -> Path:
    events = db.upcoming(conn)
    template = (ROOT / "web" / "template.html").read_text(encoding="utf-8")
    payload = json.dumps(events, ensure_ascii=False).replace("</", "<\\/")
    last = conn.execute("SELECT max(fetched_at) FROM events").fetchone()[0]
    updated = datetime.fromisoformat(last).strftime("%d.%m.%Y %H:%M") if last else "henüz taranmadı"
    html = template.replace("/*__EVENTS__*/[]", payload).replace("__UPDATED__", updated)
    out = ROOT / "web" / "index.html"
    out.write_text(html, encoding="utf-8")
    # Bildirimler ve olası istemciler için makine-okur kopya (bkz. notify.py)
    (ROOT / "web" / "events.json").write_text(
        json.dumps({"updated": last, "events": events}, ensure_ascii=False), encoding="utf-8"
    )
    return out


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-fetch", action="store_true", help="taramadan yalnızca sayfayı üret")
    args = ap.parse_args()

    conn = db.connect()
    failed = False
    if not args.no_fetch:
        for source, status in fetch_all(conn).items():
            print(f"{source:12} {status}")
            failed |= status.startswith("HATA")
    out = render(conn)
    count = len(db.upcoming(conn))
    print(f"Sayfa: {out}  ({count} yaklaşan etkinlik)")
    if count == 0:
        return 2  # hiç etkinlik yok: CI'da boş sayfa yayınlanmasın
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
