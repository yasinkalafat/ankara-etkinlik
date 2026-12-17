"""Container giriş noktası: web/ klasörünü sunar ve belirli aralıklarla kaynakları tarar.

Ortam değişkenleri:
  PORT            dinlenecek port (varsayılan 8000)
  REFRESH_HOURS   iki tarama arası saat (varsayılan 6)
"""
from __future__ import annotations

import functools
import logging
import os
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import db
import run

log = logging.getLogger("ankara-etkinlik")

PORT = int(os.environ.get("PORT", "8000"))
REFRESH_HOURS = float(os.environ.get("REFRESH_HOURS", "6"))


def refresh_loop() -> None:
    while True:
        try:
            conn = db.connect()  # sqlite bağlantısı bu thread'e ait
            for source, status in run.fetch_all(conn).items():
                log.info("%s: %s", source, status)
            run.render(conn)
            conn.close()
        except Exception:
            log.exception("tarama başarısız")
        time.sleep(REFRESH_HOURS * 3600)


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):  # erişim loglarını sadeleştir
        log.debug(fmt, *args)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    # İlk tarama bitene kadar boş/eski veriyle de sayfa açılabilsin.
    run.render(db.connect())
    threading.Thread(target=refresh_loop, daemon=True).start()

    handler = functools.partial(Handler, directory=str(run.ROOT / "web"))
    log.info("http://0.0.0.0:%d adresinde yayında, tarama aralığı %s saat", PORT, REFRESH_HOURS)
    ThreadingHTTPServer(("0.0.0.0", PORT), handler).serve_forever()


if __name__ == "__main__":
    main()
