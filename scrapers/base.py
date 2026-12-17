"""Ortak veri modeli ve HTTP istemcisi."""
from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass, field, asdict

import httpx

CATEGORIES = ("sinema", "tiyatro", "konser", "opera-bale", "diger")

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130 Safari/537.36"
)


def client() -> httpx.Client:
    return httpx.Client(
        headers={"User-Agent": USER_AGENT, "Accept-Language": "tr-TR,tr;q=0.9"},
        follow_redirects=True,
        timeout=30,
    )


ACRONYMS = {"cso", "ato", "meb", "asm", "dob", "mdt", "dt", "akm", "ksm"}


def tr_lower(text: str) -> str:
    return text.replace("İ", "i").replace("I", "ı").lower()


def tr_title(text: str) -> str:
    """Türkçe kurallarıyla 'ÖLÜME MAHKÛM SEYİRCİ' -> 'Ölüme Mahkûm Seyirci'."""
    def cap(word: str) -> str:
        if not word:
            return word
        if word in ACRONYMS:
            return word.upper()
        first = {"i": "İ", "ı": "I"}.get(word[0], word[0].upper())
        return first + word[1:]

    return re.sub(r"[^\s\-/(\"'’]+", lambda m: cap(m.group(0)), tr_lower(text).strip())


def normalize(text: str) -> str:
    """Tekilleştirme için başlığı sadeleştirir: küçük harf, aksansız, noktalamasız."""
    text = text.replace("İ", "i").replace("I", "ı").lower()
    text = text.replace("ı", "i")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"\s*-\s*ankara dob\b.*$", "", text)  # biletinial'deki DOB eki
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return text.strip()


@dataclass
class Event:
    source: str
    title: str
    category: str
    url: str
    venue: str = ""
    start: str = ""  # ISO: "2026-12-16" veya "2026-12-16T20:00"
    date_text: str = ""  # kaynaktaki ham tarih metni (aralıklar vb.)
    price_text: str = ""
    image_url: str = ""
    extra: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.category not in CATEGORIES:
            raise ValueError(f"bilinmeyen kategori: {self.category}")

    @property
    def key(self) -> str:
        """Aynı etkinliğin farklı kaynaklarda tekrarını yakalayan anahtar (başlık + gün)."""
        raw = f"{normalize(self.title)}|{self.start[:10]}"
        return hashlib.sha1(raw.encode()).hexdigest()[:16]

    @property
    def uid(self) -> str:
        """Kaynak içinde tekil seans kimliği (aynı gün matine/akşam ayrı kalır)."""
        raw = f"{normalize(self.title)}|{self.start}|{normalize(self.venue)}"
        return hashlib.sha1(raw.encode()).hexdigest()[:16]

    def to_dict(self) -> dict:
        d = asdict(self)
        d.pop("extra")
        d["key"] = self.key
        d["uid"] = self.uid
        return d
