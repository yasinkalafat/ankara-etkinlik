"""Kaynak başına scraper modülleri. Her modül `fetch() -> list[Event]` sağlar."""
from __future__ import annotations

from collections import Counter
from typing import Callable


def cli(fetch: Callable) -> None:
    """`python -m scrapers.<ad>` ile tek kaynağı deneme çıktısı."""
    events = fetch()
    print(f"{len(events)} etkinlik  {dict(Counter(e.category for e in events))}")
    for e in events[:15]:
        print(f"  {e.start or '-':16}  {e.category:10}  {e.title[:45]:45}  {e.venue[:35]}  {e.price_text}")
