# Ankara Etkinlik Takip

Ankara'daki tiyatro, opera/bale, konser, sinema ve diğer etkinlikleri birkaç kaynaktan toplayıp
tek, filtrelenebilir bir HTML sayfasında gösterir.

## Docker ile çalıştırma (önerilen)

```bash
docker compose up -d --build
open http://localhost:8080
```

- Container açılışta ve her `REFRESH_HOURS` saatte bir (varsayılan 6) tüm aktif kaynakları tarar,
  sayfayı yeniden üretir ve 8000 portundan sunar.
- Host portu varsayılan 8080; değiştirmek için: `HOST_PORT=9000 docker compose up -d`.
- Veritabanı `etkinlik-data` volume'unda tutulur, yeniden başlatmalarda korunur.
- Loglar: `docker compose logs -f` · Durdurma: `docker compose down`
- Saat dilimi `Europe/Istanbul` (bugün/hafta sonu filtreleri buna göre).

## Yerel kurulum (Docker'sız)

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Kullanım

```bash
.venv/bin/python run.py              # tüm aktif kaynakları tara, web/index.html üret
.venv/bin/python run.py --no-fetch   # yalnızca sayfayı yeniden üret
.venv/bin/python -m scrapers.devtiyatro   # tek bir kaynağı dene
open web/index.html
```

## Kaynaklar

Tam envanter ve her sitenin veri biçimi: `sources.yaml`. Şu an aktif olanlar:

| Kaynak | Yöntem |
|---|---|
| Devlet Tiyatroları | JSON API (`/api/v1/program/schedule`) |
| Ankara Devlet Opera ve Balesi | JSON API (`apimain.operabale.gov.tr`) |
| Biletinial (tiyatro, müzik, opera-bale, sinema, etkinlik) | HTML kartları |

Yeni kaynak eklemek: `scrapers/<id>.py` içinde `fetch() -> list[Event]` yaz, `sources.yaml`'da
`status: active` yap.

## Tekilleştirme

- Kaynak içinde her seans `uid` (başlık + tarih/saat + mekân) ile tekildir.
- Aynı etkinlik hem resmî kaynakta hem Biletinial'de varsa (başlık + gün eşleşmesi) resmî kayıt
  gösterilir, Biletinial'in fiyatı ona eklenir.

## Günlük otomatik çalıştırma — Docker'sız kullanımda (cron örneği)

```
0 7 * * * cd ~/github/ankara-etkinlik && .venv/bin/python run.py >> data/run.log 2>&1
```
