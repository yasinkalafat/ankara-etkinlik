"""Telegram bildirimleri.

  python notify.py digest [--events URL|DOSYA] [--dry-run]
      Bugünün (ve notify.yaml'daki günde hafta sonunun) etkinlik özetini gönderir.
  python notify.py new [--previous URL|DOSYA] [--dry-run]
      web/events.json'ı önceki yayınla karşılaştırır; izleme listesine uyan yeni etkinlikleri gönderir.
  python notify.py chat-id
      Bota mesaj attıktan sonra chat id'nizi gösterir (kurulum yardımcısı).

Ortam değişkenleri: TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID (tanımlı değilse gönderim atlanır).
"""
from __future__ import annotations

import argparse
import html
import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

import httpx
import yaml

from scrapers.base import normalize

ROOT = Path(__file__).parent
SITE = "https://yasinkalafat.github.io/ankara-etkinlik/"
LIVE_EVENTS = SITE + "events.json"
LOCAL_EVENTS = ROOT / "web" / "events.json"
OFFICIAL = {"devtiyatro", "operabale"}
LIMIT = 4000  # Telegram mesaj sınırı 4096

ICONS = {"tiyatro": "🎭", "konser": "🎵", "opera-bale": "🩰", "sinema": "🎬", "diger": "✨"}
LABELS = {"tiyatro": "Tiyatro", "konser": "Konser", "opera-bale": "Opera & Bale", "sinema": "Sinema", "diger": "Diğer"}
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
TR_DAYS = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
TR_MONTHS = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz",
             "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]


# --- veri ---------------------------------------------------------------

def load_config() -> dict:
    return yaml.safe_load((ROOT / "notify.yaml").read_text(encoding="utf-8")) or {}


def load_events(where: str | Path) -> list[dict] | None:
    """URL ya da dosyadan events.json okur; bulunamazsa None."""
    where = str(where)
    try:
        if where.startswith("http"):
            r = httpx.get(where, timeout=30, follow_redirects=True)
            if r.status_code != 200:
                return None
            data = r.json()
        else:
            p = Path(where)
            if not p.exists():
                return None
            data = json.loads(p.read_text(encoding="utf-8"))
    except (httpx.HTTPError, ValueError):
        return None
    return data["events"] if isinstance(data, dict) else data


def identity(e: dict) -> str:
    """'Yeni mi?' karşılaştırması için kimlik.

    Resmî kaynaklar seans verir (uid). Biletinial ise gösteri başına tek kart verir ve
    başlangıç tarihi geçmiş günler düştükçe kayar; bu yüzden başlık+mekân kullanılır.
    """
    if e["source"] in OFFICIAL:
        return f"{e['source']}|{e['uid']}"
    return f"{e['source']}|{normalize(e['title'])}|{normalize(e.get('venue') or '')}"


def watched(e: dict, watch: dict) -> bool:
    if e["category"] in (watch.get("categories") or []):
        return True
    text = normalize(f"{e['title']} {e.get('venue') or ''}")
    return any(normalize(k) in text for k in (watch.get("keywords") or []) if k)


# --- biçimlendirme ------------------------------------------------------

def day_title(d: date) -> str:
    return f"{d.day} {TR_MONTHS[d.month]} {TR_DAYS[d.weekday()]}"


def line(e: dict, with_date: bool = False) -> str:
    start = e.get("start") or ""
    when = start[11:16] if len(start) > 10 else ""
    if with_date and start:
        d = date.fromisoformat(start[:10])
        when = f"{d.day} {TR_MONTHS[d.month][:3]} {when}".strip()
    parts = [ICONS.get(e["category"], "•")]
    if when:
        parts.append(f"<b>{html.escape(when, quote=False)}</b>")
    parts.append(f'<a href="{html.escape(e["url"], quote=True)}">{html.escape(e["title"], quote=False)}</a>')
    tail = " · ".join(x for x in (e.get("venue"), e.get("price_text")) if x)
    return " ".join(parts) + (f" — {html.escape(tail, quote=False)}" if tail else "")


def section(title: str, events: list[dict], with_date: bool = False) -> list[str]:
    out = [f"<b>{html.escape(title, quote=False)}</b>"]
    for cat in LABELS:
        group = [e for e in events if e["category"] == cat]
        if group:
            out.append(f"\n<i>{LABELS[cat]} ({len(group)})</i>")
            out.extend(line(e, with_date) for e in group)
    return out


def chunk(lines: list[str]) -> list[str]:
    """Satırları bölmeden Telegram sınırına sığan mesajlara ayırır."""
    msgs, cur = [], ""
    for ln in lines:
        if cur and len(cur) + len(ln) + 1 > LIMIT:
            msgs.append(cur)
            cur = ""
        cur = f"{cur}\n{ln}" if cur else ln
    if cur:
        msgs.append(cur)
    return msgs


# --- telegram -----------------------------------------------------------

def send(messages: list[str], dry_run: bool) -> None:
    if dry_run:
        for i, m in enumerate(messages, 1):
            print(f"----- mesaj {i}/{len(messages)} ({len(m)} karakter) -----\n{m}\n")
        return
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat:
        print("UYARI: TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID tanımlı değil, gönderim atlandı.")
        return
    for m in messages:
        try:
            r = httpx.post(
                f"https://api.telegram.org/bot{token}/sendMessage",
                json={"chat_id": chat, "text": m, "parse_mode": "HTML",
                      "disable_web_page_preview": True},
                timeout=30,
            )
            body = r.json()
        except (httpx.HTTPError, ValueError) as exc:
            # İstisna metni token içeren URL'yi taşıyabilir; yalnızca türünü göster.
            raise SystemExit(f"Telegram isteği başarısız: {type(exc).__name__}") from None
        if not body.get("ok"):
            raise SystemExit(f"Telegram hata verdi: {body.get('description', r.status_code)}")
    print(f"{len(messages)} mesaj gönderildi.")


# --- komutlar -----------------------------------------------------------

def cmd_digest(args) -> int:
    cfg = load_config().get("digest") or {}
    events = load_events(args.events)
    if events is None:
        raise SystemExit(f"events.json okunamadı: {args.events}")
    cats = cfg.get("categories") or []
    events = [e for e in events if e.get("start") and (not cats or e["category"] in cats)]
    today = date.today()

    def on(d: date) -> list[dict]:
        return [e for e in events if e["start"][:10] == d.isoformat()]

    lines: list[str] = []
    if cfg.get("daily", True):
        todays = on(today)
        lines += section(f"📅 Bugün Ankara'da — {day_title(today)}", todays) if todays else [
            f"<b>📅 Bugün Ankara'da — {day_title(today)}</b>", "Bugün için kayıtlı etkinlik yok."]
    weekend_on = (cfg.get("weekend_on") or "").lower()
    if weekend_on in WEEKDAYS and today.weekday() == WEEKDAYS.index(weekend_on):
        sat = today + timedelta(days=(5 - today.weekday()) % 7)
        for d in (sat, sat + timedelta(days=1)):
            if d != today and on(d):
                lines += [""] + section(f"🗓 {day_title(d)}", on(d))
    if not lines:
        print("Gönderilecek özet yok.")
        return 0
    lines += ["", f'<a href="{SITE}">Tüm etkinlikler →</a>']
    send(chunk(lines), args.dry_run)
    return 0


def cmd_new(args) -> int:
    watch = load_config().get("watch") or {}
    if not (watch.get("keywords") or watch.get("categories")):
        print("İzleme listesi boş (notify.yaml → watch), atlandı.")
        return 0
    current = load_events(args.current)
    previous = load_events(args.previous)
    if current is None:
        raise SystemExit(f"Güncel events.json yok: {args.current} (önce run.py çalıştırın)")
    if previous is None:
        print("Önceki yayın bulunamadı (ilk çalıştırma?), karşılaştırma atlandı.")
        return 0
    seen = {identity(e) for e in previous}
    prev_sources = {e["source"] for e in previous}
    # Önceki taramada hiç kaydı olmayan kaynak (o sefer hata vermiş olabilir) sel yaratmasın.
    fresh = [e for e in current
             if e["source"] in prev_sources and identity(e) not in seen and watched(e, watch)]
    if not fresh:
        print("İzleme listesine uyan yeni etkinlik yok.")
        return 0
    lines = [f"<b>🔔 Yeni etkinlik ({len(fresh)})</b>"] + [line(e, with_date=True) for e in fresh]
    lines += ["", f'<a href="{SITE}">Tüm etkinlikler →</a>']
    send(chunk(lines), args.dry_run)
    return 0


def cmd_chat_id(_args) -> int:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise SystemExit("Önce TELEGRAM_BOT_TOKEN ortam değişkenini tanımlayın.")
    try:
        body = httpx.get(f"https://api.telegram.org/bot{token}/getUpdates", timeout=30).json()
    except (httpx.HTTPError, ValueError) as exc:
        raise SystemExit(f"Telegram isteği başarısız: {type(exc).__name__}") from None
    if not body.get("ok"):
        raise SystemExit(f"Telegram hata verdi: {body.get('description')}")
    chats = {}
    for u in body["result"]:
        msg = u.get("message") or u.get("channel_post") or u.get("my_chat_member") or {}
        c = msg.get("chat")
        if c:
            chats[c["id"]] = c.get("title") or c.get("username") or c.get("first_name") or ""
    if not chats:
        print("Henüz mesaj yok: Telegram'da bota bir mesaj yazıp (gruptaysa grupta) tekrar deneyin.")
    for cid, name in chats.items():
        print(f"{cid}\t{name}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("digest")
    d.add_argument("--events", default=LIVE_EVENTS)
    d.add_argument("--dry-run", action="store_true")
    n = sub.add_parser("new")
    n.add_argument("--current", default=str(LOCAL_EVENTS))
    n.add_argument("--previous", default=LIVE_EVENTS)
    n.add_argument("--dry-run", action="store_true")
    sub.add_parser("chat-id")
    args = ap.parse_args()
    return {"digest": cmd_digest, "new": cmd_new, "chat-id": cmd_chat_id}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
